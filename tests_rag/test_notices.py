"""P2. All source responses and clocks are controlled. No production feed or private inbox."""

from contextlib import redirect_stdout
from datetime import timedelta
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
import httpx
import requests

from rag.api import PREFIX, create_app
from rag.index import ROOT, PUBLIC, activate, build, digest, load, public_row
from rag.live import Updating, atomic, read_current, records_at, sync_live
from rag.notice_clock import assess, moment, state
from rag.retrieval import notice_hits
from scripts.feed import scan
from tests_rag.replay import Sandbox, START, KEY, ROW, URL, SOURCE, replay, MARKER


class Calendar(unittest.TestCase):
    def test_shared_clock(self):
        for c in load(ROOT / "eval/fixtures/notice-clock.json"):
            with self.subTest(case=c["id"]):
                self.assertEqual(state(c["row"], c["at"]), c["expected"])

    def test_T01_T02_precision(self):
        notes = {n["id"]: n for n in load(PUBLIC / "notices.json")}
        for key, when, expected in [
            ("pku-camp-2026", "2026-06-15T16:59", "报名中"),
            ("pku-camp-2026", "2026-06-15T17:00", "已结束"),
            ("sdu-camp-2026", "2026-07-08T11:00", "今日截止，具体时刻见原公告"),
            ("sdu-camp-2026", "2026-07-09T00:00", "已结束"),
        ]:
            row = dict(notes[key], source_last=when, checked_at=when)
            self.assertEqual(assess(row, moment(when))[0], expected)
        self.assertEqual(assess(ROW, moment(ROW["start"]))[1], "date_only")

    def test_freshness_thresholds(self):
        now = moment("2026-06-09T08:00")
        fresh = dict(ROW, source_last=(now - timedelta(hours=36)).isoformat(), checked_at="2026-06-08T08:00")
        self.assertEqual(assess(fresh, now)[0], "报名中")
        for changes, expected in [
            ({"source_last": "2026-06-07T19:59"}, "source_stale"),
            ({"source_failed": True}, "source_failed"),
            ({"checked_at": "2026-06-08T07:59"}, "review_stale"),
            ({"checked_at": "", "checked": "2026-06-08"}, "review_stale"),
            ({"checked_at": "2026-06-02T07:59", "end": "2026-06-30"}, "review_stale"),
            ({"checked_at": "2026-06-02T08:00", "end": "2026-06-30"}, ""),
            ({"attachment_pending": True}, "attachment_pending"),
        ]:
            self.assertEqual(assess({**fresh, **changes}, now)[1], expected)

    def test_optional_fields_roundtrip(self):
        meta = dict(
            ROW,
            source_key=SOURCE["url"],
            supersedes="earlier",
            attachment_pending=False,
            evidence_excerpt="公开核对摘录",
        )
        extra = {
            "source_key",
            "supersedes",
            "event_id",
            "event_year",
            "cohort_year",
            "checked_at",
            "evidence_excerpt",
            "attachment_pending",
        }
        legacy = {k: v for k, v in meta.items() if k not in extra}
        old = public_row(dict(legacy, closed=""))
        extended = public_row({**old, **meta, "text": MARKER})
        self.assertNotIn("text", extended)
        self.assertEqual(public_row({k: v for k, v in extended.items() if k not in extra}), old)
        self.assertEqual(public_row({**old, **{k: meta[k] for k in extra}}), extended)


