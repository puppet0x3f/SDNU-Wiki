"""Collect public notices into a private inbox. Only publish explicitly reviewed fields."""
import argparse
import difflib
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
import re
from urllib.parse import urljoin, urlparse, urldefrag
import time
import requests
from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parents[1]
SOURCES = json.loads((ROOT / "scripts/sources.json").read_text(encoding="utf-8"))
CST = timezone(timedelta(hours=8))
KEYWORDS = re.compile("夏令营|冬令营|科学营|预推免|推免生|推荐免试")
SKIP = re.compile("名单|公示|成绩|复试安排|开营仪式|入营通知")
FIELDS = "id school college title type posted start end materials closed checked summary url apply change supplement".split()


def read(path, default):
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else default


def save(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    temp.replace(path)


def get(url):
    response = requests.get(url, timeout=(6, 18), headers={"User-Agent": "SDNUWiki/1.0 (+https://github.com/puppet0x3f/SDNU-Wiki)"})
    response.raise_for_status()
    return BeautifulSoup(response.content.decode("utf-8"), "html.parser")


def collect(source, inbox, snapshot, fetch=get):
    links = fetch(source["url"]).select(source["links"])
    if not links:
        raise ValueError("未找到栏目链接，请检查选择器")
    seen = set()
    for a in links:
        title = re.sub(r"^\d{4}\.\d\d\.\d\d", "", a.get_text(strip=True)).strip()
        if not KEYWORDS.search(title) or SKIP.search(title):
            continue
        url = urldefrag(urljoin(source["url"], a["href"])).url
        if url in seen or urlparse(url).netloc != urlparse(source["url"]).netloc:
            continue
        seen.add(url)
        if fetch is get:
            time.sleep(1)
        article = fetch(url).select_one(source["body"])
        if not article or not article.get_text(strip=True):
            raise ValueError("正文为空 " + url)
        text = title + "\n" + article.get_text("\n", strip=True)
        before = snapshot.get(url, "")
        if text != before:
            original = inbox.get(url, {}).get("before", before)
            inbox[url] = {"school": source["school"], "college":source["college"], "title":title,
                          "url":url, "before": original, "text":text,
                          "diff":list(difflib.unified_diff(original.splitlines(),text.splitlines(),lineterm=""))}
            snapshot[url] = text


def scan(work, public, fetch=get):
    inbox = read(work / "pending.json", {})
    snapshot = read(work / "snapshot.json", {})
    status = read(public / "sources.json", {})
    failed = False
    for source in SOURCES:
        key = source["url"]
        entry = status.setdefault(key, {"last":""})
        try:
            collect(source, inbox, snapshot, fetch)
            entry.update(last=datetime.now(CST).isoformat(timespec="minutes"), failed=False)
        except (requests.RequestException, ValueError) as exc:
            print(source["school"], exc)
            entry["failed"] = failed = True
    save(work / "pending.json", inbox)
    save(work / "snapshot.json", snapshot)
    save(public / "sources.json", status)
    print("待核对", len(inbox))
    return failed


def publish(work, public):
    reviewed = read(work / "reviewed.json", [])
    if not reviewed:
        raise ValueError("没有已核对的记录")
    path = public / "notices.json"
    previous = read(path, [])
    records = {r["url"]: r for r in previous}
    inbox = read(work / "pending.json", {})
    for item in reviewed:
        row = {key: item.get(key, "") for key in FIELDS}
        for key in "id school college title type posted checked summary url".split():
            if not row[key]:
                raise ValueError(f"缺少 {key}")
        for key in ("posted", "checked", "start", "end", "materials"):
            if row[key]:
                datetime.strptime(row[key], "%Y-%m-%dT%H:%M" if "T" in row[key] else "%Y-%m-%d")
        for key in ("url","apply","supplement"):
            if row[key] and urlparse(row[key]).scheme not in ("https","http"):
                raise ValueError("网址必须使用 http 或 https")
        url = row["url"]
        if url in records:
            row["id"] = records[url]["id"]
        records[url] = row
        inbox.pop(url, None)
    if len({r["id"] for r in records.values()}) != len(records):
        raise ValueError("重复的通知 ID")
    save(work / "previous.json", previous)
    save(path, list(records.values()))
    save(work / "pending.json", inbox)
    save(work / "reviewed.json", [])


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=["scan", "publish"])
    parser.add_argument("--work", type=Path, default=ROOT / "work")
    parser.add_argument("--public", type=Path, default=ROOT / "public/data")
    args = parser.parse_args()
    if args.command == "scan":
        raise SystemExit(int(scan(args.work, args.public)))
    publish(args.work, args.public)
