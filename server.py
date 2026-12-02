"""Private, shared Research Hub HTTP server. Run from any directory."""
import argparse
import base64
from datetime import datetime, timezone
import hashlib
import hmac
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import mimetypes
import os
from pathlib import Path
from urllib.parse import urlsplit, unquote

from experiments.backend import dispatch, snapshot
from feeds.news import fetch_first_paragraph
from updates import start_updates
import ai_quota
import assistant_api
import workbench_settings
from ideas import sync_papers, list_ideas, handle_save

ROOT = Path(__file__).resolve().parent
WEB = ROOT / 'web'
mimetypes.add_type('application/manifest+json', '.webmanifest')


def read_feed(name):
    path = Path(os.environ['RESEARCH_HUB_DATA_DIR']) / f'{name}.json'
    seeded = not path.exists()
    if seeded:
        path = ROOT / 'papers' / 'seed.json' if name == 'papers' else ROOT / 'feeds' / 'seed' / f'{name}.json'
    try:
        document = json.loads(path.read_text(encoding='utf-8'))
        if isinstance(document, list):
            return {'items': document}
        if not isinstance(document, dict):
            raise ValueError('invalid document')
        if seeded:
            document['snapshot'] = True
        return document
    except FileNotFoundError:
        return {'items': [], 'status': 'pending', 'message': '等待首次同步'}
    except (ValueError, OSError):
        return {'items': [], 'status': 'error', 'message': '暂时无法读取同步结果'}


def dashboard():
    runs = snapshot()
    news, deadlines, papers = map(read_feed, ('news', 'deadlines', 'papers'))
    directory = os.environ['RESEARCH_HUB_DATA_DIR']
    sync_papers(directory, papers.get('items', []))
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


class Handler(BaseHTTPRequestHandler):
    def end_headers(self):
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('Referrer-Policy', 'no-referrer')
        self.send_header('Cache-Control', 'private, no-store')
        super().end_headers()

    def send_bytes(self, data, mime, etag=None):
        self.send_response(200)
        if etag:
            self.send_header('ETag', etag)
        self.send_header('Content-Type', mime)
        self.send_header('Content-Length', str(len(data)))
        self.end_headers()
        if self.command != 'HEAD':
            self.wfile.write(data)

    def json_response(self, result, status=200):
        data = json.dumps(result, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Content-Length', str(len(data)))
        self.end_headers()
        self.wfile.write(data)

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
            stable = dict(result)
            del stable['updated_at']
            payload = json.dumps(stable, ensure_ascii=False, allow_nan=False, separators=(',', ':')).encode()
            etag = 'W/"' + hashlib.sha256(payload).hexdigest() + '"'
            if self.headers.get('If-None-Match') == etag:
                self.send_response(304)
                self.send_header('ETag', etag)
                self.end_headers()
                return
            body = json.dumps(result, ensure_ascii=False, allow_nan=False, separators=(',', ':')).encode()
            self.send_bytes(body, 'application/json; charset=utf-8', etag)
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
            self.send_bytes(candidate.read_bytes(), mimetypes.guess_type(candidate.name)[0] or 'application/octet-stream')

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


if __name__ == '__main__':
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
