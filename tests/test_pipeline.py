import unittest
import xml.etree.ElementTree as ET

from inertial_news import config
from inertial_news.ingest.rss import parse_feed
from inertial_news.pipeline import cluster, rank


def _src(**kw):
    base = {
        "id": "t1", "name": "测试源", "type": "rss", "access": "public_feed",
        "category": "official", "authority": 5, "url": "https://example.com/feed.xml",
        "enabled": True, "requires_login": False, "bypass_required": False,
        "terms_reviewed": True, "authorized_evidence": "公开 RSS", "license_notes": "仅摘要",
    }
    base.update(kw)
    return base


class ComplianceTest(unittest.TestCase):
    def test_clean_source_passes(self):
        self.assertEqual(config.source_problems(_src()), [])
        self.assertIsNone(config.fetch_block_reason(_src()))

    def test_login_and_bypass_blocked(self):
        self.assertTrue(config.source_problems(_src(requires_login=True)))
        self.assertTrue(config.source_problems(_src(bypass_required=True)))
        self.assertIsNotNone(config.fetch_block_reason(_src(bypass_required=True)))

    def test_scraper_type_blocked(self):
        probs = config.source_problems(_src(type="html_scrape"))
        self.assertTrue(any("抓取" in p for p in probs))
        self.assertIsNotNone(config.fetch_block_reason(_src(type="html_scrape")))

    def test_disabled_source_not_fetchable(self):
        self.assertIn("未启用", config.fetch_block_reason(_src(enabled=False)))


class RankTest(unittest.TestCase):
    def test_self_media_never_above_c(self):
        self.assertEqual(rank.grade(1, "融资并购", 3, 2)[1], "C")

    def test_general_media_capped_at_b(self):
        self.assertEqual(rank.grade(2, "融资并购", 3, 2)[1], "B")

    def test_official_policy_can_be_s(self):
        self.assertEqual(rank.grade(5, "政策", 2, 2)[1], "S")


class ClusterTest(unittest.TestCase):
    def _item(self, iid, source, title, summary, authority, event, core, ts):
        return {
            "id": iid, "source_id": source, "title": title, "summary": summary,
            "published_at": ts, "published_in": [],
            "_meta": {"authority": authority, "event_type": event, "core": core},
        }

    def test_same_entity_event_objects_merge(self):
        a = self._item("a", "s1", "北辰惯导发布新一代MEMS IMU", "零偏0.5", 5, "产品发布", ["IMU", "MEMS"], "2026-12-26T09:10:00+08:00")
        b = self._item("b", "s2", "北辰惯导推出战术级MEMS惯导新品", "零偏0.5", 4, "产品发布", ["惯导", "MEMS"], "2026-12-26T10:20:00+08:00")
        clusters = cluster.build_clusters([a, b], {"北辰惯导": ["北辰惯导"]})
        self.assertEqual(len(clusters), 1)
        self.assertIs(clusters[0]["primary"], a)
        self.assertEqual([x["id"] for x in clusters[0]["supporters"]], ["b"])

    def test_different_event_not_merged(self):
        a = self._item("a", "s1", "北辰惯导发布新一代MEMS IMU", "零偏0.5", 5, "产品发布", ["IMU", "MEMS"], "2026-12-26T09:10:00+08:00")
        b = self._item("b", "s2", "北辰惯导中标MEMS惯导订单", "批量交付", 4, "订单合作", ["惯导", "MEMS"], "2026-12-25T10:20:00+08:00")
        self.assertEqual(len(cluster.build_clusters([a, b], {"北辰惯导": ["北辰惯导"]})), 2)

    def test_unknown_entity_uses_title_similarity(self):
        a = self._item("a", "s1", "某公司发布战术级惯性测量单元新品", "零偏0.5", 5, "产品发布", ["惯性测量单元"], "2026-12-26T09:10:00+08:00")
        b = self._item("b", "s2", "某公司推出战术级惯性测量单元新品", "零偏0.5", 4, "产品发布", ["惯性测量单元"], "2026-12-26T10:20:00+08:00")
        self.assertEqual(len(cluster.build_clusters([a, b], {})), 1)


class RssParseTest(unittest.TestCase):
    def test_parse_rss_items(self):
        raw = b"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0"><channel><title>T</title>
<item><title>A</title><link>https://example.com/a</link>
<description>&lt;p&gt;hello&lt;/p&gt;</description><pubDate>Sat, 26 Dec 2026 01:10:00 GMT</pubDate></item>
<item><title>B</title><link>https://example.com/b</link><description>world</description></item>
</channel></rss>"""
        items = parse_feed(raw, _src())
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["title"], "A")
        self.assertEqual(items[0]["summary"], "hello")
        self.assertEqual(items[0]["published_at"], "2026-12-26T09:10:00+08:00")


if __name__ == "__main__":
    unittest.main()
