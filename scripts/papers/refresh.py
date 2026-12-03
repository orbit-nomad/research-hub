#!/usr/bin/env python3
"""Build the daily radar digest. Python 3.9+, configured AI provider and Poppler."""
import argparse
import concurrent.futures
import datetime as dt
import fcntl
import html
from http.client import HTTPException
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unicodedata
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

HERE = Path(__file__).resolve().parent
# Allow direct invocation from any directory.
if not __package__:
    sys.path.insert(0, str(HERE.parents[1]))

from scripts import ai_providers
from scripts.hub_settings import paper_provider
from scripts.ideas import sync_papers
from scripts.workbench_settings import paper_count
from scripts.papers import extra_venues
from scripts.papers.programs import aaai_awards, aaai_orals, acl

RADAR = "https://embodied-ai-radar.com/data/index.json"
CCF = "https://www.ccf.org.cn/Academic_Evaluation/By_category/2026-03-31/870181.shtml"
# Current AI category in the seventh CCF edition (March 2026).
HOSTS = {"NeurIPS": "neurips.cc", "ICML": "icml.cc",
         "CVPR": "cvpr.thecvf.com", "ICCV": "iccv.thecvf.com", "ICLR": "iclr.cc"}
LEVELS = ("Best Paper", "Outstanding Paper", "Oral", "Spotlight", "Highlight")
TZ = ZoneInfo("Asia/Shanghai")


def get(url, limit=80_000_000):
    request = Request(url, headers={"User-Agent": "Research-Hub/1.0", "Accept": "*/*"})
    with urlopen(request, timeout=50) as response:
        blob = response.read(limit + 1)
    if len(blob) > limit:
        raise ValueError("远程文件超过大小限制")
    return blob


def write_json(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent,
                                     suffix=".tmp", delete=False) as out:
        json.dump(obj, out, ensure_ascii=False, indent=2)
        out.write("\n")
    Path(out.name).replace(path)


def read_json(path, default):
    return json.loads(path.read_text()) if path.exists() else default


def read_cache(path):
    # The official program and digest caches can be rebuilt independently.
    try:
        record = read_json(path, {})
    except (ValueError, FileNotFoundError):
        return {}
    return record if isinstance(record, dict) else {}


def key(title):
    title = unicodedata.normalize("NFKC", html.unescape(title)).casefold()
    return "".join(ch for ch in title if ch.isalnum())


def award(decision):
    if re.search(r"reject|withdraw|candidate|nominee", decision, re.I):
        return None
    return next((level for level in LEVELS if re.search(
        rf"\b{level}\b", decision, re.I)), None)


def special_page(host, year, slug, level):
    """CVPR moved highlight decisions to a separate official program page."""
    url = f"https://{host}/virtual/{year}/events/{slug}"
    page = get(url).decode()
    pattern = rf'<a\s+href="(/virtual/{year}/(?:poster|oral)/\d+)">([^<]+)</a>'
    result = []
    for path, title in re.findall(pattern, page):
        result.append((key(title), level, f"https://{host}{path}"))
    if not result:
        raise ValueError(f"会议页面尚无可识别的论文 {url}")
    return result


def catalog(venue, year, today, cache, candidates):
    host = HOSTS.get(venue)
    url = f"https://{host}/static/virtual/data/{venue.lower()}-{year}-orals-posters.json"
    path = cache / f"{venue}-{year}.json"
    saved = read_cache(path)
    cached_rows = saved.get("rows")
    if not isinstance(cached_rows, list) or not all(
        isinstance(row, list) and len(row) == 3 and all(isinstance(v, str) for v in row)
        and row[1] in LEVELS for row in cached_rows
    ):
        cached_rows = None
    try:
        age = (today - dt.date.fromisoformat(saved.get("date", ""))).days
    except (TypeError, ValueError):
        age = -1
    lifetime = 1 if year == today.year else 30
    if venue != "AAAI" and cached_rows is not None and 0 <= age < lifetime:
        warning = saved.get("warning")
        if warning is None or isinstance(warning, str):
            return cached_rows, warning
    rows = []
    warning = None
    try:
        if venue in extra_venues.YEARS:
            rows = extra_venues.rows(venue, year, get, key)
        elif venue == "ACL":
            rows = acl(year, get, key)
        elif venue == "AAAI":
            rows = aaai_awards(year, get, key)
            rows.extend(aaai_orals(year, get, key, candidates))
        elif venue == "CVPR" and year == 2026:
            for slug, level in (("Highlights2026", "Highlight"), ("Oral", "Oral")):
                rows.extend(special_page(host, year, slug, level))
        else:
            document = json.loads(get(url))
            if not isinstance(document, dict) or not isinstance(document.get("results"), list):
                raise ValueError("官网节目单格式无效")
            if document.get("next"):
                warning = f"{venue} {year} 仅取得官网节目单首页"
            for event in document["results"]:
                if not isinstance(event, dict):
                    raise ValueError("官网节目单记录格式无效")
                path_part = event.get("virtualsite_url") or ""
                if not isinstance(path_part, str) or not path_part.startswith(f"/virtual/{year}/"):
                    continue
                meta = str(event.get("sourceurl") or "") + " " + str(event.get("session") or "")
                if (re.search("workshop|tutorial|short paper|journal track|blog track", meta, re.I)
                        or event.get("event_type") not in {"Poster", "Oral", "Spotlight", "Highlight"}):
                    continue
                level = award(event.get("decision") or event.get("event_type") or "")
                if level:
                    rows.append((key(event["name"]), level, f"https://{host}{path_part}"))
        write_json(path, {"date": str(today), "rows": rows, "warning": warning})
    except HTTPError as exc:
        if exc.code == 404 and year == today.year and cached_rows is None and not rows:
            return [], f"{venue} {year} 节目单尚不可用"
        warning = f"{venue} {year} 官网 HTTP {exc.code}"
        rows.extend(cached_rows or [])
    except (ValueError, OSError, HTTPException, KeyError, TypeError, subprocess.SubprocessError) as exc:
        rows.extend(cached_rows or [])
        warning = f"{venue} {year} 节目单更新失败 ({type(exc).__name__})"
    return rows, warning


