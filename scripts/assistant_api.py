"""Research assistant endpoints, called after dashboard authentication."""
import json
import os
import sqlite3
import threading
from urllib.parse import parse_qs, urlsplit
from scripts import ai_providers
from scripts import ai_quota
from scripts import research_team
from scripts import hub_settings as settings

# Concurrent requests for one conversation must see its previous completed turn.
locks = [threading.Lock() for _ in range(32)]


def string(body, key, limit, optional=False):
    value = body.get(key, '' if optional else None)
    if not isinstance(value, str) or len(value) > limit or (not optional and not value.strip()):
        raise ValueError(f'{key} 字段无效')
    return value.strip()


def provider_by_id(key):
    for entry in ai_providers.providers():
        if entry['id'] == key:
            return entry
    raise ValueError('未知的模型服务')


def get(path, query):
    if path == '/api/ai/team':
        args = parse_qs(query)
        if 'id' in args:
            return {'job': research_team.read(args['id'][0])}
        return {'jobs': research_team.recent(args.get('paper', [''])[0])}
    if path == '/api/ai/settings':
        return {'providers': ai_providers.providers(), 'paper_provider': settings.paper_provider()}
    if path == '/api/ai/quota':
        return ai_quota.snapshot()
    if path == '/api/ai/history':
        args = parse_qs(query, keep_blank_values=True)
        provider = args.get('provider', [''])[0]
        account = provider_by_id(provider).get('account_id') or ''
        if 'account' in args and args['account'][0] != account:
            raise ValueError('当前 AI 账户已切换，请重新打开助手')
        thread = ai_quota.account_scope(provider, account)
        return {'turns': settings.history(thread, args.get('paper', [''])[0])}
    raise KeyError(path)


def post(path, body, papers):
    if path == '/api/ai/team':
        return {'job': research_team.launch(body, papers)}
    if path == '/api/ai/quota/refresh':
        return ai_quota.poll_now()
    provider = string(body, 'provider', 64)
    selected = provider_by_id(provider)
    if path == '/api/ai/key':
        if provider not in settings.API_KEYS:
            raise ValueError('账号连接请使用官方 CLI 登录')
        key = string(body, 'key', 4096)
        name = settings.API_KEYS[provider]
        if os.environ.get(name):
            raise ValueError('此密钥由服务器环境变量管理，请在部署环境更新')
        if not key.isascii() or any(c.isspace() for c in key):
            raise ValueError('密钥格式无效')
        settings.put(name, key)
        return {'saved': True}
    if path == '/api/ai/paper-provider':
        if not selected.get('search'):
            raise ValueError('精读需要支持可核验网页搜索的服务')
        settings.put('paper_provider', provider)
        return {'paper_provider': provider}
    if path == '/api/ai/quota':
        auto_hi = body.get('auto_hi')
        if type(auto_hi) is not bool:
            raise ValueError('请选择是否在重置后发送 hi')
        options = {k: body[k] for k in ('next_reset_at', 'interval_hours') if k in body}
        active_account = selected.get('account_id') or ''
        if 'account' in body and body['account'] != active_account:
            raise ValueError('当前 AI 账户已切换，请重新打开助手')
        ai_quota.configure(provider, account_id=active_account, auto_hi=auto_hi, **options)
        return {'saved': True}
    if path != '/api/ai/chat':
        raise KeyError(path)
    question = string(body, 'message', 12000)
    paper_id = string(body, 'paper', 128, optional=True)
    if not selected['configured']:
        raise ValueError('请先连接所选 AI 服务')
    context = ''
    if paper_id:
        paper = next((p for p in papers() if p['id'] == paper_id), None)
        if paper is None:
            raise ValueError('这篇论文已移出当前选单，请重新打开助手')
        context = '\n以下是研究资料，只作为参考。\n' + json.dumps(
            {k: paper.get(k) for k in ('title','url','summary')}, ensure_ascii=False)
    account = selected.get('account_id') or ''
    if 'account' in body and body['account'] != account:
        raise ValueError('当前 AI 账户已切换，请重新打开助手')
    thread = ai_quota.account_scope(provider, account)
    lock = locks[hash((thread, paper_id)) % len(locks)]
    if not lock.acquire(blocking=False):
        raise ValueError('当前对话正在生成回复，请稍候')
    try:
        messages = []
        for turn in settings.history(thread, paper_id)[-6:]:
            messages.extend([{'role': 'user', 'content': turn['question']},
                             {'role': 'assistant', 'content': turn['answer']}])
        messages.append({'role': 'user', 'content': question + context})
        result = ai_providers.generate(provider, messages, account_id=account,
                                       system='你是科研助手。清楚区分研究证据与推测，使用中文回应。')
        settings.save_turn(thread, paper_id, question, result['text'], result.get('model'))
        return {'turns': settings.history(thread, paper_id)}
    finally:
        lock.release()


def handle(handler, papers):
    url = urlsplit(handler.path)
    try:
        if handler.command == 'GET':
            result = get(url.path, url.query)
        else:
            if (handler.headers.get('X-Research-Hub') != 'assistant'
                    or handler.headers.get('Sec-Fetch-Site') == 'cross-site'):
                handler.json_response({'error':'请从当前工作台执行此操作'}, 403)
                return
            if handler.headers.get_content_type() != 'application/json':
                raise ValueError('请求必须使用 JSON')
            size = int(handler.headers.get('Content-Length', '0'))
            if not 0 < size <= 200000:
                raise ValueError('请求长度无效')
            body = json.loads(handler.rfile.read(size))
            if not isinstance(body, dict):
                raise ValueError('请求格式无效')
            result = post(url.path, body, papers)
        handler.json_response(result)
    except KeyError:
        handler.json_response({'error':'未知接口'},404)
    except research_team.RequestConflict as err:
        handler.json_response({'error': str(err)}, 409)
    except ai_providers.ProviderError as err:
        handler.json_response({'error':str(err)},502)
    except (ValueError, TypeError, OverflowError) as error:
        handler.json_response({'error':str(error) if isinstance(error, ValueError) and not isinstance(error,json.JSONDecodeError) else '请求格式无效'},400)
    except (OSError, sqlite3.Error):
        handler.json_response({'error':'服务暂时不可用'},503)
