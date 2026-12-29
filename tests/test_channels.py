"""Exercise shared collection and approval without network requests."""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from bs4 import BeautifulSoup

from scripts.feed import CHANNELS, collect, publish, read, save, scan, withdraw
from scripts.opportunities import reviewed_item


def page(html):
    return BeautifulSoup(html, "html.parser")


class ChannelTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.work = Path(tmp.name) / "private"
        self.data = Path(tmp.name) / "data"
        self.listing = next(c for c in CHANNELS if c["section"] == "competitions")
        self.profile = next(c for c in CHANNELS if "faculty.ustc.edu.cn" in c["url"])
        self.item = dict(
            id="contest",
            section="competitions",
            title="校内选拔赛",
            type="程序设计",
            org="山东师范大学",
            source_key=self.listing["url"],
            url="https://bkjy.sdnu.edu.cn/info/1371/111.htm",
            checked="2026-12-20",
            summary="公开摘要",
            text="PRIVATE_BODY",
            dates=[dict(at="2027-01-20", label="报名", diff="PRIVATE_DIFF")],
        )
        self.out = self.data / "opportunities.json"

    def test_discover_deduplicate_and_track_after_pagination(self):
        url = self.item["url"]
        listing = (
            '<a href="/info/1371/111.htm#first"><h4 class="he_title5">校内选拔赛</h4></a>' * 2
            + '<a href="//other.example/info/1371/1.htm">其他竞赛</a>'
            + '<a href="/info/1371/222.htm">竞赛获奖名单</a>'
        )
        body = "报名"
        requests = []

        def fetch(link):
            requests.append(link)
            if link == self.listing["url"]:
                return page(listing)
            return page(f'<div class="v_news_content">{body}</div>')

        inbox, snapshot = {}, {}
        collect(self.listing, inbox, snapshot, fetch)
        self.assertEqual(requests, [self.listing["url"], url])
        self.assertEqual(inbox[url]["section"], "competitions")
        inbox.clear()
        collect(self.listing, inbox, snapshot, fetch)
        self.assertFalse(inbox)
        listing = '<a href="/info/1371/333.htm">学校通知</a>'
        body = "报名延期"
        collect(self.listing, inbox, snapshot, fetch, tracked=[self.item])
        self.assertIn("+报名延期", inbox[url]["diff"])
        body = "报名"
        collect(self.listing, inbox, snapshot, fetch, tracked=[self.item])
        self.assertFalse(inbox)

    def test_single_page_changes_and_failed_refresh_keep_approved(self):
        url = self.profile["url"]
        row = dict(self.item, id="profile", section="labs", url=url, source_key=url, dates=[], ongoing=True)
        save(self.work / "reviewed.json", [row])
        publish(self.work, self.data)
        original = self.out.read_bytes()
        html = '<div id="rightside"><div class="content">科研实习</div></div>'

        def fetch(link):
            self.assertEqual(link, url)
            return page(html)

        with patch("scripts.feed.CHANNELS", [self.profile, self.listing]):
            self.assertFalse(scan(self.work, self.data, fetch, section="labs"))
            save(self.work / "pending.json", {})
            html = html.replace("科研实习", "硕士招生")
            self.assertFalse(scan(self.work, self.data, fetch, section="labs"))
            self.assertIn("+硕士招生", read(self.work / "pending.json", {})[url]["diff"])
            html = "<html></html>"
            self.assertTrue(scan(self.work, self.data, fetch, section="labs"))
        self.assertTrue(read(self.data / "sources.json", {})[url]["failed"])
        self.assertEqual(original, self.out.read_bytes())

    def test_publish_update_and_withdraw(self):
        save(self.work / "pending.json", {self.item["url"]: {"text": "PRIVATE_BODY"}})
        save(self.work / "reviewed.json", [self.item])
        publish(self.work, self.data)
        self.assertFalse(read(self.work / "pending.json", {}))
        self.assertNotIn("PRIVATE", self.out.read_text())
        self.assertEqual(read(self.out, [])[0]["dates"][0]["zone"], "Asia/Shanghai")
        update = dict(self.item, id="different", title="选拔赛延期")
        save(self.work / "reviewed.json", [update])
        publish(self.work, self.data)
        (row,) = read(self.out, [])
        self.assertEqual((row["id"], row["title"]), ("contest", "选拔赛延期"))
        withdraw(self.work / "rag-dev", self.data, "contest")
        self.assertEqual(read(self.out, None), [])
        save(self.work / "reviewed.json", [update])
        with self.assertRaises(ValueError):
            publish(self.work, self.data)

    def test_malformed_and_cross_source_records(self):
        for change in [
            dict(section="labs"),
            dict(url="https://other.example/"),
            dict(checked="2026-02-30"),
            dict(dates=[dict(at="2027-01-20", label="摘要", zone="AoE")]),
        ]:
            with self.subTest(change=change), self.assertRaises(ValueError):
                reviewed_item(dict(self.item, **change))
        notice = dict(
            id="original",
            school="山东大学",
            college="计算机学院",
            type="夏令营",
            title="报名",
            posted="2026-05-01",
            checked="2026-05-02",
            summary="通知",
            url="https://www.cs.sdu.edu.cn/123",
        )
        save(self.data / "notices.json", [notice])
        save(self.work / "reviewed.json", [dict(notice, title="延期"), dict(self.item, checked="2026-02-30")])
        with self.assertRaises(ValueError):
            publish(self.work, self.data)
        self.assertEqual(read(self.data / "notices.json", []), [notice])
        self.assertFalse(self.out.exists())
