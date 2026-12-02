"""Private single-user Research Hub settings and assistant conversations."""
from contextlib import closing, contextmanager
import os
from pathlib import Path
import sqlite3

API_KEYS = {'openai': 'OPENAI_API_KEY', 'gemini': 'GEMINI_API_KEY',
            'anthropic': 'ANTHROPIC_API_KEY', 'compatible': 'COMPATIBLE_API_KEY'}


@contextmanager
def database():
    directory = Path(os.environ.get('RESEARCH_HUB_DATA_DIR') or Path(__file__).parent / 'data')
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    path = directory / 'assistant.sqlite3'
    os.close(os.open(path, os.O_CREAT | os.O_RDWR, 0o600))
    with closing(sqlite3.connect(path, timeout=10)) as conn, conn:
        conn.row_factory = sqlite3.Row
        conn.executescript('''
            CREATE TABLE IF NOT EXISTS settings(name TEXT PRIMARY KEY, value TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS turns(
                seq INTEGER PRIMARY KEY, provider TEXT NOT NULL, paper TEXT NOT NULL,
                question TEXT NOT NULL, answer TEXT NOT NULL, model TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS conversation ON turns(provider, paper, seq);
        ''')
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
