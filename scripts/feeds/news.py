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


BYLINE_PREFIX = re.compile(
    r"^(?:机器之心(?:编辑部|报道|整理|编译)|(?:编辑|作者|撰文|编译|整理|来源|选自)\s*[｜|：:]\s*(?:[A-Za-z][A-Za-z._-]{0,18}|[\u4e00-\u9fff·]{2,8}))\s*"
)
BYLINE_ONLY = re.compile(
    r"^(?:机器之心(?:编辑部|报道|整理|编译)|(?:编辑|作者|撰文|编译|整理|来源|选自)\s*[｜|：:].{0,40}|点击上方.+|关注我们.+)$"
)
END_PUNCT = tuple("。！？!?.”’）)\"")
_LEAD_CACHE = {}


def clean_byline(text):
    value = re.sub(r"\s+", " ", str(text or "")).strip()
    while True:
        updated = BYLINE_PREFIX.sub("", value).strip()
        if updated == value:
            break
        value = updated
    return value


def first_paragraph(text, limit=600):
    lines = [re.sub(r"\s+", " ", line).strip() for line in str(text or "").splitlines()]
    candidates = []
    for line in lines:
        if not line or "茶馆" in line or BYLINE_ONLY.match(line):
            continue
        cleaned = clean_byline(line)
        if not cleaned or BYLINE_ONLY.match(cleaned):
            continue
        candidates.append(cleaned)
    for item in candidates:
        if len(item) >= 16:
            return item[:limit]
    return candidates[0][:limit] if candidates else ""


def is_likely_truncated(raw_text, cleaned_text):
    raw = (raw_text or "").strip()
    clean = (cleaned_text or "").strip()
    if not clean:
        return True
    if not clean.endswith(END_PUNCT):
        return True
    return 88 <= len(raw) <= 100 and not raw.endswith(END_PUNCT)


class WeChatLeadParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.content_depth = 0
        self.para_depth = 0
        self.current = []
        self.paragraphs = []

    def handle_starttag(self, tag, attrs):
        attrs_map = dict(attrs)
        if self.content_depth:
            self.content_depth += 1
        elif attrs_map.get("id") == "js_content":
            self.content_depth = 1
        if self.content_depth and tag in ("p", "section", "blockquote"):
            if self.para_depth == 0:
                self.current = []
            self.para_depth += 1
        elif self.para_depth and tag == "br":
            self.current.append("\n")

    def handle_endtag(self, tag):
        if self.content_depth:
            if self.para_depth and tag in ("p", "section", "blockquote"):
                self.para_depth -= 1
                if self.para_depth == 0:
                    text = "".join(self.current).strip()
                    if text:
                        self.paragraphs.append(text)
                    self.current = []
            self.content_depth -= 1

    def handle_data(self, data):
        if self.content_depth and self.para_depth:
            self.current.append(data)


class TelegramEmbedParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.depth = 0
        self.parts = []

    def handle_starttag(self, tag, attrs):
        attrs_map = dict(attrs)
        classes = attrs_map.get("class", "").split()
        if self.depth:
            self.depth += 1
        elif tag == "div" and ("tgme_widget_message_text" in classes or "js-message_text" in classes):
            self.depth = 1
        if self.depth and tag == "br":
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if self.depth and tag == "div":
            self.depth -= 1

    def handle_data(self, data):
        if self.depth:
            self.parts.append(data)


def read_article_html(url, timeout=8):
    request = Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Safari/605.1.15",
            "Accept-Language": "zh-CN,zh;q=0.9",
        },
    )
    with urlopen(request, timeout=timeout) as response:
        body = response.read(MAX_BYTES + 1)
    if len(body) > MAX_BYTES:
        raise ValueError("文章页面过大")
    return body.decode("utf-8", errors="replace")


def fetch_first_paragraph(item):
    """Return the cleaned first paragraph for an article, fetching the full lead if a legacy snapshot truncated it."""
    article_id = str(item.get("id", ""))
    cached = _LEAD_CACHE.get(article_id)
    if cached:
        return cached
    raw_excerpt = str(item.get("excerpt", ""))
    existing = first_paragraph(raw_excerpt)
    url = str(item.get("url", ""))
    if existing and not is_likely_truncated(raw_excerpt, existing):
        result = {"paragraph": existing, "fetched": False}
        _LEAD_CACHE[article_id] = result
        return result
    try:
        parsed = urlsplit(url)
        extracted = ""
        if parsed.scheme in ("http", "https") and parsed.hostname == "t.me" and re.fullmatch(r"/zaihuapd/\d+", parsed.path):
            embed_url = f"https://t.me{parsed.path}?embed=1"
            raw = read_article_html(embed_url, timeout=5)
            parser = TelegramEmbedParser()
            parser.feed(raw)
            lines = [s.strip() for s in "".join(parser.parts).splitlines() if s.strip()]
            body_lines = lines[1:] if len(lines) > 1 else lines
            extracted = first_paragraph("\n".join(body_lines))
        elif parsed.scheme in ("http", "https") and parsed.hostname == "mp.weixin.qq.com":
            raw = read_article_html(wechat_url(url), timeout=8)
            parser = WeChatLeadParser()
            parser.feed(raw)
            extracted = first_paragraph("\n".join(parser.paragraphs))
        if extracted:
            result = {"paragraph": extracted, "fetched": True}
            _LEAD_CACHE[article_id] = result
            return result
    except Exception:
        pass
    return {"paragraph": existing, "fetched": False}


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
