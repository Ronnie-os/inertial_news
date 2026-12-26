"""领域相关性、事件分类、影响词与信息完整度分析。"""
from __future__ import annotations

import re


def _hits(low_text: str, terms: list[str]) -> list[str]:
    return sorted({t for t in terms if t.lower() in low_text}, key=len, reverse=True)


def term_hits(title: str, summary: str, kw: dict) -> tuple[list[str], list[str]]:
    low = f"{title} {summary}".lower()
    return _hits(low, kw["core_terms"]), _hits(low, kw["adjacent_terms"])


def classify_event(title: str, summary: str, kw: dict) -> str:
    """命中关键词按长度计分：标题权重 2、摘要权重 1，取最高分；同分按配置优先级。"""
    title_low = (title or "").lower()
    summary_low = (summary or "").lower()
    priority = kw.get("event_priority", [])
    best, best_score = "其他", 0

    def rank_of(name: str) -> int:
        return priority.index(name) if name in priority else len(priority)

    for etype, words in kw["event_keywords"].items():
        score = 0
        for w in words:
            w_low = w.lower()
            if w_low in title_low:
                score += len(w) * 2
            if w_low in summary_low:
                score += len(w)
        if score == 0:
            continue
        if score > best_score or (score == best_score and rank_of(etype) < rank_of(best)):
            best, best_score = etype, score
    return best


def impact_bonus(title: str, summary: str, kw: dict) -> int:
    low = f"{title} {summary}".lower()
    s_hits = sum(1 for t in kw.get("impact_terms", {}).get("S", []) if t.lower() in low)
    a_hits = sum(1 for t in kw.get("impact_terms", {}).get("A", []) if t.lower() in low)
    return min(3, s_hits * 2 + a_hits)


def completeness(title: str, summary: str) -> int:
    score = 0
    if len(summary or "") >= 30:
        score += 1
    if re.search(r"\d", f"{title} {summary}"):
        score += 1
    return score
