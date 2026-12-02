#!/usr/bin/env python3
"""Import the Research Hub WebDAV inbox into the selected personal Zotero library on this Mac."""
import argparse
import fcntl
import json
from pathlib import Path
import sys
import time
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, build_opener
from uuid import uuid4

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.zotero_bridge import NoRedirect, ZoteroError, match_paper
from scripts.zotero_webdav import file_names, request

LOCAL = 'http://127.0.0.1:23119'


def local(path, data=None, content_type='application/json'):
    req = Request(LOCAL + path, data=data,
                  headers={'Content-Type': content_type, 'Zotero-API-Version': '3', 'X-Zotero-Connector-API-Version': '3'})
    try:
        with build_opener(NoRedirect()).open(req, timeout=45) as response:
            result = json.loads(response.read(4_000_000))
            return result, response.status
    except HTTPError as exc:
        raise ZoteroError(f'Zotero 桌面接口返回 HTTP {exc.code}，请打开 Zotero 并在高级设置允许本机 API') from None
    except (OSError, ValueError):
        raise ZoteroError('无法确认 Zotero 导入结果，请保持 Zotero 桌面端打开后重试') from None


def import_inbox():
    target, _ = local('/connector/getSelectedCollection', b'{}')
    if target.get('libraryID') != 1 or not target.get('editable'):
        raise ZoteroError('请在 Zotero 中选中可写的个人文库或其收藏夹')
    imported = 0
    for file_name in file_names():
        paper_id = file_name[:-4]
        raw = request('GET', file_name)
        fields = raw.decode('utf-8').splitlines()
        title = next((line[6:] for line in fields if line.startswith('TI  - ')), '')
        urls = [line[6:] for line in fields if line.startswith('UR  - ')]
        if (not title or urls != [f'https://arxiv.org/abs/{paper_id}']
                or fields.count('TY  - GEN') != 1 or fields.count('ER  - ') != 1):
            raise ZoteroError(f'WebDAV 收件文件格式无效：{file_name}')
        query = urlencode({'q': title, 'limit': 100})
        existing, _ = local('/api/users/0/items/top?' + query)
        if any(match_paper(entry, paper_id, title) for entry in existing):
            continue
        result, status = local('/connector/import?session=' + uuid4().hex, raw, 'text/plain; charset=utf-8')
        if status != 201 or not isinstance(result, list) or len(result) != 1:
            raise ZoteroError(f'Zotero 未确认导入 {file_name}')
        imported += 1
    return imported


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--watch', action='store_true', help='运行期间每 60 秒检查收件目录')
    args = parser.parse_args()
    state = Path.home() / 'Library' / 'Application Support' / 'Research Hub'
    state.mkdir(mode=0o700, parents=True, exist_ok=True)
    with (state / 'zotero-sync.lock').open('a') as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            parser.exit(1, '已有 Research Hub Zotero 同步程序在运行\n')
        while True:
            try:
                imported = import_inbox()
                if not args.watch or imported:
                    print(f'导入 {imported} 篇论文', flush=True)
            except (ZoteroError, OSError, UnicodeError) as exc:
                print(str(exc) if isinstance(exc, ZoteroError) else '无法读取 WebDAV 或 Zotero，请检查连接', file=sys.stderr, flush=True)
                if not args.watch:
                    return 1
            if not args.watch:
                return 0
            time.sleep(60)


if __name__ == '__main__':
    raise SystemExit(main())
