"""Local evidence retrieval. Only reviewed fields and verbatim passages leave this module."""

from datetime import datetime
import json
import re
from urllib.parse import quote
from pathlib import Path

from .index import terms, POLICY, PUBLIC
from .live import read_current, Updating
from .notice_clock import BEIJING, assess, material_state, state as state


SCHOOLS = {"北大": "北京大学", "山大": "山东大学", "中科大": "中国科学技术大学"}
NOTICE_TYPES = {
    "夏令营": "夏令营",
    "科学营": "夏令营",
    "预推免": "预推免",
    "预报名": "预推免",
    "冬令营": "冬令营",
}
STOP = set(
    "多少 什么 么是 为什 如何 怎么 能否 可以 请问 本篇 笔记 示例 里的 中的 是多 是什 哪些 有哪 的是 一个 这个 分别 结果 资料".split()
)


def course_hits(db, question, scope, limit, allowed):
    # Expand course abbreviations only for a course lookup, never inject broad
    # aliases such as UDP or 二叉树 into the body of unrelated documents.
    for row in db.execute(
        "SELECT meta_json FROM docs WHERE domain='course' AND json_extract(meta_json, '$.file_id') IS NULL"
    ):
        meta = json.loads(row[0])
        if question.casefold() in {
            a.casefold() for a in meta["aliases"] if a in ("计网", "数构") or (a.isascii() and len(a) == 2)
        }:
            question = meta["course"]
            break
    words = list(dict.fromkeys(t for t in terms(question) if t not in STOP and (len(t) > 1 or t.isascii())))[
        :24
    ]
    single = bool(re.fullmatch(r"[\u3400-\u9fff]", question))
    if not words:
        # A single subject such as 栈 has no bigram. Restrict this fallback to
        # the course catalog and keep the same source and scope checks.
        if not single:
            return []
        words = [question]
    where = ["domain = 'course'", "fts MATCH ?"]
    args = [" OR ".join('"' + token + '"' for token in words)]
    if single:
        where[1] = "instr(body, ?) > 0"
        args = [question]
    for key in ("course_id", "file_id"):
        if scope.get(key):
            where.append(f"json_extract(meta_json, '$.{key}') = ?")
            args.append(scope[key])
    sql = (
        "SELECT docs.*, chunks.body, chunks.locator_json, chunks.chunk_id, chunks.kind "
        "FROM fts JOIN chunks ON fts.rowid = chunks.row_id JOIN docs USING(doc_id) WHERE "
        + " AND ".join(where)
        + " ORDER BY bm25(fts,4,2,1), row_id LIMIT 20"
    )
    results = []
    for row in db.execute(sql, args):
        if row["doc_id"] not in allowed:
            continue
        loc = json.loads(row["locator_json"])
        meta = json.loads(row["meta_json"])
        headings = loc.get("heading_path", [])
        body = row["body"]
        haystack = set(terms(" ".join([row["title"], *headings, body])))
        if any(w.isdigit() and w not in haystack for w in words):
            continue
        hits = set(words) & haystack
        if single:
            hits.add(question)
        if not hits or (len(words) >= 4 and len(hits) == 1 and not any(w.isascii() for w in hits)):
            continue
        path = "/#/course/" + quote(meta["course_id"], safe="")
        loc["course_id"] = meta["course_id"]
        if "file_id" in meta:
            loc["file_id"] = meta["file_id"]
            path += "/" + quote(meta["file_id"], safe="")
        if "section" in loc:
            path += "?section=" + str(loc["section"])
        # An answer is always copied from a line in the located passage, never composed.
        lines = [line.strip() for line in body.splitlines() if line.strip()]
        # Give terms specific to the question more weight than the file name.
        distinctive = hits - {w for w in terms(row["title"]) if not w.isascii()}

        def relevance(line):
            if single:
                return int(question in line)
            matched = set(terms(line)) & (distinctive or hits)
            return sum(2 if w.isascii() else 1 for w in matched)

        excerpt = max(lines, key=relevance)
        results.append(
            {
                "doc_id": row["doc_id"],
                "doc_rev": row["doc_rev"],
                "chunk_id": row["chunk_id"],
                "title": " · ".join([row["title"], *headings]),
                "course": meta["course"],
                "quote": excerpt,
                "passage": body,
                "href": path,
                "locator": loc,
            }
        )
    # An opening exercise often repeats the question. Prefer its answer-bearing section.
    if results and "section" not in results[0]["locator"]:
        for i, item in enumerate(results[1:], 1):
            if item["doc_id"] == results[0]["doc_id"] and "section" in item["locator"]:
                results.insert(0, results.pop(i))
                break
    return results[:limit]