def submitted(arxiv_id):
    source = get(f"https://arxiv.org/abs/{arxiv_id}", limit=2_000_000).decode()
    match = re.search(r'<meta name="citation_date" content="(\d{4}/\d{2}/\d{2})"', source)
    if not match:
        raise ValueError(f"arXiv {arxiv_id} 缺少首发日期")
    return str(dt.date.fromisoformat(match[1].replace("/", "-")))


def discover(today, cache, previous, limit):
    radar = json.loads(get(RADAR))
    candidates = {}
    for paper in radar["items"]:
        if not isinstance(paper, dict):
            continue
        arxiv_id = paper.get("a") or paper.get("id", "")
        title = paper.get("t")
        if not isinstance(arxiv_id, str) or not re.fullmatch(r"\d{4}\.\d{4,5}", arxiv_id):
            continue
        normalized = key(title) if isinstance(title, str) else ""
        if normalized:
            candidates.setdefault(normalized, {})[arxiv_id] = paper
    if not candidates:
        raise ValueError("Radar 索引未提供有效的 arXiv 记录")
    programs = [(v, y) for v in [*HOSTS, "AAAI", "ACL"] for y in range(today.year - 2, today.year + 1)
                if v != "ICCV" or y % 2 == 1]
    programs.extend((v, y) for v, years in extra_venues.YEARS.items() for y in years
                    if today.year - 2 <= y <= today.year)
    eligible, warnings = {}, []
    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
        tasks = [(v, y, pool.submit(catalog, v, y, today, cache, candidates)) for v, y in programs]
        for venue, year, task in tasks:
            rows, warning = task.result()
            if warning:
                warnings.append(warning)
            for title, level, url in rows:
                match = candidates.get(title, {})
                if len(match) != 1:
                    continue
                arxiv_id, paper = next(iter(match.items()))
                if arxiv_id in eligible and LEVELS.index(eligible[arxiv_id]["award"]) <= LEVELS.index(level):
                    continue
                eligible[arxiv_id] = {
                    "id": arxiv_id, "title": paper["t"], "authors": paper.get("au", ""),
                    "venue": f"{venue} {year}", "award": level, "evidenceUrl": url,
                    "ccfUrl": extra_venues.CCF_URL if venue in extra_venues.YEARS else CCF,
                    "radarUrl": f"https://embodied-ai-radar.com/search.html?q={arxiv_id}",
                    "url": f"https://arxiv.org/abs/{arxiv_id}", "pdfUrl": f"https://arxiv.org/pdf/{arxiv_id}",
                }
    if not eligible and warnings:
        raise RuntimeError("；".join(warnings))
    items = []
    # Modern arXiv serials increase with submission order within each YYMM.
    ordered = sorted(eligible, key=lambda s: tuple(map(int, s.split("."))), reverse=True)
    for arxiv_id in ordered[:limit]:
        paper = eligible[arxiv_id]
        old = previous.get(arxiv_id, {})
        paper["date"] = old.get("date") or submitted(arxiv_id)
        items.append(paper)
    return items, warnings


def valid_summary(summary):
    headings = list(re.finditer(
        r'^##\s+(\d+)[.、．)）\s]+[^\n]+$', summary, re.M))
    if [m[1] for m in headings] != [str(i) for i in range(0, 14)]:
        return False
    ends = [m.start() for m in headings[1:]] + [len(summary)]
    return (all(len(summary[m.end():end].strip()) >= 20 for m, end in zip(headings, ends))
            and len(set(re.findall(r'\]\(https?://[^) ]+\)', summary))) >= 2)


