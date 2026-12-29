"""Local publishing. The replaceable search database never owns reviewed history or withdrawals."""

from contextlib import closing, contextmanager
from datetime import datetime
import fcntl
import json
import os
import sqlite3
from tempfile import NamedTemporaryFile

from .index import ROOT, PUBLIC, WORK, POLICY, digest, encode, load, permitted, public_row, reviewed
from .notice_clock import BEIJING

SCHEMA = """
CREATE TABLE IF NOT EXISTS notice_revisions(
  notice_id TEXT NOT NULL, seq INTEGER NOT NULL, doc_rev TEXT NOT NULL,
  approved_at TEXT NOT NULL, replaced_at TEXT, reviewed_json TEXT, tombstone INTEGER NOT NULL,
  PRIMARY KEY(notice_id, seq)
);
CREATE UNIQUE INDEX IF NOT EXISTS one_current ON notice_revisions(notice_id) WHERE replaced_at IS NULL;
"""


class Updating(Exception):
    """The source set cannot currently be read consistently."""


def stamp(now=None):
    t = now or datetime.now(BEIJING)
    if not t.tzinfo:
        raise ValueError("回放时间需要带时区")
    return t.astimezone(BEIJING).isoformat(timespec="microseconds")


def atomic(path, value, *, public=False):
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=path.parent, delete=False, mode="w", encoding="utf-8") as f:
        if public:
            os.fchmod(f.fileno(), (path.stat().st_mode & 0o777) if path.exists() else 0o644)
        json.dump(value, f, ensure_ascii=False, indent=2)
        f.write("\n")
        f.flush()
        os.fsync(f.fileno())
    os.replace(f.name, path)


def read_or(path, default):
    return load(path) if path.exists() else default


def revisions(root, rows, observed):
    # The first imported date is the observation time, never the notice's posting date.
    current = {row["id"]: row for row in rows}
    if len(current) != len(rows):
        raise ValueError("公告 ID 重复")
    with closing(sqlite3.connect(root / "state.sqlite")) as db, db:
        db.executescript(SCHEMA)
        old = {
            r[0]: r
            for r in db.execute(
                "SELECT notice_id, seq, doc_rev, approved_at FROM notice_revisions WHERE replaced_at IS NULL"
            )
        }
        for key in sorted(old.keys() | current.keys()):
            row = current.get(key)
            rev = digest(row)
            seq = 1
            if key in old:
                _, seq, prev, first = old[key]
                if prev == rev:
                    continue
                if first > observed:
                    raise ValueError("不能在已记录的修订之前写入")
                db.execute(
                    "UPDATE notice_revisions SET replaced_at=? WHERE notice_id=? AND seq=?",
                    (observed, key, seq),
                )
                seq += 1
            db.execute(
                "INSERT INTO notice_revisions VALUES(?,?,?,?,NULL,?,?)",
                (key, seq, rev, observed, encode(row) if row else None, int(row is None)),
            )


def records_at(root, when=None):
    where, args = "replaced_at IS NULL", ()
    if when is not None:
        where = "approved_at <= ? AND (replaced_at IS NULL OR ? < replaced_at)"
        args = (stamp(when), stamp(when))
    with closing(sqlite3.connect((root / "state.sqlite").resolve().as_uri() + "?mode=ro", uri=True)) as db:
        return {
            key: (seq, rev, json.loads(body))
            for key, seq, rev, body in db.execute(
                "SELECT notice_id,seq,doc_rev,reviewed_json FROM notice_revisions WHERE tombstone=0 AND "
                + where,
                args,
            )
        }


def _commit(root, data, plan):
    live = root / "live"
    # Recovery can repeat each operation, including after a committed SQLite transaction.
    if "withdrawn" in plan:
        atomic(live / "withdrawn.json", plan["withdrawn"])
    for name in ("notices", "opportunities", "sources"):
        if name in plan:
            atomic(data / (name + ".json"), plan[name], public=True)
    if "pending" in plan:
        atomic(live / "risks.json", {"pending_update": plan["pending"]})
    denied = load(live / "withdrawn.json")
    rows = [public_row(r) for r in read_or(data / "notices.json", []) if "notice:" + r["id"] not in denied]
    revisions(root, rows, plan["observed"])
    hashes = file_hashes(root, data)
    previous = read_or(live / "live.json", {})
    generation = previous.get("generation", 0) + int(previous.get("hashes") != hashes)
    if previous.get("hashes") != hashes:
        atomic(live / "live.json", {"generation": generation, "hashes": hashes})
    (live / "updating.json").unlink(missing_ok=True)
    return generation


