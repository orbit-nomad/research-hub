"""Save arXiv papers to a personal Zotero library using its Web API."""
import hashlib
from html.parser import HTMLParser
from http.client import HTTPException
import json
import re
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, build_opener, HTTPRedirectHandler

from scripts import hub_settings


class ZoteroError(RuntimeError):
    def __init__(self, message, status=502):
        super().__init__(message)
        self.status = status


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def connection():
    return json.loads(hub_settings.setting('zotero_connection', '{}'))


def status():
    saved = connection()
    return {'configured': bool(saved.get('key')), 'user_id': saved.get('user_id', ''),
            'collection': saved.get('collection', '')}


def request(key, path, body=None, token=None):
    headers = {'Zotero-API-Version': '3', 'Zotero-API-Key': key, 'Accept': 'application/json'}
    if token:
        headers['Zotero-Write-Token'] = token
    if body is not None:
        headers['Content-Type'] = 'application/json'
    req = Request('https://api.zotero.org' + path, headers=headers,
                  data=None if body is None else json.dumps(body).encode())
    try:
        with build_opener(NoRedirect()).open(req, timeout=12) as response:
            data = response.read(4_000_001)
        if len(data) > 4_000_000:
            raise ZoteroError('Zotero 返回的数据过大')
        return json.loads(data)
    except HTTPError as exc:
        if exc.code == 412:
            raise ZoteroError('Zotero 已收到同一条写入，请再次核对', 409) from None
        if exc.code in (401, 403):
            raise ZoteroError('Zotero 拒绝访问，请在设置检查 API Key 和个人文库写入权限', 403) from None
        if exc.code in (409, 429):
            raise ZoteroError('Zotero 正忙，请稍后重试', 503) from None
        if exc.code == 404:
            raise ZoteroError('Zotero 文库或收藏夹不存在', 404) from None
        raise ZoteroError(f'Zotero 请求失败（HTTP {exc.code}）') from None
    except (OSError, HTTPException, ValueError):
        raise ZoteroError('无法确认 Zotero 响应，请稍后重试') from None


def configure(payload):
    if payload.get('disconnect') is True:
        hub_settings.put('zotero_connection', '{}')
        return status()
    key = payload.get('key', '')
    collection = payload.get('collection', '')
    if not isinstance(key, str) or not isinstance(collection, str):
        raise ValueError('Zotero 配置格式无效')
    key, collection = key.strip(), collection.strip().upper()
    if collection and not re.fullmatch(r'[A-Z0-9]{8}', collection):
        raise ValueError('收藏夹键应为 8 位字母或数字')
    key = key or connection().get('key', '')
    if not re.fullmatch(r'[A-Za-z0-9]{12,128}', key):
        raise ValueError('请填写 Zotero API Key')
    account = request(key, '/keys/current')
    user_id = str(account.get('userID', ''))
    access = account.get('access', {}).get('user', {})
    if not user_id.isdigit() or not access.get('library') or not access.get('write'):
        raise ZoteroError('API Key 需要个人文库的读取和写入权限', 403)
    if collection:
        request(key, f'/users/{user_id}/collections/{collection}')
    hub_settings.put('zotero_connection', json.dumps(dict(key=key, user_id=user_id, collection=collection)))
    return status()


class CitationMetadata(HTMLParser):
    def __init__(self):
        super().__init__()
        self.authors = []

    def handle_starttag(self, tag, attributes):
        fields = dict(attributes)
        if tag == 'meta' and fields.get('name') == 'citation_author' and fields.get('content'):
            self.authors.append(fields['content'])


def authors_for(paper, url):
    parser = CitationMetadata()
    try:
        req = Request(url, headers={'User-Agent': 'Research-Hub/1.0'})
        with build_opener(NoRedirect()).open(req, timeout=6) as response:
            parser.feed(response.read(2_000_000).decode('utf-8', errors='replace'))
    except (OSError, HTTPException):
        pass
    authors = paper.get('authors') or []
    if isinstance(authors, str):
        authors = authors.split(',')
    if parser.authors:
        creators = []
        for name in parser.authors:
            family, separator, given = name.partition(',')
            fields = {'lastName': family.strip(), 'firstName': given.strip()} if separator else {'name': name}
            creators.append({'creatorType': 'author', **fields})
        return creators
    return [{'creatorType': 'author', 'name': name.strip()}
            for name in authors if isinstance(name, str) and name.strip()]


