"""Run two independent research agents and give their reports to a synthesis agent."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing, contextmanager
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import sqlite3
from uuid import uuid4

from scripts import ai_providers

POOL = ThreadPoolExecutor(max_workers=3, thread_name_prefix='research-team')
INSTRUCTIONS = {
    'analyst': '你是研究分析员。界定研究问题，解释可能机制，依据给定资料提出可检验的实验。区分已有证据和推测。',
    'reviewer': '你是独立评审。先独立阅读问题与资料，检查可识别性、基线、最脆弱假设与可能反例，提出关键验证方法。',
    'editor': '你是科研团队的综合负责人。参考两份独立意见，区分共识与分歧，对分歧判断现有证据能否裁决。给出回答和下一步实验。'
}


def stamp():
    return datetime.now(timezone.utc).isoformat()


@contextmanager
def database():
    directory = Path(os.environ['RESEARCH_HUB_DATA_DIR'])
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    with closing(sqlite3.connect(directory / 'research_team.sqlite3', timeout=10)) as db, db:
        db.row_factory = sqlite3.Row
        db.executescript('''
            CREATE TABLE IF NOT EXISTS jobs (
                id TEXT PRIMARY KEY, request_id TEXT UNIQUE, paper TEXT NOT NULL, message TEXT NOT NULL,
                provider TEXT NOT NULL, status TEXT NOT NULL, answer TEXT NOT NULL DEFAULT '',
                error TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL, updated_at TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS steps (
                job TEXT NOT NULL, role TEXT NOT NULL, provider TEXT NOT NULL, status TEXT NOT NULL,
                text TEXT NOT NULL DEFAULT '', error TEXT NOT NULL DEFAULT '', PRIMARY KEY(job,role));
            CREATE INDEX IF NOT EXISTS jobs_paper ON jobs(paper,created_at);
        ''')
        yield db


def recover():
    # An interrupted paid request may have reached the provider. Never resubmit it implicitly.
    with database() as db:
        # Older versions committed the editor's answer before completing the job.
        db.execute("""UPDATE jobs SET status='completed', error='', updated_at=?, answer=(
                        SELECT text FROM steps WHERE job=jobs.id AND role='editor')
                      WHERE status IN ('running','failed') AND EXISTS (
                        SELECT 1 FROM steps WHERE job=jobs.id AND role='editor' AND status='completed')""",
                   (stamp(),))
        db.execute("UPDATE steps SET status='failed',error='服务重启，任务中断' WHERE status IN ('waiting','running')")
        db.execute("UPDATE jobs SET status='failed',error='服务重启，已保存完成的步骤', updated_at=? WHERE status='running'", (stamp(),))


def _job(db, row):
    result = dict(row)
    result.pop('request_id', None)
    result['steps'] = [dict(step) for step in db.execute(
        "SELECT role,provider,status,text,error FROM steps WHERE job=? ORDER BY rowid", (row['id'],))]
    return result


def read(job_id):
    with database() as db:
        db.execute('BEGIN')
        row = db.execute('SELECT * FROM jobs WHERE id=?', (job_id,)).fetchone()
        if row is None:
            raise KeyError(job_id)
        return _job(db, row)


def recent(paper):
    with database() as db:
        db.execute('BEGIN')
        rows = db.execute('SELECT * FROM jobs WHERE paper=? ORDER BY created_at DESC LIMIT 20', (paper,)).fetchall()
        return [_job(db, row) for row in rows]


class RequestConflict(ValueError):
    pass


def launch(body, papers):
    question = body.get('message')
    if not isinstance(question, str) or not 0 < len(question.strip()) <= 12000:
        raise ValueError('请输入 1–12000 字的研究问题')
    paper_id = body.get('paper', '')
    request_id = body.get('request_id')
    if not isinstance(paper_id, str) or len(paper_id) > 128:
        raise ValueError('论文编号无效')
    if request_id is not None and (not isinstance(request_id, str) or not 1 <= len(request_id) <= 100):
        raise ValueError('请求编号无效')
    roles = body.get('roles')
    if not isinstance(roles, dict):
        raise ValueError('请选择团队成员')
    providers = {role: roles.get(role) if role != 'editor' else body.get('provider') for role in INSTRUCTIONS}
    job_id = uuid4().hex
    with database() as db:
        db.execute('BEGIN IMMEDIATE')
        if request_id:
            old = db.execute('SELECT * FROM jobs WHERE request_id=?', (request_id,)).fetchone()
            if old:
                previous = _job(db, old)
                previous_roles = {step['role']: step['provider'] for step in previous['steps']}
                if old['paper'] != paper_id or old['message'] != question.strip() or previous_roles != providers:
                    raise RequestConflict('请求编号已用于不同的协作任务')
                return previous
        if db.execute("SELECT COUNT(*) FROM jobs WHERE status='running'").fetchone()[0] >= 3:
            raise ValueError('已有三个协作任务正在运行，请稍后再提交')
        available = {p['id']: p for p in ai_providers.providers() if p['configured']}
        if not all(isinstance(pid, str) and pid in available for pid in providers.values()):
            raise ValueError('请为每个角色选择已连接的服务')
        material = ''
        if paper_id:
            paper = next((p for p in papers() if p['id'] == paper_id), None)
            if paper is None:
                raise ValueError('论文已移出当前选单')
            material = '\n参考资料\n' + json.dumps({k: paper.get(k) for k in ('title','url','summary')}, ensure_ascii=False)
        t = stamp()
        db.execute("INSERT INTO jobs(id,request_id,paper,message,provider,status,created_at,updated_at) VALUES(?,?,?,?,?,'running',?,?)",
                   (job_id, request_id, paper_id, question.strip(), providers['editor'], t, t))
        db.executemany("INSERT INTO steps(job,role,provider,status) VALUES(?,?,?,'waiting')",
                       [(job_id, role, provider) for role, provider in providers.items()])
    channels = {role: available[pid] for role, pid in providers.items()}
    POOL.submit(_run, job_id, channels, question.strip() + material)
    return read(job_id)


def _step(job, role, channel, prompt):
    with database() as db:
        db.execute("UPDATE steps SET status='running' WHERE job=? AND role=?", (job, role))
    try:
        # An explicit empty ID pins the server default, even if a profile is activated later.
        options = {'account_id': channel['account_id']} if channel.get('auth_mode') == 'api' else {}
        result = ai_providers.generate(channel['id'], [{'role':'user', 'content':prompt}],
                                       system=INSTRUCTIONS[role] + ' 未做外部检索时请勿声称已经检索。', **options)
        text = result['text']
    except Exception as exc:
        message = str(exc) if isinstance(exc, ai_providers.ProviderError) else '该角色调用未完成'
        with database() as db:
            db.execute("UPDATE steps SET status='failed',error=? WHERE job=? AND role=?", (message, job, role))
        raise RuntimeError(message) from exc
    with database() as db:
        db.execute("UPDATE steps SET status='completed',text=? WHERE job=? AND role=?", (text, job, role))
        if role == 'editor':
            db.execute("UPDATE jobs SET status='completed',answer=?,updated_at=? WHERE id=?", (text, stamp(), job))
    return text


def _run(job, channels, prompt):
    try:
        with ThreadPoolExecutor(max_workers=2) as team:
            futures = {role: team.submit(_step, job, role, channels[role], prompt) for role in ('analyst','reviewer')}
            reports = {role: worker.result() for role, worker in futures.items()}
        _step(job, 'editor', channels['editor'], prompt + '\n\n小组意见（待评估）\n' + json.dumps(reports, ensure_ascii=False))
    except Exception:
        with database() as db:
            db.execute("UPDATE steps SET status='failed',error='前置步骤未完成' WHERE job=? AND status='waiting'", (job,))
            db.execute("UPDATE jobs SET status='failed',error='协作未完成，请查看各角色结果',updated_at=? WHERE id=?", (stamp(), job))
