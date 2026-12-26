"""人工整理/演示数据导入（对应方案中的“人工整理”与 fixture 测试）。"""
from __future__ import annotations

import json
import pathlib
from datetime import datetime

from ..store import item_id
from .rss import CST, to_cst

REQUIRED = ("source_id", "title", "summary", "url", "published_at")


def import_manual_items(path: str | pathlib.Path, source_ids: set[str]) -> tuple[list[dict], list[str]]:
    """读取 JSON 条目文件，校验字段与来源白名单，返回 (条目, 拒绝说明)。"""
    p = pathlib.Path(path)
    with open(p, encoding="utf-8") as f:
        data = json.load(f)
    raw_items = data.get("items", [])
    now = to_cst(datetime.now(tz=CST))
    accepted: list[dict] = []
    rejected: list[str] = []
    for idx, raw in enumerate(raw_items, 1):
        missing = [k for k in REQUIRED if not str(raw.get(k, "")).strip()]
        if missing:
            rejected.append(f"第 {idx} 条缺少字段：{', '.join(missing)}")
            continue
        if raw["source_id"] not in source_ids:
            rejected.append(f"第 {idx} 条来源不在白名单：{raw['source_id']}")
            continue
        url = raw["url"].strip()
        if not url.startswith(("http://", "https://")):
            rejected.append(f"第 {idx} 条链接格式非法")
            continue
        try:
            dt = datetime.fromisoformat(raw["published_at"].replace("Z", "+00:00"))
        except ValueError:
            rejected.append(f"第 {idx} 条发布时间无法解析")
            continue
        accepted.append({
            "id": item_id(raw["source_id"], url),
            "source_id": raw["source_id"],
            "title": raw["title"].strip(),
            "summary": raw["summary"].strip()[:280],
            "url": url,
            "published_at": to_cst(dt),
            "fetched_at": now,
            "published_in": [],
        })
    return accepted, rejected
