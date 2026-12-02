"""Private single-user Research Hub settings and assistant conversations."""
from contextlib import closing, contextmanager
import os
from pathlib import Path
import re
import sqlite3
from urllib.parse import urlsplit
from uuid import uuid4

API_KEYS = {'openai': 'OPENAI_API_KEY', 'gemini': 'GEMINI_API_KEY',
            'anthropic': 'ANTHROPIC_API_KEY', 'compatible': 'COMPATIBLE_API_KEY', 'deepseek-harness': 'DEEPSEEK_API_KEY'}
RELAY_PROVIDERS = {'openai', 'gemini', 'anthropic', 'compatible'}
MODEL_RE = re.compile(r'[\w][\w.:/+@-]{0,199}')


def validate_base_url(raw):
    if raw is None or raw == '':
        return ''
    if not isinstance(raw, str):
        raise ValueError('中转 API 地址格式无效')
    cleaned = raw.strip().rstrip('/')
    if not cleaned:
        return ''
    if len(cleaned) > 512:
        raise ValueError('中转 API 地址过长')
    parsed = urlsplit(cleaned)
    local_http = parsed.scheme == 'http' and parsed.hostname in ('localhost', '127.0.0.1', '::1')
    if (parsed.username or parsed.password or parsed.query or parsed.fragment
            or not parsed.hostname or not (parsed.scheme == 'https' or local_http)):
        raise ValueError('中转 API 地址须为有效的 HTTPS 地址（或本机回环 http://127.0.0.1）')
    return cleaned


def validate_model(raw):
    if raw is None or raw == '':
        return ''
    if not isinstance(raw, str):
        raise ValueError('模型名称格式无效')
    cleaned = raw.strip()
    if not cleaned:
        return ''
    if not MODEL_RE.fullmatch(cleaned):
        raise ValueError('模型名称格式无效，请检查是否包含空格或非法字符')
    return cleaned


_SCHEMA_VERSION = 1
_SCHEMA = (
    'CREATE TABLE IF NOT EXISTS settings(name TEXT PRIMARY KEY, value TEXT NOT NULL)',
    '''CREATE TABLE IF NOT EXISTS turns(
        seq INTEGER PRIMARY KEY, provider TEXT NOT NULL, paper TEXT NOT NULL,
        question TEXT NOT NULL, answer TEXT NOT NULL, model TEXT NOT NULL
    )''',
    '''CREATE TABLE IF NOT EXISTS provider_accounts(
        id TEXT PRIMARY KEY, provider TEXT NOT NULL, label TEXT NOT NULL, secret TEXT NOT NULL,
        base_url TEXT NOT NULL DEFAULT '', model TEXT NOT NULL DEFAULT ''
    )''',
    '''CREATE TABLE IF NOT EXISTS active_provider_accounts(
        provider TEXT PRIMARY KEY, account_id TEXT NOT NULL
    )''',
    'CREATE INDEX IF NOT EXISTS conversation ON turns(provider, paper, seq)',
)


def _initialize(conn):
    if conn.execute('PRAGMA user_version').fetchone()[0] >= _SCHEMA_VERSION:
        return
    # Concurrent first requests must recheck after acquiring the write lock.
    with conn:
        conn.execute('BEGIN IMMEDIATE')
        if conn.execute('PRAGMA user_version').fetchone()[0] >= _SCHEMA_VERSION:
            return
        for statement in _SCHEMA:
            conn.execute(statement)
        columns = {row['name'] for row in conn.execute('PRAGMA table_info(provider_accounts)')}
        if 'base_url' not in columns:
            conn.execute("ALTER TABLE provider_accounts ADD COLUMN base_url TEXT NOT NULL DEFAULT ''")
        if 'model' not in columns:
            conn.execute("ALTER TABLE provider_accounts ADD COLUMN model TEXT NOT NULL DEFAULT ''")
        conn.execute(f'PRAGMA user_version = {_SCHEMA_VERSION}')


@contextmanager
def database():
    directory = Path(os.environ.get('RESEARCH_HUB_DATA_DIR') or Path(__file__).resolve().parents[1] / 'data')
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    path = directory / 'assistant.sqlite3'
    os.close(os.open(path, os.O_CREAT | os.O_RDWR, 0o600))
    with closing(sqlite3.connect(path, timeout=10)) as conn, conn:
        conn.row_factory = sqlite3.Row
        _initialize(conn)
        yield conn


def setting(key, default=None):
    with database() as conn:
        row = conn.execute('SELECT value FROM settings WHERE name=?', (key,)).fetchone()
    return row['value'] if row else default


def put(key, value):
    with database() as conn:
        conn.execute('INSERT INTO settings VALUES(?,?) ON CONFLICT(name) DO UPDATE SET value=excluded.value',
                     (key, value))


