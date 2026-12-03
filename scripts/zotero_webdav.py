"""WebDAV inbox transport. Zotero bibliographic records are imported on the Mac."""
import base64
from html import unescape
from http.client import HTTPException
import os
import re
from urllib.error import HTTPError
from urllib.parse import unquote, urlsplit
from urllib.request import Request, build_opener
from xml.etree import ElementTree

from scripts.zotero_bridge import NoRedirect, ZoteroError, authors_for

DAV = '{DAV:}'
PAPER_FILE = re.compile(r'(\d{4}\.\d{4,5})\.ris')
LIMIT = 2_000_000


class WebDAVResponseTooLarge(ZoteroError):
    pass


def endpoint():
    value = os.environ.get('RESEARCH_HUB_WEBDAV_URL', '').rstrip('/')
    parsed = urlsplit(value)
    if (parsed.scheme != 'https' or not parsed.hostname or parsed.username or parsed.password
            or parsed.query or parsed.fragment or not parsed.path
            or unquote(parsed.path).rstrip('/').endswith('/zotero')):
        raise ZoteroError('请配置独立的 HTTPS WebDAV 收件目录', 409)
    return value + '/'


def auth_header():
    user, password = os.getenv('RESEARCH_HUB_WEBDAV_USER', ''), os.getenv('RESEARCH_HUB_WEBDAV_PASSWORD', '')
    if not user and not password:
        return {}
    return {'Authorization': 'Basic ' + base64.b64encode(f'{user}:{password}'.encode()).decode()}


def request(method, suffix='', body=None, headers=None):
    req = Request(endpoint() + suffix, data=body, method=method, headers={**auth_header(), **(headers or {})})
    try:
        with build_opener(NoRedirect()).open(req, timeout=16) as response:
            data = response.read(LIMIT + 1)
        if len(data) > LIMIT:
            raise WebDAVResponseTooLarge('WebDAV 响应超过大小限制')
        return data
    except HTTPError:
        raise
    except (OSError, HTTPException):
        raise ZoteroError('WebDAV 连接失败，请检查 HTTPS 地址和网络') from None


def file_names():
    try:
        root = ElementTree.fromstring(request('PROPFIND', headers={'Depth': '1'}))
    except HTTPError as exc:
        raise ZoteroError(f'无法读取 WebDAV 目录（HTTP {exc.code}）') from None
    except ElementTree.ParseError:
        raise ZoteroError('WebDAV 未提供有效的目录列表') from None
    if root.tag != DAV + 'multistatus':
        raise ZoteroError('WebDAV 未提供有效的目录列表')
    names = set()
    directory = unquote(urlsplit(endpoint()).path)
    for href in root.findall(f'{DAV}response/{DAV}href'):
        path = unquote(urlsplit(href.text or '').path)
        name = path.removeprefix(directory) if path.startswith(directory) else path
        if PAPER_FILE.fullmatch(name):
            names.add(name)
    return sorted(names)


def encode(paper, paper_id):
    clean = lambda value: ' '.join(unescape(str(value)).split())
    url = f'https://arxiv.org/abs/{paper_id}'
    lines = ['TY  - GEN', f'TI  - {clean(paper["title"])}']
    for creator in authors_for(paper, url):
        author = creator.get('name') or f'{creator["lastName"]}, {creator["firstName"]}'
        lines.append('AU  - ' + clean(author))
    if paper.get('date'):
        lines.append('PY  - ' + clean(paper['date']).replace('-', '/'))
    lines.extend([
        f'UR  - {url}', f'AN  - arXiv:{paper_id}', f'L1  - https://arxiv.org/pdf/{paper_id}',
        'ER  - ', '',
    ])
    return '\r\n'.join(lines).encode()


def queue(paper):
    paper_id = paper['id']
    name = paper_id + '.ris'
    if not PAPER_FILE.fullmatch(name):
        raise ZoteroError('此论文没有可验证的 arXiv 编号', 422)
    # This file name and a conditional write keep repeated clicks idempotent.
    try:
        request('PUT', name, encode(paper, paper_id),
                {'Content-Type': 'application/x-research-info-systems', 'If-None-Match': '*'})
    except HTTPError as exc:
        if exc.code == 412:
            return {'already': True, 'queued': True}
        raise ZoteroError(f'WebDAV 写入失败（HTTP {exc.code}）') from None
    return {'already': False, 'queued': True}
