"""DeepSeek 摘要增强（可选）。

仅对白名单内合法公开来源的条目做“基于原文标题与摘要的事实型摘要重写”：
- 不引入原文没有的事实、数字、评价或预测；
- 数字一致性校验：输出中的数字必须在原文中出现；
- 未配置 DEEPSEEK_API_KEY 时自动跳过，不影响本地生成。
"""
from __future__ import annotations

import json
import os
import re
import time
import urllib.error
import urllib.request

API_URL = os.environ.get("DEEPSEEK_API_URL", "https://api.deepseek.com/chat/completions")
MODEL = os.environ.get("DEEPSEEK_MODEL", "deepseek-chat")

SYSTEM_PROMPT = (
    "你是惯性导航产业情报编辑。仅依据用户给出的新闻标题与来源摘要，"
    "用简体中文输出一段不超过80字的事实型摘要：保留主体、动作与关键数字（金额、性能指标、时间等）。"
    "禁止添加原文没有的信息、数字、评价、预测或背景推断；禁止使用夸张措辞。"
    "若来源摘要已足够清晰，可沿用其关键事实但不要逐句照抄。"
    "只输出摘要正文，不要标题、前缀、引号或解释。"
)


def available() -> bool:
    return bool(os.environ.get("DEEPSEEK_API_KEY", "").strip())


def _post(payload: dict, key: str, timeout: int = 40) -> dict:
    req = urllib.request.Request(
        API_URL,
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {key}",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:  # noqa: S310 - 固定 HTTPS 官方接口
        return json.loads(resp.read().decode("utf-8"))


def validate_summary(text: str, title: str, summary: str) -> str:
    clean = re.sub(r"\s+", " ", (text or "").strip()).strip("\"“”'")
    if len(clean) < 8:
        raise ValueError("摘要过短")
    if len(clean) > 120:
        raise ValueError("摘要超长")
    source = f"{title} {summary}"
    src_nums = set(re.findall(r"\d+(?:\.\d+)?", source))
    out_nums = set(re.findall(r"\d+(?:\.\d+)?", clean))
    extra = out_nums - src_nums
    if extra:
        raise ValueError(f"摘要包含原文未出现的数字：{sorted(extra)}")
    return clean


def summarize(title: str, summary: str, timeout: int = 40) -> tuple[str, dict]:
    key = os.environ.get("DEEPSEEK_API_KEY", "").strip()
    if not key:
        raise RuntimeError("未配置 DEEPSEEK_API_KEY")
    payload = {
        "model": MODEL,
        "temperature": 0.1,
        "max_tokens": 160,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": f"标题：{title}\n来源摘要：{summary or '（来源未提供摘要，仅依据标题）'}"},
        ],
    }
    data = _post(payload, key, timeout=timeout)
    content = data["choices"][0]["message"]["content"]
    return validate_summary(content, title, summary), data.get("usage", {})


def enrich_items(items: list[dict], limit: int = 20, interval: float = 0.3) -> dict:
    """为尚未生成 AI 摘要的白名单条目补充 summary_ai；返回统计。"""
    from .ingest.rss import CST, to_cst
    from datetime import datetime

    stats = {"candidates": 0, "done": 0, "failed": 0, "tokens": 0}
    pending = [it for it in items if not it.get("summary_ai")]
    pending.sort(key=lambda x: x.get("published_at", ""), reverse=True)
    pending = pending[: max(0, limit)]
    stats["candidates"] = len(pending)
    for it in pending:
        if not it.get("title"):
            continue
        try:
            text, usage = summarize(it["title"], it.get("summary", ""))
            it["summary_ai"] = text
            it["ai_model"] = MODEL
            it["ai_enriched_at"] = to_cst(datetime.now(tz=CST))
            stats["done"] += 1
            stats["tokens"] += int(usage.get("total_tokens") or 0)
            time.sleep(interval)
        except (urllib.error.HTTPError, urllib.error.URLError, KeyError, ValueError, RuntimeError) as exc:
            stats["failed"] += 1
            print(f"跳过 {it.get('id')}：{exc}")
            if isinstance(exc, urllib.error.HTTPError) and exc.code in (401, 403, 429):
                break
    return stats
