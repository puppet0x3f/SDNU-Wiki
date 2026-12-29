"""Approved competition, lab and conference fields that may reach the static site."""

from datetime import datetime
import re
from urllib.parse import urlsplit

from rag.index import ROOT, load

CHANNELS = load(ROOT / "scripts/channels.json")
SECTIONS = ("competitions", "labs", "conferences")


def checked_date(value, *, minute=False):
    fmt = "%Y-%m-%dT%H:%M" if minute else "%Y-%m-%d"
    if not isinstance(value, str) or datetime.strptime(value, fmt).strftime(fmt) != value:
        raise ValueError("请填写有效的日期或时刻")
    return value


def reviewed_item(item):
    # Build a new object, including inside milestones. Crawler text and diffs stay private.
    out = {}
    for field in ("id", "section", "source_key", "title", "org", "type", "summary", "checked", "url"):
        value = item.get(field)
        if not isinstance(value, str) or not value.strip():
            raise ValueError("缺少 " + field)
        out[field] = value.strip()
    if not re.fullmatch(r"[a-zA-Z0-9_-]+", out["id"]):
        raise ValueError("无效的记录 ID")
    source = next(
        (s for s in CHANNELS if s["url"] == out["source_key"] and s["section"] == out["section"]), None
    )
    url = urlsplit(out["url"])
    if (
        not source
        or url.scheme not in ("https", "http")
        or url.netloc != urlsplit(source["url"]).netloc
        or (not source.get("links") and out["url"] != source["url"])
    ):
        raise ValueError("记录与配置的来源不匹配")
    checked_date(out["checked"])
    if item.get("posted"):
        out["posted"] = checked_date(item["posted"])
    for field in ("audience", "format", "location"):
        if item.get(field):
            if not isinstance(item[field], str):
                raise ValueError("无效的 " + field)
            out[field] = item[field].strip()
    tags = item.get("tags", [])
    if not isinstance(tags, list) or not all(isinstance(s, str) and s.strip() for s in tags):
        raise ValueError("标签应为文本列表")
    out["tags"] = list(dict.fromkeys(tags))
    if item.get("ongoing") is True and out["section"] == "labs":
        out["ongoing"] = True
    out["dates"] = []
    for entry in item.get("dates", []):
        label, at, zone = entry.get("label"), entry.get("at"), entry.get("zone", "Asia/Shanghai")
        if not isinstance(label, str) or not label.strip() or not isinstance(at, str):
            raise ValueError("时间节点需要名称和时间")
        if zone not in ("Asia/Shanghai", "AoE", "UTC") or (zone != "Asia/Shanghai" and "T" not in at):
            raise ValueError("海外截止时间须核实原始时分和时区")
        out["dates"].append({"label": label.strip(), "at": checked_date(at, minute="T" in at), "zone": zone})
    return out
