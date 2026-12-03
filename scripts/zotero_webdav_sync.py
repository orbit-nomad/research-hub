#!/usr/bin/env python3
"""Import the Research Hub WebDAV inbox into the selected personal Zotero library on this Mac."""
import argparse
import fcntl
from http.client import HTTPException
import json
from pathlib import Path
import sys
import time
from urllib.error import HTTPError
from urllib.request import Request, build_opener
from uuid import uuid4

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.zotero_bridge import NoRedirect, ZoteroError, find_paper
from scripts.zotero_webdav import WebDAVResponseTooLarge, file_names, request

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
    except (OSError, HTTPException, ValueError):
        raise ZoteroError('无法确认 Zotero 导入结果，请保持 Zotero 桌面端打开后重试') from None


def ris_title(raw, paper_id):
    fields = [line.rstrip() for line in raw.decode('utf-8-sig').splitlines() if line.strip()]
    types = [line for line in fields if line.startswith('TY  -')]
    titles = [line[6:].strip() for line in fields if line.startswith('TI  - ')]
    urls = [line[6:].strip() for line in fields if line.startswith('UR  - ')]
    ends = [line for line in fields if line.startswith('ER  -')]
    if (types != ['TY  - GEN'] or ends != ['ER  -'] or fields[:1] != types or fields[-1:] != ends
            or len(titles) != 1 or not titles[0]
            or urls != [f'https://arxiv.org/abs/{paper_id}']):
        raise ValueError('无效的收件记录')
    return titles[0]


def import_inbox():
    target, _ = local('/connector/getSelectedCollection', b'{}')
    if target.get('libraryID') != 1 or not target.get('editable'):
        raise ZoteroError('请在 Zotero 中选中可写的个人文库或其收藏夹')
    imported = 0
    invalid = []
    for file_name in file_names():
        paper_id = file_name[:-4]
        try:
            raw = request('GET', file_name)
        except WebDAVResponseTooLarge:
            invalid.append(file_name)
            continue
        except HTTPError as exc:
            if exc.code == 404:
                continue  # The file disappeared between PROPFIND and GET.
            raise ZoteroError(f'无法读取收件文件 {file_name}（HTTP {exc.code}）') from None
        try:
            title = ris_title(raw, paper_id)
        except ValueError:  # Includes invalid UTF-8.
            invalid.append(file_name)
            continue
        existing = find_paper(paper_id, title, lambda query: local('/api/users/0/items/top?' + query)[0])
        if existing is not None:
            continue
        result, status = local('/connector/import?session=' + uuid4().hex, raw, 'text/plain; charset=utf-8')
        if status != 201 or not isinstance(result, list) or len(result) != 1:
            raise ZoteroError(f'Zotero 未确认导入 {file_name}')
        imported += 1
    if invalid:
        raise ZoteroError(f'已导入 {imported} 篇，以下收件文件过大或格式无效：' + '、'.join(invalid))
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
