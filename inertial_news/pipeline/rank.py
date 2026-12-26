"""优先级评分与 S/A/B/C 分级。"""
from __future__ import annotations

AUTH_WEIGHT = {5: 9, 4: 7, 3: 5, 2: 3, 1: 1}
EVENT_WEIGHT = {
    "融资并购": 5, "政策": 5, "产品发布": 4, "技术标准": 4,
    "订单合作": 3, "业绩人事": 2, "其他": 1,
}
TIER_S, TIER_A, TIER_B = 17, 13, 8


def grade(authority: int, event_type: str, bonus: int, comp: int) -> tuple[int, str]:
    score = AUTH_WEIGHT.get(authority, 1) + EVENT_WEIGHT.get(event_type, 1) + bonus + comp
    if score >= TIER_S:
        tier = "S"
    elif score >= TIER_A:
        tier = "A"
    elif score >= TIER_B:
        tier = "B"
    else:
        tier = "C"
    # 来源级别封顶：综合类+自媒体不得进入 S/A；自媒体仅作线索
    if authority <= 1:
        tier = "C"
    elif authority == 2 and tier in ("S", "A"):
        tier = "B"
    return score, tier
