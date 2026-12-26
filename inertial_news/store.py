"""本地 JSON 存储：条目、已发布记录与期次索引。"""
from __future__ import annotations

import hashlib
import json
import pathlib

from . import config


def item_id(source_id: str, url: str) -> str:
    return hashlib.sha1(f"{source_id}|{url}".encode("utf-8")).hexdigest()[:12]


class Store:
    def __init__(self, path: pathlib.Path | None = None):
        self.path = path or (config.VAR_DIR / "store.json")
        self.items: dict[str, dict] = {}
        self.issues: list[dict] = []
        self._load()

    def _load(self) -> None:
        if self.path.exists():
            with open(self.path, encoding="utf-8") as f:
                data = json.load(f)
            self.items = data.get("items", {})
            self.issues = data.get("issues", [])

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with open(self.path, "w", encoding="utf-8") as f:
            json.dump(
                {"items": self.items, "issues": self.issues},
                f, ensure_ascii=False, indent=2,
            )

    def add_items(self, new_items: list[dict]) -> tuple[int, int]:
        added = skipped = 0
        for it in new_items:
            if it["id"] in self.items:
                skipped += 1
                continue
            it.setdefault("published_in", [])
            self.items[it["id"]] = it
            added += 1
        return added, skipped

    def mark_published(self, item_ids: list[str], issue_id: str) -> None:
        for iid in item_ids:
            it = self.items.get(iid)
            if it is not None and issue_id not in it["published_in"]:
                it["published_in"].append(issue_id)

    def record_issue(self, issue: dict) -> None:
        self.issues = [i for i in self.issues if i["issue_id"] != issue["issue_id"]]
        self.issues.append(issue)

    def all_items(self) -> list[dict]:
        return list(self.items.values())