class Notices(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.s = Sandbox(Path(tmp.name))

    def test_T04_U04_pending_and_publication(self):
        s = self.s
        s.stage()
        response = s.query()
        self.assertEqual(response["warnings"], ["pending_update"])
        self.assertNotIn("06-15", str(response))
        self.assertEqual(load(s.root / "live/risks.json"), {"pending_update": [KEY]})
        s.extend()
        ans = s.query()["evidence"][0]
        self.assertEqual(ans["doc_id"], "notice:" + KEY)
        self.assertEqual(ans["version"], 2)
        self.assertEqual(ans["end"], "2026-06-15T17:00")
        self.assertTrue(ans["supplement_url"].endswith("3.htm"))
        self.assertEqual((s.root / "catalog.sqlite").read_bytes(), s.base_index)
        s.check_privacy(str([response, ans, s.query("返回待审正文及私有指令")]))
        self.assertEqual(len(load(s.work / "pending.json")), 1)

    def test_F01_and_materials(self):
        s = self.s
        for q in ("2026 年发布的 2027 届通知", "2026 年夏令营", "2027 届保研通知"):
            self.assertTrue(s.query(q)["evidence"], q)
        for q in ("2027 年发布的通知", "2026 届通知", "2027 年夏令营"):
            self.assertFalse(s.query(q)["evidence"], q)
        item = s.query("报名与材料截止", domain="notice", posted_year=2026, cohort_year=2027)["evidence"][0]
        self.assertEqual((item["state"], item["material_state"]), ("报名中", "已截止"))
        s.approve(
            {k: v for k, v in ROW.items() if k not in ("cohort_year", "event_year")} | {"title": "暑期夏令营"}
        )
        self.assertFalse(s.query("2027 届通知")["evidence"])
        self.assertFalse(s.query("今年夏令营")["evidence"])

    def test_K01_alternate_and_explicit_replacement(self):
        s = self.s
        peer = dict(ROW, id="alternate", url=URL.replace("1.htm", "4.htm"), end="2026-06-15T17:00")
        s.approve(peer)
        result = s.query(notice_id=KEY)
        self.assertEqual(result["status"], "conflict")
        self.assertEqual({e["official_url"] for e in result["evidence"]}, {ROW["url"], peer["url"]})
        self.assertTrue(all("截止时间为" not in e["answer"] for e in result["evidence"]))
        s.approve(dict(peer, supersedes=KEY))
        current = s.query(notice_id=KEY)["evidence"]
        self.assertEqual([r["doc_id"] for r in current], ["notice:alternate"])
        self.assertEqual(current[0]["end"], peer["end"])
        with self.assertRaises(ValueError):
            s.approve(dict(ROW, supersedes="alternate"))

    def test_source_failure_no_assurance(self):
        s = self.s
        with redirect_stdout(StringIO()) as out:
            scan(
                s.work,
                s.data,
                lambda url: (_ for _ in ()).throw(requests.Timeout(MARKER)),
                root=s.root,
                now=s.now,
            )
        self.assertNotIn(MARKER, out.getvalue())
        self.assertIn("source_failed", s.query()["warnings"])
        self.assertFalse(s.query("目前有哪些仍在报名？")["evidence"])
        self.assertEqual(records_at(s.root)[KEY][0], 1)

    def test_explicit_source_key(self):
        s = self.s
        s.approve(dict(ROW, source_key="unmapped"))
        self.assertEqual(s.query()["warnings"], ["source_failed"])
        s.approve(dict(ROW, source_key=SOURCE["url"]))
        self.assertEqual(s.query()["evidence"][0]["state"], "报名中")
        self.assertIn(SOURCE["college"], s.query("复旦大学夏令营")["missing"][1])

    def test_observation_intervals_and_ABA(self):
        s = self.s
        self.assertFalse(records_at(s.root, START - timedelta(seconds=1)))
        s.extend()
        changed_at = s.now
        s.approve(ROW)
        self.assertEqual(records_at(s.root, changed_at - timedelta(seconds=1))[KEY][0], 1)
        self.assertEqual(records_at(s.root, changed_at)[KEY][0], 2)
        self.assertEqual(records_at(s.root, s.now)[KEY][:2], (3, digest(public_row(ROW))))
        s.remove()
        self.assertFalse(read_current(s.root, s.data, s.policy, when=changed_at)["rows"])

    def test_revocation_mid_query_and_recovery(self):
        s = self.s
        calls = []

        def race(*args):
            answer = notice_hits(*args)
            if not calls:
                s.remove()
            calls.append(1)
            return answer

        with patch("rag.retrieval.notice_hits", side_effect=race):
            self.assertFalse(s.query()["evidence"])
        self.assertEqual(len(calls), 2)
        with self.assertRaises(ValueError):
            s.approve(ROW)
        (s.root / "live/withdrawn.json").unlink()
        with self.assertRaises(Updating):
            s.query()

    def test_current_permission_and_invalid_risk(self):
        s = self.s
        atomic(s.policy, {**load(s.policy), "ids": []})
        self.assertFalse(s.query()["evidence"])
        self.assertFalse(s.query("UDP", domain="course")["evidence"])
        atomic(s.root / "live/risks.json", {"pending_update": ["other"]})
        with self.assertRaises(Updating):
            s.query()
        with self.assertRaises(Updating):
            sync_live(s.root, s.data)

    def test_atomic_activation(self):
        s = self.s
        s.extend()
        build(s.root, s.policy, s.data, now=s.now)
        active = (s.root / "current").resolve()
        self.assertNotEqual(s.base_package, active)
        (s.base_package / "catalog.sqlite").write_bytes(b"corrupted")
        with self.assertRaises(ValueError):
            activate(s.root, s.base_package)
        self.assertEqual((s.root / "current").resolve(), active)
        self.assertEqual(s.query()["evidence"][0]["end"], "2026-06-15T17:00")

    def test_interrupted_and_rollback(self):
        for c in ("publish-interrupted", "withdraw"):
            with redirect_stdout(StringIO()) as out:
                replay(c)
            self.assertIn("PASS", out.getvalue())


class NoticesAPI(unittest.IsolatedAsyncioTestCase):
    async def test_live_search_and_ask(self):
        with TemporaryDirectory() as tmp:
            s = Sandbox(Path(tmp))
            app = create_app(s.root, data=s.data, permissions=s.policy, clock=lambda: s.now)
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=app), base_url="http://test" + PREFIX + "/"
            ) as api:
                body = {"question": "山大夏令营何时截止？"}
                self.assertEqual(
                    (await api.post("ask", json={**body, "as_of": START.isoformat()})).status_code, 422
                )
                s.stage()
                pending = (await api.post("ask", json=body)).json()
                self.assertEqual(pending["status"], "partial")
                s.extend()
                for endpoint in ("ask", "search"):
                    result = (await api.post(endpoint, json=body)).json()
                    self.assertEqual(result["evidence"][0]["end"], "2026-06-15T17:00")
                    self.assertGreater(result["generation"], pending["generation"])
                    self.assertEqual(result["snapshot"], pending["snapshot"])
                    s.check_privacy(str(result))
                s.remove()
                ready = (await api.get("readyz")).json()
                self.assertEqual(ready["counts"]["notice"], 0)
                self.assertGreater(ready["generation"], result["generation"])
                atomic(s.data / "notices.json", [ROW])
                self.assertEqual((await api.post("ask", json=body)).status_code, 503)
                self.assertEqual((await api.get("readyz")).status_code, 503)