def event_rows(records, requested=None):
    """Link only explicitly reviewed replacements. Return peer evidence on disagreement."""
    groups = {}
    for row, n in records:
        key = (n["school"], n.get("event_id") or row["doc_id"])
        groups.setdefault(key, []).append((row, n))
    result = []
    for group in groups.values():
        if requested and not any(n["id"] == requested for _, n in group):
            continue
        replaced = {n["supersedes"] for _, n in group if n.get("supersedes")}
        peers = [(r, n) for r, n in group if n["id"] not in replaced]
        fields = ("start", "end", "materials", "closed", "event_year", "cohort_year")
        conflict = any(len({n.get(k) for _, n in peers if n.get(k) not in ("", None)}) > 1 for k in fields)
        for r, n in peers:
            if not conflict and requested and requested not in replaced and n["id"] != requested:
                continue
            result.append((r, dict(n, conflict=conflict)))
    return result


def year_filters(q, scope, clock):
    filters = {key: {scope[key]} for key in ("cohort_year", "event_year", "posted_year") if scope.get(key)}
    for hit in re.finditer(r"20\d{2}|今年|去年|明年", q):
        term = hit.group()
        year = int(term) if term.isdigit() else clock.year + {"今年": 0, "去年": -1, "明年": 1}[term]
        suffix = q[hit.end() :].removeprefix("年")
        if suffix.startswith("届"):
            key = "cohort_year"
        elif suffix.startswith(("发布", "公布", "发出")) or q[: hit.start()].endswith(
            ("发布于", "发布年份", "发布", "公布于")
        ):
            key = "posted_year"
        else:
            key = "event_year"
        if not scope.get(key):
            filters.setdefault(key, set()).add(year)
        elif year != scope[key]:
            filters[key] = set()
    return filters