ARXIV_ID = r'(\d{4}\.\d{4,5}|[a-z][a-z.-]*/\d{7})(?:v\d+)?'
ARCHIVE = re.compile(r'(?:arxiv:\s*)?' + ARXIV_ID + r'(?:\s+\[[\w.-]+\])?', re.I)
DOI = re.compile(r'(?:https?://(?:dx\.)?doi\.org/)?10\.48550/arxiv\.' + ARXIV_ID, re.I)
ARXIV_URL = re.compile(r'https?://(?:www\.|export\.)?arxiv\.org/(?:abs|pdf|html)/' + ARXIV_ID
                       + r'(?:\.pdf)?/?(?:[?#].*)?', re.I)


def match_paper(entry, paper_id, title):
    data = entry.get('data', {})
    if data.get('deleted') or data.get('itemType') in ('attachment', 'note', 'annotation'):
        return False
    for field, pattern in (('archiveID', ARCHIVE), ('DOI', DOI), ('url', ARXIV_URL)):
        match = pattern.fullmatch(str(data.get(field, '')).strip())
        if match:
            return match[1] == paper_id
    for line in str(data.get('extra', '')).splitlines():
        label, _, value = line.partition(':')
        pattern = {'arxiv': ARCHIVE, 'doi': DOI, 'pdf': ARXIV_URL}.get(label.strip().lower())
        if pattern:
            match = pattern.fullmatch(value.strip())
            if match:
                return match[1] == paper_id
    return ' '.join(data.get('title', '').casefold().split()) == ' '.join(title.casefold().split())


def find_paper(paper_id, title, fetch_page):
    start = 0
    previous = None
    while True:
        query = urlencode({'q': title, 'limit': 100, 'start': start})
        entries = fetch_page(query)
        if not isinstance(entries, list) or entries == previous:
            raise ZoteroError('Zotero 未返回有效的搜索结果页，请重试')
        for entry in entries:
            if match_paper(entry, paper_id, title):
                return entry
        if len(entries) < 100:
            return None
        previous = entries
        start += len(entries)


def save_paper(paper):
    saved = connection()
    if not saved.get('key'):
        raise ZoteroError('请先在设置中连接 Zotero', 409)
    key, user_id, collection = saved['key'], saved['user_id'], saved['collection']
    paper_id = paper['id']
    if not re.fullmatch(r'\d{4}\.\d{4,5}', paper_id):
        raise ZoteroError('此论文没有可验证的 arXiv 编号', 422)
    path = f'/users/{user_id}/items'

    def existing():
        entry = find_paper(paper_id, paper['title'], lambda query: request(key, f'{path}/top?{query}'))
        if entry is None:
            return None
        item_key = entry.get('key')
        if not isinstance(item_key, str) or not re.fullmatch(r'[A-Z0-9]{8}', item_key):
            raise ZoteroError('Zotero 未返回有效的条目键，请重试')
        return item_key

    item_key = existing()
    already = item_key is not None
    if not item_key:
        url = f'https://arxiv.org/abs/{paper_id}'
        pdf = f'https://arxiv.org/pdf/{paper_id}'
        item = {
            'itemType': 'preprint', 'title': paper['title'], 'creators': authors_for(paper, url),
            'repository': 'arXiv', 'archiveID': f'arXiv:{paper_id}', 'date': paper.get('date', ''),
            'url': url, 'extra': f"PDF: {pdf}\nVenue: {paper.get('venue', '')}".strip(),
            'collections': [collection] if collection else [],
        }
        # A retry of the same payload stays idempotent even if the initial response was lost.
        token = hashlib.sha256(f'research-hub:{user_id}:{paper_id}'.encode()).hexdigest()[:32]
        try:
            response = request(key, path, [item], token)
            item_key = response.get('successful', {}).get('0', {}).get('key')
            if not item_key:
                item_key = response.get('unchanged', {}).get('0')
        except ZoteroError as exc:
            if exc.status != 409:
                raise
            item_key = existing()
            already = True
    if not isinstance(item_key, str) or not re.fullmatch(r'[A-Z0-9]{8}', item_key):
        raise ZoteroError('Zotero 未确认已写入，请检查收藏夹和权限后重试')
    return {'already': already, 'url': f'https://www.zotero.org/users/{user_id}/items/{item_key}'}
