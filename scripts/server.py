"""Private, shared Research Hub HTTP server. Run from any directory."""
import argparse
import base64
from datetime import datetime, timezone
import gzip
import hashlib
import hmac
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import mimetypes
import os
from pathlib import Path
import threading
from urllib.parse import urlsplit, unquote

from scripts.experiments.backend import dispatch, snapshot
from scripts.feeds.news import fetch_first_paragraph
from scripts.updates import start_updates
from scripts import ai_quota
from scripts import assistant_api
from scripts import workbench_settings
from scripts.ideas import sync_papers, list_ideas, handle_save

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / 'web'
mimetypes.add_type('application/manifest+json', '.webmanifest')

_CACHE_LOCK = threading.Lock()
_FEED_CACHE = {}
_STATIC_CACHE = {}
_PAPER_SYNC_LOCK = threading.Lock()
_LAST_PAPERS_SYNC = None
_COMPRESSIBLE = (
    'application/json',
    'application/javascript',
    'application/manifest+json',
    'image/svg+xml',
    'text/',
)


def _feed_path(name):
    path = Path(os.environ['RESEARCH_HUB_DATA_DIR']) / f'{name}.json'
    if path.exists():
        return path, False
    seed = ROOT / 'scripts' / 'papers' / 'seed.json' if name == 'papers' else ROOT / 'scripts' / 'feeds' / 'seed' / f'{name}.json'
    return seed, True


def _feed_key(path, st, seeded):
    return (str(path), st.st_dev, st.st_ino, st.st_mtime_ns, st.st_size, seeded)


def read_feed(name):
    path, seeded = _feed_path(name)
    try:
        st = path.stat()
    except FileNotFoundError:
        return {'items': [], 'status': 'pending', 'message': '等待首次同步'}
    except OSError:
        return {'items': [], 'status': 'error', 'message': '暂时无法读取同步结果'}
    cache_key = _feed_key(path, st, seeded)
    with _CACHE_LOCK:
        cached = _FEED_CACHE.get(name)
        if cached and cached[0] == cache_key:
            return cached[1]
    try:
        with path.open(encoding='utf-8') as source:
            cache_key = _feed_key(path, os.fstat(source.fileno()), seeded)
            document = json.load(source)
        if isinstance(document, list):
            parsed = {'items': document}
        elif isinstance(document, dict):
            parsed = dict(document)
            if seeded:
                parsed['snapshot'] = True
        else:
            raise ValueError('invalid document')
    except (ValueError, OSError):
        return {'items': [], 'status': 'error', 'message': '暂时无法读取同步结果'}
    with _CACHE_LOCK:
        _FEED_CACHE[name] = (cache_key, parsed)
    return parsed


def _static_asset(candidate):
    st = candidate.stat()
    key = (str(candidate), st.st_mtime_ns, st.st_size)
    with _CACHE_LOCK:
        cached = _STATIC_CACHE.get(str(candidate))
        if cached and cached[0] == key:
            return cached[1]
    raw = candidate.read_bytes()
    mime = mimetypes.guess_type(candidate.name)[0] or 'application/octet-stream'
    etag = f'W/"{st.st_mtime_ns:x}-{st.st_size:x}"'
    gz = gzip.compress(raw, compresslevel=5) if len(raw) >= 1024 and mime.startswith(_COMPRESSIBLE) else None
    entry = (raw, gz, mime, etag)
    if len(raw) <= 2_000_000:
        with _CACHE_LOCK:
            _STATIC_CACHE[str(candidate)] = (key, entry)
    return entry


def _dashboard_papers(directory):
    global _LAST_PAPERS_SYNC
    with _PAPER_SYNC_LOCK:
        papers = read_feed('papers')
        if papers.get('items') and (
            _LAST_PAPERS_SYNC is None
            or _LAST_PAPERS_SYNC[0] != directory
            or _LAST_PAPERS_SYNC[1] is not papers
        ):
            sync_papers(directory, papers['items'])
            # The cached object belongs to the version actually read from disk.
            _LAST_PAPERS_SYNC = (directory, papers)
    return papers


