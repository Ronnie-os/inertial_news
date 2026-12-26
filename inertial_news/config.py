"""配置加载与数据源合规校验。"""
from __future__ import annotations

import json
import pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
CONFIG_DIR = ROOT / "config"
DATA_DIR = ROOT / "data"
VAR_DIR = ROOT / "var"
REPORTS_DIR = ROOT / "reports"

# 允许的来源类型；网页抓取类来源一律禁止
ALLOWED_TYPES = {"rss", "atom", "authorized_api", "manual"}
NETWORK_TYPES = {"rss", "atom", "authorized_api"}
FORBIDDEN_TYPES = {"html_scrape", "scraper", "crawler", "webpage"}
ALLOWED_ACCESS = {"public_feed", "licensed_api", "manual"}
ALLOWED_CATEGORIES = {
    "official", "regulator", "industry_media", "financial_media",
    "general_media", "self_media", "aggregator",
}

DISCLAIMER = (
    "本报告内容基于合法公开渠道获取的信息整理，仅供参考，不构成任何投资、采购或技术决策建议。"
    "信息以原始来源为准，本产品不对其准确性、完整性与时效性作明示或默示保证。"
    "如来源方或权利人对内容有异议，请联系我们及时处理。"
)


def _load(path: pathlib.Path) -> dict:
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def load_keywords() -> dict:
    return _load(CONFIG_DIR / "keywords.json")


def load_entities() -> dict:
    return _load(CONFIG_DIR / "entities.json")["entities"]


def load_sources() -> list[dict]:
    return _load(CONFIG_DIR / "sources.json")["sources"]


def load_companies() -> list[dict]:
    return _load(CONFIG_DIR / "companies.json")["companies"]


def source_problems(src: dict) -> list[str]:
    """返回数据源合规问题列表；空列表表示通过白名单校验。"""
    problems: list[str] = []
    stype = src.get("type")
    if stype in FORBIDDEN_TYPES:
        problems.append("类型为网页抓取，不在允许范围内")
    elif stype not in ALLOWED_TYPES:
        problems.append(f"未知来源类型：{stype}")
    if src.get("requires_login"):
        problems.append("需要登录后访问")
    if src.get("bypass_required"):
        problems.append("需要绕过访问限制")
    if src.get("access") not in ALLOWED_ACCESS:
        problems.append(f"不允许的访问方式：{src.get('access')}")
    if src.get("category") not in ALLOWED_CATEGORIES:
        problems.append("来源类别未登记")
    if src.get("authority") not in (1, 2, 3, 4, 5):
        problems.append("权威级别须为 1-5")
    if not src.get("name") or not src.get("id"):
        problems.append("缺少名称或 ID")
    if stype in NETWORK_TYPES:
        if not src.get("url"):
            problems.append("缺少订阅地址")
        if not src.get("terms_reviewed"):
            problems.append("使用条款/robots 尚未审核")
        if not src.get("authorized_evidence"):
            problems.append("缺少合法性依据说明")
        if src.get("access") == "licensed_api" and not src.get("license_notes"):
            problems.append("授权 API 缺少授权范围说明")
    return problems


def fetch_block_reason(src: dict) -> str | None:
    """返回禁止联网拉取的原因；None 表示允许拉取公开订阅源。"""
    if src.get("type") not in NETWORK_TYPES:
        return "该来源不是可拉取的订阅源/授权接口"
    problems = source_problems(src)
    if problems:
        return "；".join(problems)
    if not src.get("enabled"):
        return "来源未启用"
    return None