def notice_hits(records, question, scope, clock, limit):
    at = clock.strftime("%Y-%m-%dT%H:%M")
    q = re.sub(r"\s+", "", question)
    for alias, name in SCHOOLS.items():
        if name not in q:
            q = q.replace(alias, name)
    schools = {n["school"] for _, n in records if n["school"] in q}
    kinds = {kind for word, kind in NOTICE_TYPES.items() if word in q}
    scoped = scope.get("notice_id") or scope.get("school")
    years = year_filters(q, scope, clock)
    columns = "、".join(sorted({n["school"] + n["college"] for _, n in records}))
    latest = max((n.get("checked_at") or n["checked"] for _, n in records), default="暂无")
    coverage = (
        f"当前覆盖{columns}的 {len(records)} 条通知，最近人工核对 {latest.replace('T', ' ')}。请以学院官网为准。"
        if columns
        else "当前没有可查询的已审通知。请以学院官网为准。"
    )
    if not (
        schools
        or kinds
        or scoped
        or years
        or re.search("推免|保研|报名|在报|能报|可报|通知|截止|招生|直博|材料", q)
    ):
        return [], ["未找到相关通知，请输入学校、活动或报名时间。", coverage]
    if not schools and re.search(r"大学|学院|清华|复旦|浙大|南大|交大|武大|人大|北航", q) and not scoped:
        return [], ["本站没有找到与该院校匹配的已核对通知。", coverage]
    active_only = bool(re.search(r"还[可在能]|正在|在报|能报|可报|开放|现在|目前", q))
    matches = []
    for row, n in event_rows(records, scope.get("notice_id")):
        if any(scope.get(k) and n[k] != scope[k] for k in ("school", "college", "type")):
            continue
        if (schools and n["school"] not in schools) or (kinds and n["type"] not in kinds):
            continue
        # Compatibility with reviewed legacy titles. Never infer a cohort from the publication date.
        explicit = re.search(r"(20\d{2})\s*年(?!\s*届)", n["title"])
        n["event_year"] = n.get("event_year") or (int(explicit[1]) if explicit else None)
        n["posted_year"] = int(n["posted"][:4])
        if any(n.get(k) not in choices for k, choices in years.items()):
            continue
        status, warning, note = assess(n, clock)
        if scope.get("status") and status != scope["status"]:
            continue
        if active_only and not (schools or scoped) and status not in ("报名中", "时间冲突"):
            continue
        field = (
            "materials"
            if "材料" in q
            else "start"
            if re.search("何时开始|什么时候开始|报名开始", q)
            else "end"
        )
        value = n[field]
        material = material_state(n["materials"], at)
        if n["conflict"]:
            answer = "同一活动的公告存在冲突，暂不能确定截止时间。"
        else:
            fields = ["报名状态为" + status]
            if field == "start" or "报名时间" in q or not n["start"] and not n["closed"]:
                fields.append(
                    "报名开始时间为 " + n["start"].replace("T", " ") if n["start"] else "未收录报名开始时间"
                )
            if n["end"]:
                label = "上次核对的报名截止时间为 " if warning else "报名截止时间为 "
                fields.append(label + n["end"].replace("T", " "))
            else:
                fields.append("未收录报名截止时刻")
            if field == "materials":
                fields.append(
                    "材料截止时间为 " + value.replace("T", " ") + "（" + material + "）"
                    if value
                    else "未收录材料截止时间"
                )
            answer = "，".join(fields) + "。"
        matches.append(
            {
                "doc_id": row["doc_id"],
                "doc_rev": row["doc_rev"],
                "title": row["title"],
                "href": "/#/notice/" + quote(n["id"], safe=""),
                "locator": {"notice_id": n["id"]},
                "quote": n.get("evidence_excerpt") or n["summary"],
                "answer": answer,
                "state": status,
                "warning": warning,
                "note": note,
                "material_state": material,
                "official_url": n["url"],
                "supplement_url": n["supplement"],
                "field": field,
                "precision": "minute" if "T" in value else "date" if value else "unknown",
                **{
                    key: n.get(key)
                    for key in (
                        "posted",
                        "checked",
                        "checked_at",
                        "source_last",
                        "school",
                        "college",
                        "start",
                        "end",
                        "materials",
                        "type",
                        "change",
                        "version",
                        "event_year",
                        "cohort_year",
                        "posted_year",
                    )
                },
            }
        )
    if matches:
        matches.sort(key=lambda e: e["warning"] != "conflict")
        return matches[:limit], []
    missing = (
        "本站未查到符合条件且仍在报名的已核实通知。" if active_only else "本站未查到符合条件的已核实通知。"
    )
    if scope.get("notice_id") and not any(n["id"] == scope["notice_id"] for _, n in records):
        missing = "这条通知已不在当前公开范围内。"
    return [], [missing, coverage]


def retrieve(db, question, scope, limit=5, now=None, *, data=PUBLIC, permissions=POLICY):
    clock = (now or datetime.now(BEIJING)).astimezone(BEIJING)
    domain = scope.get("domain", "auto")
    notice = domain == "notice" or (
        domain == "auto"
        and (
            re.search(
                "保研|推免|夏令营|冬令营|科学营|报名|在报|能报|可报|招生|截止|直博|通知|材料|届", question
            )
            or any(s in question for s in (*SCHOOLS, *SCHOOLS.values()))
        )
    )
    root = Path(db.execute("PRAGMA database_list").fetchone()[2]).parent
    if root.parent.name == "snapshots":
        root = root.parent.parent
    for attempt in range(2):
        live = read_current(root, data, permissions)
        if notice:
            evidence, missing = notice_hits(live["rows"], question, scope, clock, limit)
        else:
            evidence = course_hits(db, question, scope, limit, live["allowed"])
            missing = [] if evidence else ["在所选范围内没有找到相关原文。请换个关键词，或调整检索范围。"]
        if read_current(root, data, permissions) == live:
            break
    else:
        raise Updating("通知已更新，请重新查询")
    for i, item in enumerate(evidence, 1):
        item["id"] = f"E{i}"
    warnings = sorted({e["warning"] for e in evidence if e.get("warning")})
    status = "answered" if evidence else "abstain"
    if warnings:
        status = "conflict" if "conflict" in warnings else "partial"
    return {
        "as_of": clock.isoformat(timespec="seconds"),
        "route": "notice_lookup" if notice else "course_qa",
        "mode": "rule" if notice else "extractive",
        "status": status,
        "evidence": evidence,
        "missing": missing,
        "warnings": warnings,
        "generation": live["generation"],
        "notice_count": len(live["rows"]),
    }