def dashboard():
    runs = snapshot()
    news, deadlines = map(read_feed, ('news', 'deadlines'))
    directory = os.environ['RESEARCH_HUB_DATA_DIR']
    papers = _dashboard_papers(directory)
    return {
        'preferences': workbench_settings.preferences(),
        'ideas': list_ideas(directory),
        'quota': ai_quota.snapshot().get('providers', []),
        'experiments': runs['runs'], 'gpus': runs['hosts'],
        'news': news.get('items', []), 'deadlines': deadlines.get('items', []),
        'papers': papers.get('items', []),
        'sources': {
            'news': news.get('sources', []),
            'deadlines': {k: v for k, v in deadlines.items() if k != 'items'},
            'papers': {k: v for k, v in papers.items() if k != 'items'},
        },
        'updated_at': datetime.now(timezone.utc).isoformat(),
    }


def widget_payload():
    """Compact ~2KB summary tailored for iOS Scriptable Home Screen & Lock Screen widgets."""
    data = dashboard()
    now_ts = datetime.now(timezone.utc).timestamp()

    agents = []
    for q in data.get('quota', []):
        if not q.get('configured'):
            continue
        windows = q.get('windows') or []
        primary = next((w for w in windows if isinstance(w.get('used_percent'), (int, float))), None)
        agents.append({
            'id': q.get('id', ''),
            'name': str(q.get('label', '')).replace('（账号登录）', ''),
            'status': q.get('status', 'unknown'),
            'used_percent': primary.get('used_percent') if primary else None,
            'window_label': '5h' if primary and primary.get('name') == 'five_hour' else '主窗口',
            'reset_at': primary.get('reset_at') if primary else None,
        })

    runs = data.get('experiments', [])
    running_cnt = sum(1 for r in runs if r.get('status') == 'running')
    succeeded_cnt = sum(1 for r in runs if r.get('status') == 'succeeded')
    other_cnt = len(runs) - running_cnt - succeeded_cnt
    top_runs = [
        {
            'name': r.get('name', ''),
            'status': r.get('status', ''),
            'progress': r.get('progress'),
            'host': r.get('host', ''),
        }
        for r in runs[:2]
    ]

    hosts = data.get('gpus', [])
    online_hosts = [h for h in hosts if h.get('online')]
    total_gpus = sum(len(h.get('gpus') or []) for h in online_hosts)
    busy_gpus = 0
    top_gpus = []
    for h in online_hosts:
        for g in h.get('gpus') or []:
            util = g.get('utilization')
            if isinstance(util, (int, float)) and util > 5:
                busy_gpus += 1
            if len(top_gpus) < 2:
                top_gpus.append({
                    'host': h.get('name') or h.get('id', ''),
                    'name': g.get('name', 'GPU'),
                    'utilization': util,
                    'temp_c': g.get('temperature_c'),
                })

    upcoming_deadlines = []
    for d in data.get('deadlines', []):
        try:
            exp = datetime.fromisoformat(str(d.get('deadline', '')).replace('Z', '+00:00')).timestamp()
        except ValueError:
            continue
        if exp <= now_ts:
            continue
        days_left = max(0, int((exp - now_ts + 86399) // 86400))
        upcoming_deadlines.append({
            'title': d.get('title', ''),
            'deadline': d.get('deadline', ''),
            'days_left': days_left,
            'round': d.get('round', ''),
        })
    upcoming_deadlines.sort(key=lambda item: item['deadline'])

    papers = data.get('papers', [])
    return {
        'updated_at': data['updated_at'],
        'agents': agents[:4],
        'experiments': {
            'running': running_cnt,
            'succeeded': succeeded_cnt,
            'other': other_cnt,
            'top': top_runs,
        },
        'gpus': {
            'online_hosts': len(online_hosts),
            'total_hosts': len(hosts),
            'total_gpus': total_gpus,
            'busy_gpus': busy_gpus,
            'top': top_gpus,
        },
        'deadlines': upcoming_deadlines[:3],
        'papers_total': len(papers),
        'papers': [
            {
                'id': p.get('id', ''),
                'title': p.get('title', ''),
                'venue': p.get('venue', ''),
                'award': p.get('award', ''),
                'date': p.get('date', ''),
            }
            for p in papers[:3]
        ],
        'news': [
            {'id': n.get('id', ''), 'title': n.get('title', ''), 'source': n.get('source', '')}
            for n in data.get('news', [])[:2]
        ],
        'ideas_count': len(data.get('ideas', [])),
    }


class Handler(BaseHTTPRequestHandler):
    def _wants_gzip(self):
        return 'gzip' in (self.headers.get('Accept-Encoding') or '').lower()

    def end_headers(self):
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('Referrer-Policy', 'no-referrer')
        if not getattr(self, '_custom_cache_control', False):
            self.send_header('Cache-Control', 'private, no-store')
        super().end_headers()

    def send_bytes(self, data, mime, etag=None, *, precompressed=None, cache_control=None):
        self._custom_cache_control = bool(cache_control)
        use_gzip = False
        body = data
        if self._wants_gzip() and mime.startswith(_COMPRESSIBLE):
            if precompressed is not None:
                body = precompressed
                use_gzip = True
            elif len(data) >= 1024:
                body = gzip.compress(data, compresslevel=5)
                use_gzip = True
        self.send_response(200)
        if cache_control:
            self.send_header('Cache-Control', cache_control)
        if etag:
            self.send_header('ETag', etag)
        if mime.startswith(_COMPRESSIBLE):
            self.send_header('Vary', 'Accept-Encoding')
        if use_gzip:
            self.send_header('Content-Encoding', 'gzip')
        self.send_header('Content-Type', mime)
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        if self.command != 'HEAD':
            self.wfile.write(body)

    def json_response(self, result, status=200):
        data = json.dumps(result, ensure_ascii=False, separators=(',', ':')).encode()
        use_gzip = self._wants_gzip() and len(data) >= 1024
        body = gzip.compress(data, compresslevel=5) if use_gzip else data
        self.send_response(status)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Vary', 'Accept-Encoding')
        if use_gzip:
            self.send_header('Content-Encoding', 'gzip')
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def authenticated(self):
        password = os.environ.get('RESEARCH_HUB_PASSWORD')
        if not password and os.getenv('RESEARCH_HUB_TRUSTED_PROXY') != '1':
            try:
                host = urlsplit('//' + self.headers.get('Host', '')).hostname
            except ValueError:
                host = None
            if host not in ('localhost', '127.0.0.1', '::1'):
                self.send_error(403, 'Private hub requires an authenticated origin')
                return False
        if password:
            token = base64.b64encode(('hub:' + password).encode()).decode('ascii')
            if not hmac.compare_digest(self.headers.get('Authorization', '').encode(), ('Basic ' + token).encode()):
                self.send_response(401)
                self.send_header('WWW-Authenticate', 'Basic realm="Research Hub", charset="UTF-8"')
                self.end_headers()
                return False
        return True

    def do_GET(self):
        if not self.authenticated():
            return
        path = unquote(urlsplit(self.path).path)
        if path == '/api/dashboard':
            result = dashboard()
            # The response's check time changes even when the underlying records are identical.
            checked_at = result.pop('updated_at')
            payload = json.dumps(result, ensure_ascii=False, allow_nan=False, separators=(',', ':')).encode()
            etag = 'W/"' + hashlib.sha256(payload).hexdigest() + '"'
            if self.headers.get('If-None-Match') == etag:
                self.send_response(304)
                self.send_header('ETag', etag)
                self.send_header('Vary', 'Accept-Encoding')
                self.end_headers()
                return
            body = payload[:-1] + b',"updated_at":' + json.dumps(checked_at).encode() + b'}'
            self.send_bytes(body, 'application/json; charset=utf-8', etag)
        elif path == '/api/widget':
            self.json_response(widget_payload())
        elif path == '/widget/ResearchHub.js':
            script_path = ROOT / 'ios' / 'ResearchHubWidget.js'
            if not script_path.is_file():
                self.send_error(404)
                return
            conn = workbench_settings.connection_status()
            origin = str(conn.get('mobile_url') or '').split('#')[0].rstrip('/')
            if not origin:
                host = self.headers.get('Host') or '127.0.0.1:3000'
                scheme = 'https' if self.headers.get('X-Forwarded-Proto') == 'https' else 'http'
                origin = f'{scheme}://{host}'
            source = script_path.read_text(encoding='utf-8').replace('__RESEARCH_HUB_ORIGIN__', origin)
            self.send_bytes(source.encode('utf-8'), 'application/javascript; charset=utf-8')
        elif path == '/api/connection':
            self.json_response(workbench_settings.connection_status())
        elif path == '/api/settings':
            workbench_settings.handle(self, path, lambda: [])
        elif path.startswith('/api/news/') and path.endswith('/lead'):
            article_id = path[len('/api/news/'):-len('/lead')].strip('/')
            items = read_feed('news').get('items', [])
            article = next((item for item in items if str(item.get('id')) == article_id), None)
            if article is None:
                self.json_response({'error': '未找到该快讯条目'}, 404)
                return
            lead = fetch_first_paragraph(article)
            self.json_response({'id': article_id, **lead})
        elif path.startswith('/api/ai/'):
            assistant_api.handle(self, lambda: read_feed('papers').get('items', []))
        elif path.startswith('/api/'):
            if not dispatch(self):
                self.send_error(404)
        else:
            candidate = (WEB / (path.lstrip('/') or 'index.html')).resolve()
            if not candidate.is_relative_to(WEB) or not candidate.is_file():
                self.send_error(404)
                return
            raw, gz, mime, etag = _static_asset(candidate)
            if self.headers.get('If-None-Match') == etag:
                self._custom_cache_control = True
                self.send_response(304)
                self.send_header('Cache-Control', 'private, no-cache')
                self.send_header('ETag', etag)
                self.end_headers()
                return
            self.send_bytes(raw, mime, etag, precompressed=gz, cache_control='private, no-cache')

    def do_POST(self):
        path = urlsplit(self.path).path
        if path in ('/api/settings', '/api/settings/accounts', '/api/settings/zotero', '/api/papers/zotero'):
            if self.authenticated():
                workbench_settings.handle(self, path, lambda: read_feed('papers').get('items', []))
        elif path.startswith('/api/ai/') or path == '/api/ideas/save':
            if not self.authenticated():
                return
            if path == '/api/ideas/save':
                handle_save(self, os.environ['RESEARCH_HUB_DATA_DIR'])
            else:
                assistant_api.handle(self, lambda: read_feed('papers').get('items', []))
        elif not dispatch(self):
            self.send_error(404)

    def do_HEAD(self):
        if urlsplit(self.path).path.startswith('/api/'):
            self.send_error(405)
        else:
            self.do_GET()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--host', default='127.0.0.1')
    parser.add_argument('--port', default=3000, type=int)
    parser.add_argument('--no-updates', action='store_true', help='Serve existing snapshots without scheduling jobs')
    args = parser.parse_args()
    if (args.host not in ('localhost', '127.0.0.1') and not os.getenv('RESEARCH_HUB_PASSWORD')
            and os.getenv('RESEARCH_HUB_TRUSTED_PROXY') != '1'):
        parser.error('Set RESEARCH_HUB_PASSWORD, or use an authenticated private proxy and set RESEARCH_HUB_TRUSTED_PROXY=1')
    os.environ.setdefault('RESEARCH_HUB_DATA_DIR', str(ROOT / 'data'))
    server = ThreadingHTTPServer((args.host, args.port), Handler)
    assistant_api.research_team.recover()
    if not args.no_updates:
        start_updates()
    server.serve_forever()


if __name__ == '__main__':
    main()
