"""Shared Workbench preferences and same-origin settings endpoints."""
import json
import sqlite3

import hub_settings
import zotero_bridge

DEFAULTS = {
    'opacity': 70, 'blur': True, 'reduce_motion': False,
    'quota_display': 'used', 'paper_count': 5,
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
    saved = {key: payload[key] for key in DEFAULTS}
    hub_settings.put('workbench_preferences', json.dumps(saved))
    return saved


def handle(handler, path, papers):
    try:
        if handler.command == 'GET':
            handler.json_response({'preferences': preferences(), 'zotero': zotero_bridge.status()})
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
        elif path == '/api/settings/zotero':
            result = {'zotero': zotero_bridge.configure(payload)}
        else:
            paper = next((p for p in papers() if p['id'] == payload.get('paper_id')), None)
            if paper is None:
                handler.json_response({'error': '这篇论文已移出当前选单'}, 404)
                return
            result = zotero_bridge.save_paper(paper)
        handler.json_response(result)
    except zotero_bridge.ZoteroError as exc:
        handler.json_response({'error': str(exc)}, exc.status)
    except json.JSONDecodeError:
        handler.json_response({'error': '请求格式无效'}, 400)
    except ValueError as exc:
        handler.json_response({'error': str(exc)}, 400)
    except (OSError, sqlite3.Error, RecursionError):
        handler.json_response({'error': '设置暂时不可用，请重试'}, 503)
