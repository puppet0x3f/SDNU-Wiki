"""Collect official announcements into a private inbox. Only publish explicitly reviewed fields."""

import argparse
import difflib
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
import re
from urllib.parse import urljoin, urlparse, urldefrag
import time
import sys
import subprocess
import requests
from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parents[1]
if __name__ == "__main__" and not __package__:
    sys.path.insert(0, str(ROOT))
from rag.index import FIELDS as BASE_FIELDS, OPTIONAL, digest, public_row
from rag.live import atomic as save, load, publish_plan, withdraw, writer
from scripts.opportunities import CHANNELS, SECTIONS, reviewed_item

SOURCES = json.loads((ROOT / "scripts/sources.json").read_text(encoding="utf-8"))
CST = timezone(timedelta(hours=8))
KEYWORDS = re.compile("夏令营|冬令营|科学营|预推免|推免生|推荐免试")
SKIP = re.compile("名单|公示|成绩|复试安排|开营仪式|入营通知")
FIELDS = BASE_FIELDS + OPTIONAL


def read(path, default):
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else default


def get(url):
    response = requests.get(
        url,
        timeout=(6, 18),
        headers={"User-Agent": "SDNUWiki/1.0 (+https://github.com/puppet0x3f/SDNU-Wiki)"},
    )
    response.raise_for_status()
    if urlparse(response.url).hostname != urlparse(url).hostname:
        raise ValueError("来源跳转到了其他站点")
    return BeautifulSoup(response.content.decode("utf-8"), "html.parser")


def collect(source, inbox, snapshot, fetch=get, *, tracked=()):
    """Follow a configured list or watch one page. Recheck published URLs even after pagination."""
    base = source["url"]
    section = source.get("section", "notices")
    page = fetch(base)
    targets = {}
    if source.get("links"):
        links = page.select(source["links"])
        if not links:
            raise ValueError("未找到栏目链接，请检查选择器")
        include = re.compile(source["include"], re.I) if "include" in source else KEYWORDS
        exclude = re.compile(source.get("exclude", r"(?!)")) if section != "notices" else SKIP
        for a in links:
            heading = a.select_one(source["heading"]) if source.get("heading") else a
            title = re.sub(r"^\d{4}\.\d\d\.\d\d", "", (heading or a).get_text(strip=True)).strip()
            if not include.search(title) or exclude.search(title):
                continue
            url = urldefrag(urljoin(base, a["href"])).url
            if urlparse(url).netloc == urlparse(base).netloc and urlparse(url).scheme in ("http", "https"):
                targets[url] = title
        for row in tracked:
            url = row["url"]
            if urlparse(url).netloc == urlparse(base).netloc:
                # Keep the last observed headline when a story leaves the front page.
                targets.setdefault(url, snapshot.get(url, row["title"]).split("\n", 1)[0])
    else:
        targets[base] = source["name"]
    failed = 0
    for url, title in targets.items():
        try:
            if url != base and fetch is get:
                time.sleep(1)
            doc = page if url == base else fetch(url)
            article = doc.select_one(source["body"])
            if not article or not article.get_text(strip=True):
                raise ValueError("正文为空")
            text = title + "\n" + article.get_text("\n", strip=True)
        except (requests.RequestException, ValueError):
            failed += 1
            continue
        before = snapshot.get(url, "")
        if text == before:
            continue
        original = inbox.get(url, {}).get("before", before)
        if text == original:
            inbox.pop(url, None)
        else:
            inbox[url] = {
                "section": section,
                "source_key": base,
                "school": source.get("school", ""),
                "college": source.get("college", ""),
                "title": title,
                "url": url,
                "before": original,
                "text": text,
                "diff": list(difflib.unified_diff(original.splitlines(), text.splitlines(), lineterm="")),
            }
        snapshot[url] = text
    if failed:
        raise ValueError(f"{failed} 篇原文获取失败")
    return len(targets)


def risk_ids(rows, inbox):
    return sorted(r["id"] for r in rows if r["url"] in inbox or r.get("supplement") in inbox)


def scan(work, public, fetch=get, *, root=None, now=None, section="all"):
    root = root or work / "rag-dev"
    with writer(root, public, now) as observed:
        inbox = read(work / "pending.json", {})
        snapshot = read(work / "snapshot.json", {})
        status = read(public / "sources.json", {})
        failed = False
        reviewed = read(public / "opportunities.json", [])
        rows = read(public / "notices.json", [])
        for source in SOURCES + CHANNELS:
            kind = source.get("section", "notices")
            if section not in ("all", kind):
                continue
            key = source["url"]
            entry = status.setdefault(key, {"last": ""})
            try:
                tracked = [
                    r
                    for r in reviewed + rows
                    if r.get("source_key") == key
                    or (
                        kind == "notices"
                        and not r.get("source_key")
                        and r.get("school") == source["school"]
                        and r.get("college") == source["college"]
                    )
                ]
                n = collect(source, inbox, snapshot, fetch, tracked=tracked)
                print(kind, source.get("school") or source["name"], "检查", n, "条")
                entry.update(
                    last=(now or datetime.now(CST)).astimezone(CST).isoformat(timespec="minutes"),
                    failed=False,
                )
            except (requests.RequestException, ValueError):
                print(kind, source.get("school") or source["name"], "栏目检查失败")
                entry["failed"] = failed = True

        def save_private():
            save(work / "pending.json", inbox)
            save(work / "snapshot.json", snapshot)

        publish_plan(
            root,
            public,
            observed,
            pending=risk_ids(rows + reviewed, inbox),
            sources=status,
            save_private=save_private,
        )
        print("待核对", len(inbox))
        return failed


