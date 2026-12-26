"""公开 RSS/Atom 订阅源读取。

合规约束：
- 只读取白名单中已审核、已启用的订阅源地址；
- 仅携带明确 UA 发起一次普通 GET，不携带任何登录凭据；
- 不抓取网页正文、不跟随站内页面、不绕过任何访问限制。
"""
from __future__ import annotations

import email.utils
import html
import re
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone

from .. import config

CST = timezone(timedelta(hours=8))
_TAG_RE = re.compile(r"<[^>]+>")
_WS_RE = re.compile(r"\s+")


def to_cst(dt: datetime) -> str:
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=CST)
    return dt.astimezone(CST).isoformat(timespec="seconds")


def _clean(text: str | None) -> str:
    if not text:
        return ""
    text = html.unescape(_TAG_RE.sub(" ", text))
    return _WS_RE.sub(" ", text).strip()


def _parse_date(raw: str | None) -> datetime | None:
    if not raw:
        return None
    raw = raw.strip()
    try:
        return email.utils.parsedate_to_datetime(raw)
    except (TypeError, ValueError):
        pass
    try:
        return datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except ValueError:
        return None


def parse_feed(raw: bytes, source: dict, limit: int = 50) -> list[dict]:
    """解析 RSS 2.0 或 Atom 文本，返回标准化条目（超出 limit 的忽略）。"""
    root = ET.fromstring(raw)
    tag = root.tag.lower()
    entries: list[dict] = []

    if tag.endswith("rss") or root.find("channel") is not None:
        channel = root.find("channel") if root.find("channel") is not None else root
        for node in channel.findall("item")[:limit]:
            entries.append({
                "title": _clean(node.findtext("title")),
                "url": (node.findtext("link") or "").strip(),
                "summary": _clean(node.findtext("description"))[:280],
                "published_at": _parse_date(node.findtext("pubDate")),
            })
    elif tag.endswith("feed"):
        ns = "{http://www.w3.org/2005/Atom}"
        for node in root.findall(f"{ns}entry")[:limit]:
            link = ""
            for ln in node.findall(f"{ns}link"):
                if ln.get("rel", "alternate") == "alternate":
                    link = ln.get("href", "")
                    break
            entries.append({
                "title": _clean(node.findtext(f"{ns}title")),
                "url": link.strip(),
                "summary": _clean(
                    node.findtext(f"{ns}summary") or node.findtext(f"{ns}content")
                )[:280],
                "published_at": _parse_date(
                    node.findtext(f"{ns}published") or node.findtext(f"{ns}updated")
                ),
            })

    items = []
    for e in entries:
        if not e["title"] or not e["url"] or e["published_at"] is None:
            continue
        if not e["url"].startswith(("http://", "https://")):
            continue
        items.append({
            "source_id": source["id"],
            "title": e["title"],
            "summary": e["summary"],
            "url": e["url"],
            "published_at": to_cst(e["published_at"]),
        })
    return items


def fetch_feed(source: dict, timeout: int = 15, limit: int = 50) -> list[dict]:
    """拉取单个白名单订阅源；不合规或未启用的来源直接拒绝。"""
    reason = config.fetch_block_reason(source)
    if reason:
        raise PermissionError(f"拒绝拉取 {source.get('id')}：{reason}")
    if not source["url"].startswith("https://"):
        raise PermissionError("订阅地址必须为 HTTPS 公开地址")
    req = urllib.request.Request(
        source["url"],
        headers={
            "User-Agent": "InertialNewsMonitor/1.0 (whitelisted public feed reader)",
            "Accept": "application/rss+xml, application/atom+xml, application/xml, text/xml",
        },
        method="GET",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:  # noqa: S310 - 白名单 HTTPS 地址
        raw = resp.read(2_000_000)
    return parse_feed(raw, source, limit=limit)
