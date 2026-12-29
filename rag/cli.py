import argparse
from contextlib import closing
from datetime import datetime
import json
import os
import sqlite3
import subprocess
import sys

from .index import ROOT, WORK, PUBLIC, build, connect, load
from .live import sync_live, read_current
from pathlib import Path
from .retrieval import BEIJING, retrieve


def doctor():
    if (
        os.getenv("RAG_MODE", "local") != "local"
        or os.getenv("RAG_ALLOW_EXTERNAL", "false").lower() != "false"
    ):
        raise SystemExit("请使用 RAG_MODE=local 并关闭外发。")
    if any(os.getenv(var, "0") not in ("", "0", "0.0") for var in ("RAG_DAILY_CNY", "RAG_MONTHLY_CNY")):
        raise SystemExit("本地开发请将外部模型额度设为 0。")
    with closing(sqlite3.connect(":memory:")) as db:
        db.execute("CREATE VIRTUAL TABLE t USING fts5(body)")
    node = subprocess.check_output(["node", "--version"], text=True).strip()
    catalog = json.loads(subprocess.check_output(["node", "scripts/catalog.mjs"], cwd=ROOT))
    notices = load(ROOT / "public/data/notices.json")
    if not catalog or not (ROOT / "public/files").is_dir() or not isinstance(notices, list):
        raise SystemExit("缺少课程或公开通知目录")
    subprocess.run(["node", "--input-type=module", "-e", "import 'playwright'; import 'vite'"], check=True)
    import fastapi, uvicorn

    print(f"Node {node}, Python {sys.version.split()[0]}, SQLite {sqlite3.sqlite_version} + FTS5")
    print(
        f"FastAPI {fastapi.__version__}, Uvicorn {uvicorn.__version__}, {len(catalog)} 门课，"
        f"{sum(len(c['files']) for c in catalog)} 份资料，{len(notices)} 条通知。仅本地，无外发或计费。"
    )


def smoke(case):
    with closing(connect(WORK)) as db:
        now = datetime(2026, 12, 28, 10, tzinfo=BEIJING)
        if case == "udp":
            item = retrieve(db, "UDP 长度为 36 字节时，应用数据有多长？", {}, now=now)["evidence"][0]
            if "28 字节" not in item["quote"] or item["href"] != "/#/course/network/udp?section=1":
                raise SystemExit("UDP 引用校验失败")
            print(item["quote"], item["href"])
        else:
            items = retrieve(db, "保研通知", {}, now=now)["evidence"]
            if len(items) != 4 or any(e["state"] != "已结束" for e in items):
                raise SystemExit("历史通知状态不正确")
            print(now.isoformat(), {e["doc_id"]: e["state"] for e in items})


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "command", choices=("doctor", "build-local", "smoke", "sync-live", "replay", "history")
    )
    parser.add_argument("--case", default="udp")
    parser.add_argument("--public", type=Path, default=PUBLIC)
    parser.add_argument("--root", type=Path, default=WORK)
    parser.add_argument("--as-of", type=datetime.fromisoformat)
    args = parser.parse_args()
    if args.command == "doctor":
        doctor()
    elif args.command == "build-local":
        print(json.dumps(build(), ensure_ascii=False, indent=2))
    elif args.command == "sync-live":
        print("已同步，通知代次", sync_live(args.root, args.public))
    elif args.command == "history":
        if not args.as_of or not args.as_of.tzinfo:
            parser.error("请提供带时区的 --as-of")
        view = read_current(args.root, args.public, when=args.as_of)
        if not view["rows"]:
            print("该时点没有可还原的已审记录。")
        for record, meta in view["rows"]:
            print(record["doc_id"], "v" + str(meta["version"]), record["title"], meta["end"] or "未收录")
    elif args.command == "replay":
        from tests_rag.replay import replay

        replay(args.case)
    elif args.case in ("udp", "historic-notice"):
        smoke(args.case)
    else:
        parser.error("请选择 udp 或 historic-notice")
