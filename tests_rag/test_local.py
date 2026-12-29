from contextlib import closing
from datetime import datetime
import json
from pathlib import Path
import sqlite3
import subprocess
from tempfile import TemporaryDirectory
import unittest

import httpx

from rag.api import create_app, PREFIX
from rag.index import ROOT, PUBLIC, Sections, build, connect, load, reviewed
from rag.retrieval import retrieve, state

FIXTURES = ROOT / "eval/fixtures"
SUITE = load(FIXTURES / "regression.json")
CASES = {row["id"]: row for row in SUITE["cases"]}
NOW = datetime.fromisoformat(SUITE["as_of"])


class Local(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        cls.root = Path(temp.name)
        cls.manifest = build(cls.root)

    def run_query(self, text, **scope):
        with closing(connect(self.root)) as db:
            return retrieve(db, text, scope, now=NOW)

    def test_catalog_parity_and_files(self):
        script = "import conf from './vite.config.ts';console.log(conf.define.__COURSES__)"
        vite = json.loads(
            subprocess.check_output(
                ["node", "--experimental-strip-types", "--input-type=module", "-e", script], cwd=ROOT
            )
        )
        cli = json.loads(subprocess.check_output(["node", "scripts/catalog.mjs"], cwd=ROOT))
        self.assertEqual(vite, cli)
        self.assertEqual([c["id"] for c in cli], ["network", "structures", "os", "algorithm"])
        for c in cli:
            for file in c["files"]:
                original = ROOT / "public" / file["path"].lstrip("/")
                self.assertEqual(file["size"], original.stat().st_size)
                self.assertEqual(file["id"], original.name.removesuffix(".md"))

    def test_regression_inventory(self):
        schema = load(ROOT / "eval/regression.schema.json")
        required = set(schema["properties"]["cases"]["items"]["required"])
        self.assertEqual(len(CASES), 20)
        self.assertEqual(len(CASES), len(SUITE["cases"]))
        for row in CASES.values():
            self.assertTrue(required <= row.keys())
            self.assertTrue(all(row[k] for k in required))
        self.assertEqual(
            {x for x in CASES if CASES[x]["stage"] == "P1"}, {"C01", "C02", "C03", "C04", "T03", "U01"}
        )

    def test_repeatable_readonly_index(self):
        self.assertEqual(self.manifest, build(self.root))
        self.assertEqual(self.manifest["counts"], {"intro": 4, "markdown": 9, "notice": 4})
        with closing(connect(self.root)) as db:
            count, distinct = db.execute("SELECT count(*), count(DISTINCT chunk_id) FROM chunks").fetchone()
            self.assertEqual(count, distinct)
            self.assertEqual(count, self.manifest["chunks"])
            with self.assertRaises(sqlite3.OperationalError):
                db.execute("DELETE FROM docs")

    def test_unlisted_sources_skipped(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp)
            policy = load(ROOT / "rag/permissions.json")
            policy["ids"] = ["course:network:udp"]
            (path / "access.json").write_text(json.dumps(policy))
            report = build(path, path / "access.json")
            self.assertEqual(report["documents"], 1)
            self.assertIn("notice:pku-camp-2026", report["skipped"])
            with closing(connect(path)) as db:
                self.assertFalse(retrieve(db, "FIFO 和 LRU", {})["evidence"])
                self.assertEqual(db.execute("SELECT allow_external FROM docs").fetchone()[0], 0)

    def test_C01_C02_C03_quotes(self):
        for case in ("C01", "C02", "C03"):
            row = CASES[case]
            with self.subTest(case=case):
                result = self.run_query(row["input"])
                first = result["evidence"][0]
                self.assertEqual(first["doc_id"], row["evidence"])
                self.assertEqual(first["href"], "/#/course/network/udp?section=" + str(row["section"]))
                self.assertIn(row["expected"], first["quote"])
                self.assertNotIn(row["forbidden"], first["quote"])
                self.assertIn(first["quote"], (ROOT / "public/files/udp.md").read_text())

    def test_C04_duplicate_and_fence(self):
        script = (
            "import {renderMarkdown} from './src/markdown.js';import fs from 'node:fs';"
            "console.log(renderMarkdown(fs.readFileSync('eval/fixtures/duplicate.md','utf8')))"
        )
        html = subprocess.check_output(["node", "--input-type=module", "-e", script], text=True, cwd=ROOT)
        blocks = Sections(html).blocks
        self.assertEqual(len(blocks), 2)
        self.assertEqual(blocks[0][1]["heading_path"], blocks[1][1]["heading_path"])
        self.assertEqual(blocks[1][1]["section"], CASES["C04"]["section"])
        self.assertIn(CASES["C04"]["expected"], blocks[1][0])

    def test_T03_closed_missing_end(self):
        case = CASES["T03"]
        e = self.run_query(case["input"])["evidence"][0]
        self.assertEqual(e["doc_id"], case["evidence"])
        self.assertEqual(e["state"], case["expected"])
        self.assertEqual(e["precision"], "unknown")
        self.assertFalse(e["end"])
        self.assertNotIn(case["forbidden"], e["answer"])

    def test_U01_historical(self):
        case = CASES["U01"]
        result = self.run_query(case["input"])
        self.assertEqual(result["status"], "abstain")
        self.assertIn(case["expected"], result["missing"][0])
        self.assertNotIn(case["forbidden"], str(result))
        items = self.run_query("保研通知")["evidence"]
        self.assertEqual(len(items), 4)
        self.assertTrue(all(item["state"] == "已结束" for item in items))

    def test_scope_notice_year_and_date(self):
        self.assertFalse(self.run_query("北大 2027 年夏令营还在报名吗？")["evidence"])
        self.assertFalse(self.run_query("北大夏令营", domain="notice", notice_id="sdu-2027")["evidence"])
        item = self.run_query("北大今年夏令营何时截止？")["evidence"][0]
        self.assertEqual(item["end"], "2026-06-15T17:00")
        self.assertIn("2026-06-15 17:00", item["answer"])
        self.assertEqual(item["checked"], "2026-12-12")
        self.assertTrue(item["official_url"].startswith("https://cs.pku.edu.cn/"))
        self.assertEqual(item["source_last"], "2026-12-12T21:32+08:00")

    def test_unknown_fields_are_not_invented(self):
        n = load(PUBLIC / "notices.json")[0]
        sources = load(ROOT / "scripts/sources.json")
        for closed in (None, "false", 1):
            with self.assertRaises(ValueError):
                reviewed(dict(n, closed=closed), sources, {})
        for row in (n, dict(n, closed="")):
            meta, _ = reviewed(dict(row, start="", end=""), sources, {})
            self.assertFalse(meta["closed"])
            self.assertEqual(state(meta, "2026-12-28T10:00"), "待确认")

    def test_prompts_and_aliases(self):
        self.assertIn("UDP 首部固定 8 字节", self.run_query("UDP 首部占多少字节？")["evidence"][0]["quote"])
        self.assertEqual(self.run_query("北大")["evidence"][0]["school"], "北京大学")
        self.assertEqual(self.run_query("计网")["evidence"][0]["locator"]["course_id"], "network")
        self.assertIn("后序按", self.run_query("二叉树的后序遍历结果是什么？")["evidence"][0]["quote"])

    def test_scope_and_no_match(self):
        result = self.run_query("FIFO 和 LRU 各缺页几次？", domain="course", course_id="os")
        self.assertIn("共缺页 6 次", result["evidence"][0]["quote"])
        self.assertTrue(all(e["locator"]["course_id"] == "os" for e in result["evidence"]))
        for query in ("FIFO 和 LRU 各缺页几次？", "量子纠错", '"* OR --', "UDP 长度 98765 字节"):
            self.assertFalse(
                self.run_query(query, domain="course", course_id="network", file_id="udp")["evidence"]
            )


class API(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name)
        app = create_app(self.path)
        self.client = httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test" + PREFIX + "/"
        )
        self.addAsyncCleanup(self.client.aclose)

    async def test_api(self):
        build(self.path)
        self.assertTrue((await self.client.get("readyz")).json()["ready"])
        payload = {
            "question": CASES["C01"]["input"],
            "scope": {"domain": "course", "course_id": "network", "file_id": "udp"},
        }
        response = await self.client.post("ask", json=payload)
        self.assertEqual(response.headers["cache-control"], "no-store")
        answer = response.json()
        self.assertEqual(answer["claims"][0]["evidence_ids"], ["E1"])
        self.assertEqual(answer["claims"][0]["text"], answer["evidence"][0]["quote"])
        self.assertNotIn("score", response.text)
        result = (await self.client.post("search", json=dict(payload, limit=1))).json()
        self.assertNotIn("claims", result)
        self.assertEqual(result["evidence"], answer["evidence"][:1])

    async def test_api_validates_scope_and_time(self):
        build(self.path)
        for invalid in [
            {"question": " "},
            {"question": "a" * 501},
            {"as_of": "2026-05-30"},
            {"external_consent": True},
            {"scope": {"domain": "notice", "file_id": "udp"}},
            {"scope": {"domain": "course", "course_id": "network", "file_id": "tree"}},
        ]:
            response = await self.client.post("ask", json={"question": "测试", **invalid})
            self.assertEqual(response.status_code, 422)
            self.assertNotIn("测试", response.text)
        self.assertEqual((await self.client.post("ask", json={"question": "x" * 33000})).status_code, 413)

    async def test_no_index(self):
        self.assertEqual((await self.client.get("healthz")).json(), {"ok": True})
        self.assertEqual((await self.client.get("readyz")).status_code, 503)
        self.assertEqual((await self.client.post("ask", json={"question": "UDP"})).status_code, 503)
