"""Build a local FTS5 snapshot exclusively from the public site catalog."""

from contextlib import closing
from hashlib import sha256
from html.parser import HTMLParser
import json
import os
import shutil
from pathlib import Path
import re
import sqlite3
import subprocess
from tempfile import TemporaryDirectory
import unicodedata
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / "work/rag-dev"
PUBLIC = ROOT / "public/data"


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def encode(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def digest(value):
    return sha256(encode(value).encode()).hexdigest()


def terms(text):
    """Keep English identifiers and digits intact. Chinese words use overlapping bigrams."""
    for token in re.findall(r"[a-z0-9]+|[\u3400-\u9fff]+", unicodedata.normalize("NFKC", text).lower()):
        if token.isascii() or len(token) == 1:
            yield token
        else:
            for i in range(len(token) - 1):
                yield token[i : i + 2]


class Sections(HTMLParser):
    """Use the same heading order as the reader, including duplicate headings."""

    def __init__(self, html):
        super().__init__()
        self.blocks = []
        self.heading = []
        self.section = -1
        self.parts = []
        self.feed(html)
        self.close()
        self.flush()

    def handle_starttag(self, tag, attrs):
        if tag in ("h2", "h3"):
            self.flush()
            self.section += 1
        if tag == "br":
            self.parts.append("\n")

    def handle_data(self, data):
        self.parts.append(data)

    def handle_endtag(self, tag):
        if tag in ("h2", "h3"):
            label = "".join(self.parts).strip()
            self.heading = ([] if tag == "h2" else self.heading[:1]) + [label]
            self.parts = []
        elif tag in ("p", "li", "tr", "pre", "h4"):
            self.parts.append("\n")
        elif tag in ("th", "td"):
            self.parts.append("  ")

    def flush(self):
        body = re.sub(r"\n{2,}", "\n", "".join(self.parts)).strip()
        self.parts = []
        locator = {"heading_path": self.heading}
        if self.section >= 0:
            locator["section"] = self.section
        # Keep ordinary examples together. Split long text at a paragraph or sentence.
        while body:
            end = len(body)
            if end > 800:
                boundary = max(body.rfind(mark, 350, 600) for mark in ("\n", "。", "！", "？"))
                end = boundary + 1 if boundary >= 0 else 600
            self.blocks.append((body[:end].strip(), dict(locator)))
            body = body[end - 60 :].strip() if end < len(body) else ""


POLICY = ROOT / "rag/permissions.json"
FIELDS = "id school college title type posted start end materials closed checked summary url apply change supplement".split()
OPTIONAL = "event_id event_year cohort_year source_key checked_at evidence_excerpt supersedes attachment_pending".split()


def public_row(row):
    """Allow only reviewed fields. In particular never copy crawler text, diffs or arbitrary objects."""
    meta = {k: row.get(k, "") for k in FIELDS}
    meta.update({k: row[k] for k in OPTIONAL if row.get(k) not in ("", None)})
    if meta["closed"] == "":
        meta["closed"] = False
    for key, value in meta.items():
        if key in ("closed", "attachment_pending"):
            if type(value) is not bool:
                raise ValueError(f"{key} 必须为空或布尔值")
        elif key in ("event_year", "cohort_year"):
            if type(value) is not int or not 1900 <= value <= 2100:
                raise ValueError(f"{key} 需要四位年份")
        elif not isinstance(value, str):
            raise ValueError(f"{key} 字段无效")
    return meta


def reviewed(row, sources, checks):
    meta = public_row(row)
    source = next(
        (s["url"] for s in sources if s["school"] == meta["school"] and s["college"] == meta["college"]), None
    )
    if not source:
        raise ValueError("缺少匹配的公开栏目")
    for url in (meta["url"], meta["supplement"]):
        if url and (
            urlsplit(url).scheme not in ("https", "http")
            or urlsplit(url).hostname != urlsplit(source).hostname
        ):
            raise ValueError("链接不属于已核对的学院官网")
    revision = digest(meta)
    # Legacy rows map by school and college. An explicit key must match the configured column.
    check = checks.get(source, {}) if meta.get("source_key", source) == source else {}
    meta["source_last"] = check.get("last", "")
    meta["source_failed"] = check.get("failed") is not False
    return meta, revision


def permitted(permissions):
    policy = load(permissions)
    if (
        policy["visibility"] != "public"
        or policy["allow_index"] is not True
        or policy["allow_preview"] is not True
        or policy["allow_external"] is not False
    ):
        raise ValueError("本地索引只接受已许可的公开资料，禁止外发")
    return set(policy["ids"])


def documents(permissions, data, skipped, denied):
    allowed = permitted(permissions) - denied
    export = subprocess.run(
        ["node", "scripts/catalog.mjs", "--pages"],
        cwd=ROOT,
        input=encode(sorted(allowed)),
        capture_output=True,
        text=True,
        check=True,
    )
    catalog = json.loads(export.stdout)
    for course in catalog["courses"]:
        base = "course:" + course["id"]
        info = {"course_id": course["id"], "course": course["name"], "aliases": course["aliases"]}
        if base in allowed:
            yield (
                base,
                digest(course["description"]),
                course["name"],
                info,
                "intro",
                [(course["description"], {})],
            )
        else:
            skipped.append(base)
        for file in course["files"]:
            key = base + ":" + file["id"]
            page = catalog["pages"].get(key)
            if not page:
                skipped.append(key)
                continue
            meta = {**info, "file_id": file["id"], "path": file["path"]}
            yield key, page["rev"], file["title"], meta, "markdown", Sections(page["html"]).blocks

    sources = load(ROOT / "scripts/sources.json")
    checks = load(data / "sources.json")
    for row in load(data / "notices.json"):
        key = "notice:" + row["id"]
        if key not in allowed:
            skipped.append(key)
            continue
        try:
            meta, revision = reviewed(row, sources, checks)
        except ValueError as exc:
            skipped.append(f"{key}（{exc}）")
            continue
        body = "\n".join(meta[k] for k in ("summary", "change", "start", "end", "materials") if meta[k])
        yield key, revision, row["school"] + " · " + row["title"], meta, "notice", [(body, {})]


def build(output=WORK, permissions=POLICY, data=PUBLIC, *, now=None):
    from .live import sync_live

    sync_live(output, data, now)
    denied = set(load(output / "live/withdrawn.json"))
    output.mkdir(parents=True, exist_ok=True)
    skipped = []
    counts = {"intro": 0, "markdown": 0, "notice": 0}
    docs = list(documents(permissions, data, skipped, denied))
    with TemporaryDirectory(dir=output) as scratch:
        tmp = Path(scratch) / "catalog.sqlite"
        with closing(sqlite3.connect(tmp)) as db, db:
            db.executescript((ROOT / "rag/schema.sql").read_text())
            for doc_id, rev, title, meta, kind, blocks in docs:
                domain = doc_id.split(":")[0]
                counts[kind] += 1
                db.execute("INSERT INTO docs VALUES(?,?,?,?,0,?)", (doc_id, rev, domain, title, encode(meta)))
                for i, (body, locator) in enumerate(blocks):
                    chunk = digest([doc_id, rev, "marked-v1", locator, i, body])
                    rowid = db.execute(
                        "INSERT INTO chunks(chunk_id, doc_id, kind, body, locator_json) VALUES(?,?,?,?,?)",
                        (chunk, doc_id, kind, body, encode(locator)),
                    ).lastrowid
                    columns = [title, " ".join(locator.get("heading_path", [])), body]
                    db.execute(
                        "INSERT INTO fts(rowid,title_terms,heading_terms,body_terms) VALUES(?,?,?,?)",
                        (rowid, *(" ".join(terms(c)) for c in columns)),
                    )
            size = db.execute("SELECT count(*) FROM chunks").fetchone()[0]
            if (
                not size
                or db.execute("PRAGMA integrity_check").fetchone()[0] != "ok"
                or db.execute("PRAGMA foreign_key_check").fetchone()
                or size
                != db.execute("SELECT count(*) FROM chunks JOIN fts ON fts.rowid=chunks.row_id").fetchone()[0]
            ):
                raise ValueError("索引为空或校验失败")
            manifest = {
                "schema": 1,
                "mode": "local",
                "vectors": False,
                "snapshot": digest(docs),
                "documents": len(docs),
                "chunks": size,
                "counts": counts,
                "skipped": skipped,
            }
            db.execute("INSERT INTO snapshot VALUES(?)", (encode(manifest),))
        package = Path(scratch) / "package"
        package.mkdir()
        tmp.replace(package / "catalog.sqlite")
        report = {**manifest, "file_sha256": sha256((package / "catalog.sqlite").read_bytes()).hexdigest()}
        (package / "manifest.json").write_text(encode(report) + "\n")
        bundles = output / "snapshots"
        bundles.mkdir(exist_ok=True)
        target = bundles / report["file_sha256"]
        if not target.exists():
            package.rename(target)
        activate(output, target)
    return manifest


def link_to(link, target):
    with TemporaryDirectory(dir=link.parent) as scratch:
        temp = Path(scratch) / link.name
        temp.symlink_to(target)
        os.replace(temp, link)


def activate(root, bundle):
    """Validate a local package before switching. Revisions and revocations stay outside."""
    bundles = root / "snapshots"
    catalog = bundle / "catalog.sqlite"
    report = bundle / "manifest.json"
    if (
        bundle.is_symlink()
        or bundle.resolve().parent != bundles.resolve()
        or catalog.is_symlink()
        or report.is_symlink()
    ):
        raise ValueError("快照路径无效")
    manifest = load(report)
    fingerprint = sha256(catalog.read_bytes()).hexdigest()
    if manifest.pop("file_sha256") != fingerprint or bundle.name != fingerprint:
        raise ValueError("快照摘要不一致")
    with closing(sqlite3.connect(catalog.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        if json.loads(db.execute("SELECT manifest FROM snapshot").fetchone()[0]) != manifest:
            raise ValueError("快照版本不一致")
    current, previous = root / "current", root / "previous"
    old = previous.resolve() if previous.is_symlink() else None
    if current.is_symlink() and current.resolve() != bundle.resolve():
        link_to(previous, current.readlink())
    link_to(current, Path("snapshots") / bundle.name)
    for name in ("catalog.sqlite", "manifest.json"):
        link_to(root / name, Path("current") / name)
    if (
        old
        and old.parent == bundles.resolve()
        and re.fullmatch(r"[0-9a-f]{64}", old.name)
        and old not in (current.resolve(), previous.resolve())
        and old.exists()
    ):
        shutil.rmtree(old)


def connect(directory=WORK):
    db = sqlite3.connect((directory / "catalog.sqlite").as_uri() + "?mode=ro", uri=True)
    db.row_factory = sqlite3.Row
    return db