def publish(work, public, *, root=None, now=None):
    root = root or work / "rag-dev"
    with writer(root, public, now) as observed:
        approved = read(work / "reviewed.json", [])
        if not approved:
            raise ValueError("没有已核对的记录")
        previous = read(public / "notices.json", [])
        records = {r["url"]: r for r in previous}
        previous_other = read(public / "opportunities.json", [])
        other = {r["url"]: r for r in previous_other}
        changed = set()
        inbox = read(work / "pending.json", {})
        denied = load(root / "live/withdrawn.json")
        for item in approved:
            section = item.get("section", "notices")
            changed.add(section)
            if section != "notices":
                row = reviewed_item(item)
                url = row["url"]
                if url in other:
                    row["id"] = other[url]["id"]
                if url in records or "opportunity:" + row["id"] in denied or digest(url) in denied.values():
                    raise ValueError("重复或已撤回的记录")
                other[url] = row
                inbox.pop(url, None)
                continue
            row = public_row(item)
            for key in "id school college title type posted checked summary url".split():
                if not row[key]:
                    raise ValueError(f"缺少 {key}")
            for key in ("posted", "checked", "start", "end", "materials", "checked_at"):
                if row.get(key):
                    datetime.strptime(row[key], "%Y-%m-%dT%H:%M" if "T" in row[key] else "%Y-%m-%d")
            for key in ("url", "apply", "supplement"):
                if row[key] and urlparse(row[key]).scheme not in ("https", "http"):
                    raise ValueError("网址必须使用 http 或 https")
            url = row["url"]
            if url in records:
                row["id"] = records[url]["id"]
            if url in other or "notice:" + row["id"] in denied or digest(url) in denied.values():
                raise ValueError("不可重新发布已撤回通知")
            records[url] = row
            inbox.pop(url, None)
            if row["supplement"]:
                inbox.pop(row["supplement"], None)
        rows = list(records.values())
        by_id = {r["id"]: r for r in rows}
        if len({r["id"] for r in rows + list(other.values())}) != len(rows) + len(other):
            raise ValueError("重复的通知 ID")
        for row in rows:
            seen = {row["id"]}
            while row.get("supersedes"):
                predecessor = by_id.get(row["supersedes"])
                if predecessor is None and "notice:" + row["supersedes"] in denied:
                    break
                if (
                    not predecessor
                    or predecessor["id"] in seen
                    or not row.get("event_id")
                    or row["event_id"] != predecessor.get("event_id")
                    or row["school"] != predecessor["school"]
                ):
                    raise ValueError("替代关系须在同一院校、同一已核实活动内，且不能循环")
                seen.add(predecessor["id"])
                row = predecessor
        plan = {}
        if "notices" in changed:
            save(work / "previous.json", previous)
            plan["notices"] = rows
        if changed.intersection(SECTIONS):
            save(work / "previous-opportunities.json", previous_other)
            plan["opportunities"] = list(other.values())

        def save_private():
            save(work / "pending.json", inbox)
            save(work / "reviewed.json", [])

        publish_plan(
            root,
            public,
            observed,
            pending=risk_ids(rows + list(other.values()), inbox),
            save_private=save_private,
            **plan,
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=["scan", "pending", "publish", "withdraw"])
    parser.add_argument("--work", type=Path, default=ROOT / "work")
    parser.add_argument("--public", type=Path, default=ROOT / "public/data")
    parser.add_argument("--rag-root", type=Path)
    parser.add_argument("--id")
    parser.add_argument("--section", choices=("all", "notices", *SECTIONS, "courses"), default="all")
    args = parser.parse_args()
    if args.command == "pending":
        for url, row in read(args.work / "pending.json", {}).items():
            kind = row.get("section", "notices")
            if args.section in ("all", kind):
                print(kind, "更新" if row.get("before") else "新增", url)
        raise SystemExit(0)
    if args.command == "scan":
        if args.section == "courses":
            catalog = json.loads(subprocess.check_output(["node", "scripts/catalog.mjs"], cwd=ROOT))
            print("courses", len(catalog), "门课程，", sum(len(c["files"]) for c in catalog), "份本地资料")
            raise SystemExit(0)
        raise SystemExit(int(scan(args.work, args.public, root=args.rag_root, section=args.section)))
    if args.command == "withdraw":
        if not args.id:
            parser.error("withdraw 需要 --id")
        withdraw(args.rag_root or args.work / "rag-dev", args.public, args.id)
    else:
        publish(args.work, args.public, root=args.rag_root)
