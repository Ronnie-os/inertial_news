"""同一事件识别与去重聚类：主体 + 事件类型 + 核心对象 + 时间窗。"""
from __future__ import annotations

import hashlib
import re
from datetime import datetime

_CJK = re.compile(r"[\u4e00-\u9fff]+")
_ASCII = re.compile(r"[a-z0-9]+")


def parse_dt(s: str) -> datetime:
    return datetime.fromisoformat(s)


def title_tokens(title: str) -> set[str]:
    t = title.lower()
    toks = set(_ASCII.findall(t))
    for run in _CJK.findall(t):
        if len(run) == 1:
            toks.add(run)
        else:
            toks.update(run[i:i + 2] for i in range(len(run) - 1))
    return toks


def jaccard(a: set[str], b: set[str]) -> float:
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def find_entity(text: str, entities: dict[str, list[str]]) -> str | None:
    best: tuple[int, str] | None = None
    for name, aliases in entities.items():
        for alias in aliases:
            if alias in text and (best is None or len(alias) > best[0]):
                best = (len(alias), name)
    return best[1] if best else None


def build_clusters(items: list[dict], entities: dict[str, list[str]]) -> list[dict]:
    """按发布时间顺序聚类；item['_meta'] 需包含 event_type、core。"""
    clusters: list[dict] = []
    for it in sorted(items, key=lambda x: parse_dt(x["published_at"])):
        meta = it["_meta"]
        entity = find_entity(it["title"] + " " + it.get("summary", ""), entities)
        toks = title_tokens(it["title"])
        dt = parse_dt(it["published_at"])
        target = None
        for c in clusters:
            if c["event_type"] != meta["event_type"]:
                continue
            if abs((dt - c["last_dt"]).total_seconds()) > 3 * 86400:
                continue
            if entity and c["entity"]:
                if entity != c["entity"]:
                    continue
                overlap = bool(set(c["objects"]) & set(meta["core"]))
                if overlap or jaccard(c["tokens"], toks) >= 0.35:
                    target = c
                    break
            elif not entity and not c["entity"]:
                if jaccard(c["tokens"], toks) >= 0.5:
                    target = c
                    break
        if target is not None:
            target["items"].append(it)
            target["tokens"] |= toks
            target["objects"] |= set(meta["core"])
            target["last_dt"] = max(target["last_dt"], dt)
        else:
            clusters.append({
                "event_type": meta["event_type"],
                "entity": entity,
                "items": [it],
                "tokens": set(toks),
                "objects": set(meta["core"]),
                "last_dt": dt,
            })

    result: list[dict] = []
    for c in clusters:
        its = c["items"]
        primary = max(
            its,
            key=lambda it: (
                it["_meta"]["authority"],
                -parse_dt(it["published_at"]).timestamp(),
            ),
        )
        supporters = sorted(
            [it for it in its if it is not primary],
            key=lambda it: (-it["_meta"]["authority"], parse_dt(it["published_at"])),
        )
        cid = "evt-" + hashlib.sha1(
            "|".join(sorted(it["id"] for it in its)).encode("utf-8")
        ).hexdigest()[:10]
        result.append({
            "id": cid,
            "event_type": c["event_type"],
            "entity": c["entity"],
            "primary": primary,
            "supporters": supporters,
            "items": its,
        })
    return result