def generate(paper):
    with tempfile.TemporaryDirectory(prefix="research-paper-") as work:
        work = Path(work)
        pdf = get(paper["pdfUrl"])
        if not pdf.startswith(b"%PDF"):
            raise ValueError("arXiv 未返回 PDF")
        (work / "paper.pdf").write_bytes(pdf)
        subprocess.run(["pdftotext", "-layout", "paper.pdf", "paper.txt"], check=True,
                       cwd=work, capture_output=True, timeout=120)
        paper_text = (work / "paper.txt").read_text(encoding="utf-8")
        if len(paper_text.strip()) < 1000:
            raise ValueError("PDF 文本提取不完整")

    metadata = {k: paper[k] for k in ("id", "title", "url", "pdfUrl", "evidenceUrl")}
    message = "论文元数据\n" + json.dumps(metadata, ensure_ascii=False) + "\n\nPDF 全文\n" + paper_text
    provider = paper_provider()
    result = ai_providers.generate(
        provider, [{"role": "user", "content": message}],
        system=(HERE / "prompt.md").read_text(encoding="utf-8"),
        search=True, research={"title": paper["title"], "id": paper["id"]},
    )
    # The shared adapter requires actual search evidence when search=True.
    summary = result["text"].strip()
    if not valid_summary(summary):
        raise ValueError("精读缺少完整的全局认知、十三节或来源链接")
    return {
        "summary": summary,
        "summaryProvider": result["provider"],
        "summaryModel": result.get("model"),
        "summarySources": result.get("sources", []),
    }


SUMMARY_KEYS = ("summary", "summaryProvider", "summaryModel", "summarySources")


def run(data, discover_only):
    clock = dt.datetime.now(TZ)
    target = data / "papers.json"
    seed = read_json(HERE / "seed.json", {"items": []})
    previous = read_json(target, {})
    bundled = {p["id"]: p for p in seed["items"]}
    published = {p["id"]: p for p in previous.get("items", [])}
    limit = paper_count()
    cache = data / ".paper-cache"
    try:
        items, warnings = discover(clock.date(), cache, bundled | published, limit)
    except Exception as exc:
        previous = previous or seed
        previous.update(status="error", message=f"本轮未完成，保留上次选单。{exc}",
                        checkedAt=clock.isoformat())
        write_json(target, previous)
        return 1
    if len(items) < limit:
        warnings.append(f"当前官方资料仅核验 {len(items)} 篇，设定为 {limit} 篇")
    def publish():
        missing = sum(p["summaryStatus"] != "ready" for p in items)
        messages = warnings + ([f"{missing} 篇精读待生成或重试"] if missing else [])
        write_json(target, {"date": str(clock.date()), "updatedAt": dt.datetime.now(TZ).astimezone(
            dt.timezone.utc).isoformat(), "status": "partial" if messages else "ok",
            "message": "；".join(messages) or "已核对会议官网并完成精读", "items": items})

    for paper in items:
        paper_id = paper["id"]
        path = cache / "summaries" / (paper_id + ".json")
        cached = read_cache(path)
        paper.update(summary="", summaryStatus="pending")
        for record in (published.get(paper_id, {}), cached, bundled.get(paper_id, {})):
            summary = record.get("summary")
            if isinstance(summary, str) and summary.strip() and record.get("summaryStatus", "ready") == "ready":
                digest = {k: record[k] for k in SUMMARY_KEYS if k in record}
                paper.update(digest, summaryStatus="ready")
                if cached != digest:
                    write_json(path, digest)
                break

    publish()
    failed = False
    for paper in items:
        if discover_only or paper["summaryStatus"] == "ready":
            continue
        try:
            digest = generate(paper)
        except (OSError, HTTPException, ValueError, RuntimeError, subprocess.SubprocessError) as exc:
            paper.update(summaryStatus="error", summaryError=str(exc))
            print(f'{paper["id"]}: {exc}', flush=True)
            failed = True
        else:
            write_json(cache / "summaries" / (paper["id"] + ".json"), digest)
            paper.update(digest, summaryStatus="ready")
        publish()
    sync_papers(data, items)
    return int(failed)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, default=Path(os.environ.get(
        "RESEARCH_HUB_DATA_DIR", HERE.parents[1] / "data")))
    parser.add_argument("--discover-only", action="store_true", help="只核验选单，保留已有精读")
    args = parser.parse_args()
    os.environ["RESEARCH_HUB_DATA_DIR"] = str(args.data_dir.resolve())
    args.data_dir.mkdir(parents=True, exist_ok=True)
    with (args.data_dir / ".papers.lock").open("a+") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            print("已有论文刷新正在运行")
            return 0
        return run(args.data_dir, args.discover_only)


if __name__ == "__main__":
    raise SystemExit(main())