def file_hashes(root, data):
    return {
        "notices": digest(read_or(data / "notices.json", [])),
        "sources": digest(read_or(data / "sources.json", {})),
        "risks": digest(load(root / "live/risks.json")),
        "withdrawn": digest(load(root / "live/withdrawn.json")),
    }


@contextmanager
def writer(root, data, now=None):
    live = root / "live"
    live.mkdir(parents=True, exist_ok=True)
    with (live / "publish.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if (live / "updating.json").exists():
            _commit(root, data, load(live / "updating.json"))
        if not (live / "live.json").exists() and not (root / "state.sqlite").exists():
            atomic(live / "withdrawn.json", {})
            atomic(live / "risks.json", {"pending_update": []})
        if (live / "live.json").exists():
            hashes = load(live / "live.json")["hashes"]
            for key in ("withdrawn", "risks"):
                if digest(load(live / (key + ".json"))) != hashes[key]:
                    raise Updating("撤稿或风险记录损坏，请从备份恢复")
        yield stamp(now)


def publish_plan(root, data, observed, *, save_private=None, **plan):
    # Only already approved fields, public IDs and source health enter the journal.
    plan["observed"] = observed
    atomic(root / "live/updating.json", plan)
    if save_private:
        save_private()
    return _commit(root, data, plan)


def sync_live(root=WORK, data=PUBLIC, now=None):
    with writer(root, data, now) as observed:
        return publish_plan(root, data, observed)


def withdraw(root, data, notice_id, now=None):
    with writer(root, data, now) as observed:
        denied = load(root / "live/withdrawn.json")
        for name, prefix in (("notices", "notice:"), ("opportunities", "opportunity:")):
            rows = read_or(data / (name + ".json"), [])
            key = prefix + notice_id
            if key in denied:
                return
            target = next((r for r in rows if r["id"] == notice_id), None)
            if target:
                break
        else:
            raise ValueError("未找到待撤回的公开记录")
        denied[key] = digest(target["url"])
        pending = load(root / "live/risks.json")["pending_update"]
        publish_plan(
            root,
            data,
            observed,
            withdrawn=denied,
            pending=[i for i in pending if i != notice_id],
            **{name: [r for r in rows if r["id"] != notice_id]},
        )


def read_current(root=WORK, data=PUBLIC, permissions=POLICY, *, when=None):
    """Check both sides of a read. A torn update never falls back to an old notice."""
    live = root / "live"
    try:
        manifest = load(live / "live.json")
        if (live / "updating.json").exists() or manifest["hashes"] != file_hashes(root, data):
            raise Updating("发布中或内容摘要不一致")
        denied = load(live / "withdrawn.json")
        allowed = permitted(permissions) - set(denied)
        risks = set(load(live / "risks.json")["pending_update"])
        sources = load(ROOT / "scripts/sources.json")
        checks = load(data / "sources.json")
        versions = records_at(root, when)
        if when is None:
            public = {
                r["id"]: digest(public_row(r))
                for r in load(data / "notices.json")
                if "notice:" + r["id"] not in denied
            }
            if {k: v[1] for k, v in versions.items()} != public:
                raise Updating("公开字段版本未同步")
        rows = []
        for key, (seq, rev, row) in versions.items():
            doc = "notice:" + key
            if doc not in allowed or digest(row["url"]) in denied.values():
                continue
            if digest(row) != rev:
                raise Updating("修订摘要不一致")
            try:
                meta, _ = reviewed(row, sources, checks)
            except ValueError:
                continue
            meta.update(pending_update=key in risks, version=seq)
            rows.append(
                ({"doc_id": doc, "doc_rev": rev, "title": row["school"] + " · " + row["title"]}, meta)
            )
        if (live / "updating.json").exists() or manifest != load(live / "live.json"):
            raise Updating("发布期间记录变化")
        return {"generation": manifest["generation"], "allowed": allowed, "rows": rows}
    except (OSError, KeyError, ValueError, TypeError, sqlite3.Error) as exc:
        raise Updating("通知状态暂不可验证") from exc
