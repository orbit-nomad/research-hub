"""Shared Workbench preferences and same-origin settings endpoints."""
import json
import os
import sqlite3
from urllib.parse import urlsplit

from scripts import ai_providers
from scripts import hub_settings
from scripts import zotero_bridge
from scripts import zotero_webdav

DEFAULTS = {
    'opacity': 70, 'blur': True, 'reduce_motion': False,
    'quota_display': 'used', 'paper_count': 5, 'theme': 'system',
    'start_view': 'hud', 'refresh_seconds': 3, 'density': 'comfortable',
}
PAPER_COUNT_MIN = 1
PAPER_COUNT_MAX = 20


def preferences():
    return {**DEFAULTS, **json.loads(hub_settings.setting('workbench_preferences', '{}'))}


def paper_count():
    return preferences()['paper_count']


def save_preferences(payload):
    opacity, count = payload.get('opacity'), payload.get('paper_count')
    if type(opacity) is not int or not 30 <= opacity <= 100:
        raise ValueError('界面不透明度须为 30–100%')
    if type(count) is not int or not PAPER_COUNT_MIN <= count <= PAPER_COUNT_MAX:
        raise ValueError(f'每日篇数须为 {PAPER_COUNT_MIN}–{PAPER_COUNT_MAX} 的整数')
    if any(type(payload.get(key)) is not bool for key in ('blur', 'reduce_motion')):
        raise ValueError('请检查界面开关设置')
    if payload.get('quota_display') not in ('used', 'remaining'):
        raise ValueError('请选择额度百分比的显示方式')
    previous = preferences()
    theme = payload.get('theme', previous['theme'])
    if theme not in ('system', 'light', 'dark'):
        raise ValueError('请选择跟随系统、浅色或深色')
    saved = {key: payload.get(key, previous[key]) for key in DEFAULTS}
    if saved['start_view'] not in ('hud', 'overview'):
        raise ValueError('请选择有效的网页启动视图')
    if saved['density'] not in ('comfortable', 'compact'):
        raise ValueError('请选择有效的显示密度')
    if type(saved['refresh_seconds']) is not int or saved['refresh_seconds'] not in (3, 10, 30, 60):
        raise ValueError('请选择有效的数据刷新频率')
    saved['theme'] = theme
    hub_settings.put('workbench_preferences', json.dumps(saved))
    return saved


def account_options():
    results = []
    for provider in ai_providers.providers():
        pid = provider['id']
        results.append({**provider, 'managed': pid in hub_settings.API_KEYS,
                        'accounts': hub_settings.accounts(pid) if pid in hub_settings.API_KEYS else []})
    return results


def zotero_status():
    try:
        zotero_webdav.endpoint()
        webdav_configured = True
    except zotero_bridge.ZoteroError:
        webdav_configured = False
    return {**zotero_bridge.status(), 'mode': hub_settings.setting('zotero_mode', 'official'),
            'webdav_configured': webdav_configured}


def connection_status():
    public_url = os.environ.get('RESEARCH_HUB_PUBLIC_URL', '').strip()
    try:
        url = urlsplit(public_url)
        valid = (url.scheme == 'https' and url.hostname and not url.username and not url.password
                 and url.path in ('', '/') and not url.query and not url.fragment)
    except ValueError:
        valid = False
    authentication = 'password' if os.getenv('RESEARCH_HUB_PASSWORD') else (
        'proxy' if os.getenv('RESEARCH_HUB_TRUSTED_PROXY') == '1' else 'local')
    return {'public_url': public_url.rstrip('/') if valid else '', 'authentication': authentication}


def handle(handler, path, papers):
    try:
        if handler.command == 'GET':
            handler.json_response({'preferences': preferences(), 'zotero': zotero_status(), 'providers': account_options()})
            return
        if (handler.headers.get('X-Research-Hub') != 'settings'
                or handler.headers.get('Sec-Fetch-Site') == 'cross-site'):
            handler.json_response({'error': '请从当前工作台执行此操作'}, 403)
            return
        if handler.headers.get_content_type() != 'application/json':
            raise ValueError('请求必须使用 JSON')
        size = int(handler.headers.get('Content-Length', '0'))
        if not 0 < size <= 24_000:
            raise ValueError('请求长度无效')
        payload = json.loads(handler.rfile.read(size))
        if not isinstance(payload, dict):
            raise ValueError('请求格式无效')
        if path == '/api/settings':
            result = {'preferences': save_preferences(payload)}
        elif path == '/api/settings/accounts':
            account_id = hub_settings.update_account(
                payload.get('provider', ''), payload.get('action'),
                payload.get('id', ''), payload.get('label', ''), payload.get('key', ''),
                payload.get('base_url', ''), payload.get('model', ''),
            )
            result = {'providers': account_options(), 'account_id': account_id}
        elif path == '/api/settings/zotero':
            if payload.get('mode') == 'webdav':
                zotero_webdav.file_names()
                hub_settings.put('zotero_mode', 'webdav')
            elif payload.get('mode') == 'official' and payload.get('use_existing') is True:
                if not zotero_bridge.status()['configured']:
                    raise ValueError('请先配置 Zotero API Key')
                hub_settings.put('zotero_mode', 'official')
            else:
                zotero_bridge.configure(payload)
                hub_settings.put('zotero_mode', 'official')
            result = {'zotero': zotero_status()}
        else:
            paper = next((p for p in papers() if p['id'] == payload.get('paper_id')), None)
            if paper is None:
                handler.json_response({'error': '这篇论文已移出当前选单'}, 404)
                return
            if hub_settings.setting('zotero_mode', 'official') == 'webdav':
                result = zotero_webdav.queue(paper)
            else:
                result = zotero_bridge.save_paper(paper)
        handler.json_response(result)
    except zotero_bridge.ZoteroError as exc:
        handler.json_response({'error': str(exc)}, exc.status)
    except json.JSONDecodeError:
        handler.json_response({'error': '请求格式无效'}, 400)
    except TypeError:
        handler.json_response({'error': '请求格式无效'}, 400)
    except ValueError as exc:
        handler.json_response({'error': str(exc)}, 400)
    except (OSError, sqlite3.Error, RecursionError):
        handler.json_response({'error': '设置暂时不可用，请重试'}, 503)