def get_secret(env_name):
    return os.environ.get(env_name) or setting(env_name)


def provider_account(provider, account_id=None):
    """Resolve once per request. An empty explicit ID selects the server default."""
    if provider not in API_KEYS:
        return None
    with database() as conn:
        conn.execute('BEGIN')
        if account_id is None:
            row = conn.execute("SELECT account_id FROM active_provider_accounts WHERE provider=?",
                               (provider,)).fetchone()
            account_id = row['account_id'] if row else ''
        if not account_id:
            return None
        row = conn.execute("SELECT id,label,secret,base_url,model FROM provider_accounts WHERE provider=? AND id=?",
                           (provider, account_id)).fetchone()
        if not row:
            raise ValueError('该 AI 账户已移除，请重新选择')
        return dict(row)


def provider_configuration():
    """Read active profile details and default-key availability in one snapshot."""
    with database() as conn:
        conn.execute('BEGIN')
        active = {
            row['provider']: dict(row) for row in conn.execute("""
                SELECT a.provider, p.id, p.label, p.base_url, p.model
                FROM active_provider_accounts AS a
                JOIN provider_accounts AS p ON p.id = a.account_id AND p.provider = a.provider
            """)
        }
        keys = tuple(API_KEYS.values())
        placeholders = ','.join('?' for _ in keys)
        configured_keys = {
            row['name'] for row in conn.execute(
                f"SELECT name FROM settings WHERE name IN ({placeholders}) AND value <> ''", keys)
        }
    return active, configured_keys


def accounts(provider):
    with database() as conn:
        rows = conn.execute(
            "SELECT id,label,base_url,model FROM provider_accounts WHERE provider=? ORDER BY rowid", (provider,))
        return [dict(row) for row in rows]


def update_account(provider, action, account_id='', label='', secret='', base_url='', model=''):
    if provider not in API_KEYS:
        raise ValueError('请选择一个 API 提供商')
    with database() as conn:
        if action == 'add':
            if not isinstance(label, str) or not 1 <= len(label.strip()) <= 60:
                raise ValueError('账户名称须为 1–60 个字符')
            if (not isinstance(secret, str) or not 1 <= len(secret) <= 4096
                    or not secret.isascii() or any(c.isspace() or ord(c) < 33 for c in secret)):
                raise ValueError('请填写有效的 API Key')
            clean_url = validate_base_url(base_url)
            clean_model = validate_model(model)
            if clean_url and provider not in RELAY_PROVIDERS:
                raise ValueError('该渠道不支持自定义中转 API 地址')
            if provider == 'compatible':
                if not clean_url and not os.getenv('COMPATIBLE_BASE_URL'):
                    raise ValueError('中转 / OpenAI 兼容账户须填写 API Base URL（如 https://api.example.com/v1）')
                if not clean_model and not os.getenv('COMPATIBLE_MODEL'):
                    raise ValueError('中转 / OpenAI 兼容账户须填写模型名称')
            new_id = uuid4().hex
            conn.execute(
                "INSERT INTO provider_accounts(id,provider,label,secret,base_url,model) VALUES(?,?,?,?,?,?)",
                (new_id, provider, label.strip(), secret, clean_url, clean_model),
            )
            return new_id
        if action not in ('activate', 'remove') or not isinstance(account_id, str):
            raise ValueError('账户操作无效')
        if account_id and not conn.execute("SELECT 1 FROM provider_accounts WHERE provider=? AND id=?",
                                           (provider, account_id)).fetchone():
            raise ValueError('未找到该账户')
        if action == 'activate':
            conn.execute("INSERT INTO active_provider_accounts VALUES(?,?) ON CONFLICT(provider) "
                         "DO UPDATE SET account_id=excluded.account_id", (provider, account_id))
            return account_id
        elif account_id:
            conn.execute("DELETE FROM active_provider_accounts WHERE provider=? AND account_id=?", (provider, account_id))
            conn.execute("DELETE FROM provider_accounts WHERE provider=? AND id=?", (provider, account_id))
            return ''
        else:
            raise ValueError('服务器默认账户在部署配置中管理')


def paper_provider():
    return setting('paper_provider', os.getenv('RESEARCH_HUB_PAPER_PROVIDER', 'codex-cli'))


def history(provider, paper):
    with database() as conn:
        rows = conn.execute('SELECT question,answer,model FROM turns WHERE provider=? AND paper=? '
                            'ORDER BY seq DESC LIMIT 30', (provider, paper)).fetchall()
    return [dict(row) for row in reversed(rows)]


def save_turn(provider, paper, question, answer, model):
    with database() as conn:
        conn.execute('INSERT INTO turns(provider,paper,question,answer,model) VALUES(?,?,?,?,?)',
                     (provider, paper, question, answer, model or provider))
