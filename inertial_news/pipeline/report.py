"""日/周报内容模型构建：窗口筛选、相关性、去重、分级、排序、截断。"""
from __future__ import annotations

from collections import Counter
from datetime import datetime, timedelta, timezone

from .. import config
from ..store import item_id
from . import cluster as cluster_mod
from . import rank, relevance

CST = timezone(timedelta(hours=8))
TIER_ORDER = {"S": 0, "A": 1, "B": 2, "C": 3}
CATEGORY_LABEL = {
    "official": "官方", "regulator": "监管部门", "industry_media": "行业媒体",
    "financial_media": "财经媒体", "general_media": "综合媒体", "self_media": "自媒体",
    "aggregator": "新闻聚合",
}
GROUP_OF_EVENT = {
    "融资并购": "公司动态", "订单合作": "公司动态", "业绩人事": "公司动态",
    "产品发布": "产品与技术", "技术标准": "产品与技术",
    "政策": "政策与标准", "其他": "其他动态",
}
GROUP_ORDER = ["公司动态", "产品与技术", "政策与标准", "其他动态"]
DAILY_MAX, WEEKLY_MAX, HEADLINE_MAX = 10, 25, 5


def evaluate_item(item: dict, source: dict, kw: dict) -> dict:
    title, summary = item["title"], item.get("summary", "")
    core, adj = relevance.term_hits(title, summary, kw)
    strong_terms = set(kw.get("strong_terms", []))
    strong = [t for t in core if t in strong_terms]
    event_type = relevance.classify_event(title, summary, kw)
    bonus = relevance.impact_bonus(title, summary, kw)
    comp = relevance.completeness(title, summary)
    score, tier = rank.grade(source["authority"], event_type, bonus, comp)
    return {
        "core": core, "strong": strong, "adjacent": adj,
        "event_type": event_type, "impact_bonus": bonus, "completeness": comp,
        "score": score, "tier": tier, "authority": source["authority"],
        "source_name": source["name"],
        "source_category": CATEGORY_LABEL.get(source.get("category"), "其他"),
    }


def build_report(kind: str, as_of: datetime, items: list[dict], sources: list[dict],
                 kw: dict, entities: dict) -> dict:
    if kind not in ("daily", "weekly"):
        raise ValueError(f"未知报告类型：{kind}")
    src_map = {s["id"]: s for s in sources}
    if kind == "daily":
        start = as_of - timedelta(hours=24)
        max_total = DAILY_MAX
        issue_id = f"D{as_of:%Y-%m-%d}"
        period_label = f"{start:%Y-%m-%d %H:%M} ~ {as_of:%Y-%m-%d %H:%M}"
        title = f"惯性导航产业情报日报 · {as_of:%Y-%m-%d}"
    else:
        start = as_of - timedelta(days=7)
        max_total = WEEKLY_MAX
        iso = as_of.isocalendar()
        issue_id = f"W{iso.year}-W{iso.week:02d}"
        period_label = f"{start:%Y-%m-%d} ~ {as_of:%Y-%m-%d}"
        title = f"惯性导航产业情报周报 · {iso.year} 年第 {iso.week} 周"

    print_dt = cluster_mod.parse_dt
    window = [it for it in items if start <= print_dt(it["published_at"]) <= as_of]
    window.sort(key=lambda x: print_dt(x["published_at"]))

    excluded: Counter = Counter()
    valid: list[dict] = []
    skipped_c = 0
    noise_terms = kw.get("exclude_title_terms", [])
    for it in window:
        if any(term in it["title"] for term in noise_terms):
            excluded["行情快讯/非事件信息"] += 1
            continue
        src = src_map.get(it["source_id"])
        if src is None:
            excluded["来源不在白名单"] += 1
            continue
        if config.source_problems(src):
            excluded["来源合规校验未通过"] += 1
            continue
        meta = evaluate_item(it, src, kw)
        if not meta["core"]:
            if meta["adjacent"]:
                excluded["仅命中相邻领域词，无惯性导航核心词"] += 1
            else:
                excluded["领域无关"] += 1
            continue
        if not meta["strong"] and not meta["adjacent"]:
            excluded["仅命中通用传感器词，缺少惯性导航场景"] += 1
            continue
        if meta["tier"] == "C":
            # C 级（含自媒体线索）不进入聚类与佐证，仅计数备查
            excluded["C 级（来源级别或影响不足）"] += 1
            skipped_c += 1
            continue
        v = dict(it)
        if it.get("summary_ai"):
            v["summary"] = it["summary_ai"]
        v["_meta"] = meta
        valid.append(v)

    clusters = cluster_mod.build_clusters(valid, entities)

    selected: list[dict] = []
    already_covered = 0
    for c in clusters:
        if kind == "weekly" and all(it.get("published_in") for it in c["items"]):
            already_covered += 1
            continue
        selected.append(c)

    def sort_key(c: dict):
        p = c["primary"]
        m = p["_meta"]
        return (TIER_ORDER[m["tier"]], -m["score"], -print_dt(p["published_at"]).timestamp())

    selected.sort(key=sort_key)
    truncated = max(0, len(selected) - max_total)
    selected = selected[:max_total]

    tiers = Counter(c["primary"]["_meta"]["tier"] for c in selected)
    event_counts = Counter(c["primary"]["_meta"]["event_type"] for c in selected)
    entity_counts = Counter(c["entity"] or "未识别主体" for c in selected)

    if kind == "daily":
        headline = [c for c in selected if c["primary"]["_meta"]["tier"] in ("S", "A")][:HEADLINE_MAX]
        headline_ids = {id(c) for c in headline}
        others = [c for c in selected if id(c) not in headline_ids]
        groups: dict[str, list[dict]] = {g: [] for g in GROUP_ORDER}
        for c in others:
            groups[GROUP_OF_EVENT.get(c["event_type"], "其他动态")].append(c)
        sections_items = None
    else:
        headline = [c for c in selected if c["primary"]["_meta"]["tier"] in ("S", "A")]
        others = [c for c in selected if c["primary"]["_meta"]["tier"] == "B"]
        groups = {g: [] for g in GROUP_ORDER}
        for c in others:
            groups[GROUP_OF_EVENT.get(c["event_type"], "其他动态")].append(c)
        sections_items = selected

    # 引用来源清单（按入选条目统计）
    used_sources: list[str] = []
    for c in selected:
        for it in [c["primary"], *c["supporters"]]:
            label = f"{it['_meta']['source_name']}（{it['_meta']['source_category']}）"
            if label not in used_sources:
                used_sources.append(label)

    stats = {
        "scanned": len(window),
        "relevant": len(valid),
        "clusters": len(clusters),
        "selected": len(selected),
        "truncated": truncated,
        "already_covered": already_covered,
        "skipped_c": skipped_c,
        "tiers": {t: tiers.get(t, 0) for t in ("S", "A", "B")},
        "excluded": dict(excluded),
        "event_counts": dict(event_counts),
        "entity_counts": dict(entity_counts),
    }

    return {
        "kind": kind,
        "issue_id": issue_id,
        "title": title,
        "generated_at": datetime.now(CST).isoformat(timespec="seconds"),
        "as_of": as_of.isoformat(timespec="seconds"),
        "period_start": start.isoformat(timespec="seconds"),
        "period_end": as_of.isoformat(timespec="seconds"),
        "period_label": period_label,
        "stats": stats,
        "headline": headline,
        "others": others,
        "groups": groups,
        "selected": sections_items if sections_items is not None else selected,
        "sources_used": used_sources,
    }


def new_item(raw: dict) -> dict:
    return {"id": item_id(raw["source_id"], raw["url"]), **raw}
