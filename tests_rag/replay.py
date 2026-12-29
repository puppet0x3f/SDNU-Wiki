"""Deterministic, offline P2 workflows. All writes go to a fresh temporary site."""

from contextlib import closing, redirect_stdout
from datetime import timedelta
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from bs4 import BeautifulSoup

from rag.index import activate, build, connect, load, POLICY
from rag.live import atomic, records_at, sync_live, withdraw, Updating
from rag.notice_clock import moment
from rag.retrieval import retrieve
from scripts.feed import scan, publish, SOURCES

START = moment("2026-06-09T08:00")
MARKER = "PRIVATE_BODY_7364"
KEY = "sdu-camp-2026"
SOURCE = SOURCES[0]
URL = "https://www.cs.sdu.edu.cn/info/1068/1.htm"
ROW = dict(
    id=KEY,
    school=SOURCE["school"],
    college=SOURCE["college"],
    title="2026 年暑期夏令营（模拟）",
    type="夏令营",
    checked="2026-06-09",
    checked_at="2026-06-09T08:00",
    posted="2026-06-01",
    start="2026-06-02",
    end="2026-06-10T17:00",
    materials="2026-06-08",
    summary="用于核对报名时间的合成样例。",
    url=URL,
    event_id="demo-camp",
    cohort_year=2027,
    event_year=2026,
)


class Sandbox:
    def __init__(self, base, *, initialize=True):
        self.work = base / "private"
        self.root = base / "runtime"
        self.data = base / "data"
        self.policy = base / "permissions.json"
        self.now = START
        if not initialize:
            return
        atomic(
            self.policy, {**load(POLICY), "ids": ["notice:" + KEY, "notice:alternate", "course:network:udp"]}
        )
        atomic(self.data / "notices.json", [ROW])
        atomic(self.data / "opportunities.json", [])
        atomic(self.data / "sources.json", {SOURCE["url"]: {"last": START.isoformat(), "failed": False}})
        build(self.root, self.policy, self.data, now=START)
        self.base_package = (self.root / "current").resolve()
        self.base_index = (self.root / "catalog.sqlite").read_bytes()

    def query(self, text="山大夏令营还可以报名吗？", **scope):
        with closing(connect(self.root)) as db:
            return retrieve(db, text, scope, now=self.now, data=self.data, permissions=self.policy)

    def stage(self):
        self.now = START + timedelta(hours=1)

        def fetch(url):
            if url == SOURCE["url"]:
                html = '<a href="info/1068/1.htm">夏令营</a><a href="info/1068/2.htm">夏令营</a>'
            elif url.endswith(".htm") and "/1068/" in url:
                html = f'<div class="v_news_content">{MARKER} 延期 6 月 15 日</div>'
            else:
                html = "<html></html>"
            return BeautifulSoup(html, "html.parser")

        with redirect_stdout(StringIO()) as scan_log:
            scan(self.work, self.data, fetch, root=self.root, now=self.now)
        assert MARKER not in scan_log.getvalue()
        assert MARKER in (self.work / "pending.json").read_text()

    def approve(self, *rows):
        self.now += timedelta(hours=1)
        atomic(self.work / "reviewed.json", list(rows))
        publish(self.work, self.data, root=self.root, now=self.now)

    def extend(self):
        self.approve(
            dict(
                ROW,
                id="ignore-new-id",
                end="2026-06-15T17:00",
                checked_at="2026-06-09T10:00",
                change="报名延长至 6 月 15 日 17:00。",
                supplement=URL.replace("1.htm", "3.htm"),
                text=MARKER,
                diff=MARKER,
            )
        )

    def remove(self):
        self.now += timedelta(hours=1)
        withdraw(self.root, self.data, KEY, now=self.now)

    def check_privacy(self, output):
        assert MARKER not in output
        for folder in (self.data, self.root):
            for f in folder.rglob("*"):
                if f.is_file():
                    assert MARKER.encode() not in f.read_bytes(), f.name


def replay(case):
    with TemporaryDirectory() as temp:
        s = Sandbox(Path(temp))
        reports = []
        logs = StringIO()

        def record(step):
            result = s.query()
            s.check_privacy(str(result))
            item = next(iter(result["evidence"]), None)
            reports.append((step, item["state"] if item else "无结果", item["end"] if item else "—"))
            return item

        with redirect_stdout(logs):
            assert record("原记录")["end"] == ROW["end"]
            if case == "extension":
                s.stage()
                before = record("发现变化，等待人工核对")
                assert before["warning"] == "pending_update" and before["end"] == ROW["end"]
                assert "06-15" not in str(before)
                s.extend()
                after = record("发布已核对延期")
                assert after["end"] == "2026-06-15T17:00" and after["version"] == 2
                assert after["state"] == "报名中" and after["locator"]["notice_id"] == KEY
                assert (s.root / "catalog.sqlite").read_bytes() == s.base_index
            elif case == "withdraw":
                s.remove()
                assert not record("撤稿")
                build(s.root, s.policy, s.data, now=s.now)
                activate(s.root, s.base_package)
                assert not record("切回撤稿前的索引")
                assert load(s.data / "notices.json") == []
                assert not s.query("保研通知", notice_id=KEY)["evidence"]
            elif case == "publish-interrupted":
                s.stage()
                with patch("rag.live.revisions", side_effect=OSError("模拟发布中断")):
                    try:
                        s.extend()
                    except OSError:
                        pass
                assert (s.root / "live/updating.json").exists()
                try:
                    s.query()
                except Updating:
                    reports.append(("中断后查询", "暂停返回，等待同步", "—"))
                else:
                    raise AssertionError("不应返回半更新结果")
                generation = sync_live(s.root, s.data, s.now)
                assert generation == sync_live(s.root, s.data, s.now)
                assert records_at(s.root)[KEY][0] == 2
                assert record("两次恢复后")["end"] == "2026-06-15T17:00"
            else:
                raise ValueError("可选 extension、withdraw 或 publish-interrupted")
        s.check_privacy(logs.getvalue() + str(reports))
        print("合成回放 ·", case)
        for step, status, end in reports:
            print(f"{step}  {status}  {end}")
        print("PASS  未审数据未进入输出、公开文件、检索库或日志")
