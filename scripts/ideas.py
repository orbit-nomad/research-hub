"""Archive research ideas from paper digests and retain user edits across devices."""
from contextlib import closing, contextmanager
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import sqlite3

SECTION = re.compile(r'^##[ \t]+13[.、．)） \t]+[^\n]*\n(.*?)(?=^#{1,2}[ \t]+|\Z)', re.M | re.S)
COLUMNS = 'id, title, body, paper_title, source_url, source_body, venue, created_at, updated_at, version'


def _now():
    return datetime.now(timezone.utc).isoformat(timespec='microseconds')


@contextmanager
def _database(data_dir):
    directory = Path(data_dir)
    directory.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(directory / 'ideas.sqlite3', timeout=10)) as db, db:
        db.row_factory = sqlite3.Row
        db.execute('''CREATE TABLE IF NOT EXISTS ideas (
            id TEXT PRIMARY KEY, title TEXT NOT NULL, body TEXT NOT NULL,
            paper_title TEXT NOT NULL, source_url TEXT NOT NULL, source_body TEXT NOT NULL,
            venue TEXT NOT NULL, created_at TEXT NOT NULL, updated_at TEXT NOT NULL,
            version INTEGER NOT NULL DEFAULT 1
        )''')
        db.execute('CREATE INDEX IF NOT EXISTS ideas_recent ON ideas(updated_at DESC, id)')
        yield db


def sync_papers(data_dir, paper_items):
    """Capture one immutable source excerpt per paper on first successful import."""
    with _database(data_dir) as db:
        for paper in paper_items:
            if not isinstance(paper, dict) or paper.get('summaryStatus', 'ready') != 'ready':
                continue
            paper_id = paper.get('id')
            summary = paper.get('summary')
            if not paper_id or not isinstance(paper_id, (str, int)) or not isinstance(summary, str):
                continue
            if db.execute('SELECT 1 FROM ideas WHERE id = ?', (str(paper_id),)).fetchone():
                continue
            section = SECTION.search(summary)
            if not section or not section.group(1).strip():
                continue
            body = section.group(1).strip()
            title = paper.get('title') or str(paper_id)
            now = _now()
            # A concurrent ingest may already have inserted the same paper.
            db.execute(f'''INSERT INTO ideas ({COLUMNS}) VALUES (?,?,?,?,?,?,?,?,?,1)
                        ON CONFLICT(id) DO NOTHING''',
                       (str(paper_id), title, body, title, paper.get('url') or '',
                        body, paper.get('venue') or '', now, now))


def list_ideas(data_dir):
    with _database(data_dir) as db:
        rows = db.execute(f'SELECT {COLUMNS} FROM ideas ORDER BY updated_at DESC, id')
        return [dict(row) for row in rows]


class IdeaError(ValueError):
    def __init__(self, status, message, item=None):
        super().__init__(message)
        self.status = status
        self.item = item


def save_idea(data_dir, payload):
    if not isinstance(payload, dict):
        raise IdeaError(400, '请求格式错误')
    for field, limit in [('id', 250), ('title', 1000), ('body', 100000)]:
        value = payload.get(field)
        if not isinstance(value, str) or not value.strip() or len(value) > limit:
            raise IdeaError(400, f'字段 {field} 必须是 1–{limit} 字符的非空文本')
    version = payload.get('version')
    if type(version) is not int or not 1 <= version < 2**63 - 1:
        raise IdeaError(400, '版本号无效')
    with _database(data_dir) as db:
        cursor = db.execute('''UPDATE ideas SET title=?, body=?, updated_at=?, version=version+1
                               WHERE id=? AND version=?''',
                            (payload['title'].strip(), payload['body'].strip(), _now(),
                             payload['id'], version))
        row = db.execute(f'SELECT {COLUMNS} FROM ideas WHERE id=?', (payload['id'],)).fetchone()
        if not row:
            raise IdeaError(404, '未找到想法')
        if not cursor.rowcount:
            raise IdeaError(409, '另一台设备已修改这条想法。请对照已保存版本后再保存。', dict(row))
        return dict(row)


def handle_save(handler, data_dir):
    """Handle an already user-authenticated POST /api/ideas/save."""
    status = 200
    try:
        if handler.headers.get('Sec-Fetch-Site') == 'cross-site' or handler.headers.get('X-Research-Hub') != 'ideas':
            raise IdeaError(403, '请从当前工作台保存')
        if handler.headers.get_content_type() != 'application/json':
            raise IdeaError(415, '请求必须使用 JSON')
        length = int(handler.headers.get('Content-Length', '0'))
        if not 0 < length <= 512 * 1024:
            raise IdeaError(413, '内容长度无效')
        item = save_idea(data_dir, json.loads(handler.rfile.read(length)))
        response = {'item': item}
    except IdeaError as exc:
        status, response = exc.status, {'error': str(exc), 'item': exc.item}
    except (ValueError, UnicodeError, RecursionError):
        status, response = 400, {'error': '请求格式错误'}
    except sqlite3.OperationalError:
        status, response = 503, {'error': '暂时无法写入想法，请稍后重试'}
    body = json.dumps(response, ensure_ascii=False).encode()
    handler.send_response(status)
    handler.send_header('Content-Type', 'application/json; charset=utf-8')
    handler.send_header('Content-Length', str(len(body)))
    handler.end_headers()
    handler.wfile.write(body)
