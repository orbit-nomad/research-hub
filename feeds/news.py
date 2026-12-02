"""Fetch article metadata and permalinks from two public, read-only sources."""

import hashlib
import json
import os
import re
import tempfile
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import parse_qs, urlsplit, urlunsplit
from urllib.request import Request, urlopen
from xml.etree import ElementTree

WECHAT = "机器之心"
TELEGRAM = "在花科技圈"
WECHAT_RSS = "https://raw.githubusercontent.com/osnsyc/Wechat-Scholar/main/channels/gh_dbc0a5474692.xml"
TELEGRAM_PAGE = "https://t.me/s/zaihuapd"
MAX_BYTES = 8 * 1024 * 1024


def read_url(url):
    request = Request(url, headers={"User-Agent": "ResearchHub/1.0 (public feed reader)"})
    with urlopen(request, timeout=20) as response:
        body = response.read(MAX_BYTES + 1)
    if len(body) > MAX_BYTES:
        raise ValueError("订阅源响应过大")
    return body


def utc(value):
    if not value.tzinfo:
        raise ValueError("发布时间缺少时区")
    return value.astimezone(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def first_paragraph(text, limit=320):
    lines = [re.sub(r"\s+", " ", line).strip() for line in str(text or "").splitlines()]
    for line in lines:
        if line and "茶馆" not in line:
            return line[:limit]
    return ""


def article(source, title, url, date, excerpt=""):
    return {
        "id": hashlib.sha256(url.encode()).hexdigest()[:20],
        "source": source, "title": title.strip()[:200], "url": url,
        "published_at": utc(date), "excerpt": first_paragraph(excerpt),
    }


class PlainText(HTMLParser):
    BLOCK_TAGS = {"p", "br", "div", "li", "h1", "h2", "h3", "h4", "h5", "h6", "blockquote"}

    def __init__(self):
        super().__init__()
        self.parts = []

    def handle_starttag(self, tag, attrs):
        if tag in self.BLOCK_TAGS:
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if tag in self.BLOCK_TAGS:
            self.parts.append("\n")

    def handle_data(self, data):
        self.parts.append(data)


def wechat_url(raw):
    parts = urlsplit(raw)
    if parts.hostname != "mp.weixin.qq.com" or parts.scheme not in ("http", "https"):
        raise ValueError("链接必须指向微信公众号原文")
    query = parse_qs(parts.query)
    if "__biz" in query and query["__biz"] != ["MzA3MzI4MjgzMw=="]:
        raise ValueError("非机器之心公众号")
    return urlunsplit(("https", "mp.weixin.qq.com", parts.path, parts.query, ""))


def wechat_items(body):
    root = ElementTree.fromstring(body)
    if root.findtext("channel/title", "").strip() != WECHAT:
        raise ValueError("RSS 频道名称与机器之心不匹配")
    items = []
    for node in root.findall("channel/item"):
        try:
            title = node.findtext("title")
            if not title:
                continue
            url = wechat_url(node.findtext("link", ""))
            date = parsedate_to_datetime(node.findtext("pubDate", ""))
            plain = PlainText()
            plain.feed(node.findtext("description", ""))
            items.append(article(WECHAT, title, url, date, "".join(plain.parts)))
        except (TypeError, ValueError):
            continue
    return items


class TelegramPosts(HTMLParser):
    """Collect the actual message body and its publication time, excluding quoted replies."""
    def __init__(self):
        super().__init__()
        self.posts = []
        self.post = None
        self.text_depth = 0

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "div":
            path = attrs.get("data-post", "")
            if re.fullmatch(r"zaihuapd/\d+", path, re.I):
                self.post = {"url": "https://t.me/" + path, "text": [], "time": ""}
                self.posts.append(self.post)
                self.text_depth = 0
            if self.text_depth:
                self.text_depth += 1
            elif self.post and "js-message_text" in attrs.get("class", "").split():
                self.text_depth = 1
        if self.post and tag == "time":
            self.post["time"] = attrs.get("datetime", "")
        if self.text_depth and tag == "br":
            self.post["text"].append("\n")

    def handle_endtag(self, tag):
        if tag == "div" and self.text_depth:
            self.text_depth -= 1

    def handle_data(self, data):
        if self.text_depth:
            self.post["text"].append(data)


def telegram_items(body):
    parser = TelegramPosts()
    parser.feed(body.decode("utf-8"))
    items = []
    for post in parser.posts:
        lines = [s.strip() for s in "".join(post["text"]).splitlines() if s.strip()]
        if not lines or not post["time"]:
            continue
        date = datetime.fromisoformat(post["time"])
        excerpt = lines[1] if len(lines) > 1 and "茶馆" not in lines[1] else ""
        items.append(article(TELEGRAM, lines[0], post["url"], date, excerpt))
    return items


def synchronize(data_dir: Path):
    data_dir.mkdir(parents=True, exist_ok=True)
    target = data_dir / "news.json"
    previous = {"sources": [], "items": []}
    for cache in (target, Path(__file__).with_name("seed") / "news.json"):
        try:
            saved = json.loads(cache.read_text("utf-8"))
            if isinstance(saved["sources"], list) and isinstance(saved["items"], list):
                previous = saved
                break
        except (OSError, ValueError, TypeError, KeyError):
            continue
    checked = utc(datetime.now(timezone.utc))
    config = [(WECHAT, os.getenv("JIQIZHIXIN_RSS_URL", WECHAT_RSS), wechat_items),
              (TELEGRAM, TELEGRAM_PAGE, telegram_items)]

    def update(spec):
        name, url, parse = spec
        old = next((s for s in previous["sources"] if s["name"] == name), {})
        by_id = {i["id"]: i for i in previous["items"] if i["source"] == name}
        # A custom relay URL may carry credentials. Only expose the public upstream.
        state = {"name": name, "url": WECHAT_RSS if name == WECHAT else TELEGRAM_PAGE,
                 "updated_at": old.get("updated_at"), "checked_at": checked}
        try:
            incoming = parse(read_url(url))
            if not incoming:
                raise ValueError("未解析到带日期和原文链接的条目")
            by_id.update({i["id"]: i for i in incoming})
            state.update(status="ok", updated_at=checked, message="已同步")
        except Exception as exc:
            state.update(status="stale" if by_id else "error",
                         message=f"同步失败（{type(exc).__name__}）")
        items = sorted(by_id.values(), key=lambda i: i["published_at"], reverse=True)[:80]
        return state, items

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(update, config))
    sources = [s for s, _ in results]
    items = sorted((i for _, group in results for i in group),
                   key=lambda i: i["published_at"], reverse=True)
    result = {"sources": sources, "items": items, "checked_at": checked,
              "updated_at": max((s["updated_at"] for s in sources if s["updated_at"]), default=None)}
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=data_dir, delete=False) as temp:
        json.dump(result, temp, ensure_ascii=False, indent=2)
        temp.write("\n")
    os.replace(temp.name, target)
    return result
