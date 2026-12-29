"""Only local evidence is exposed. No collection, publication or model endpoints."""

import asyncio
from contextlib import closing
import json
from pathlib import Path
import sqlite3
from typing import Literal
from uuid import uuid4

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field, model_validator

from .index import WORK, PUBLIC, POLICY, connect
from .live import Updating, read_current
from .retrieval import retrieve

PREFIX = "/api/rag/v1"


class StrictInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True, str_min_length=1, str_max_length=128)


class Scope(StrictInput):
    domain: Literal["auto", "course", "notice"] = "auto"
    course_id: str | None = None
    file_id: str | None = None
    notice_id: str | None = None
    school: str | None = None
    college: str | None = None
    type: str | None = None
    posted_year: int | None = Field(default=None, ge=1900, le=2100)
    event_year: int | None = Field(default=None, ge=1900, le=2100)
    cohort_year: int | None = Field(default=None, ge=1900, le=2100)
    status: Literal["报名中", "已结束", "未开始", "待确认"] | None = None

    @model_validator(mode="after")
    def valid_scope(self):
        fields = self.model_dump(exclude_none=True).keys() - {"domain"}
        if self.file_id and not self.course_id:
            raise ValueError("缺少课程")
        if fields & {"course_id", "file_id"} and self.domain != "course":
            raise ValueError("课程范围不匹配")
        if fields - {"course_id", "file_id"} and self.domain != "notice":
            raise ValueError("通知范围不匹配")
        return self


class Ask(StrictInput):
    question: str = Field(min_length=1, max_length=500)
    scope: Scope = Field(default_factory=Scope)
    external_consent: Literal[False] = False


class Search(Ask):
    limit: int = Field(default=5, ge=1, le=10)


def failure(code, message, status):
    return JSONResponse(
        {"code": code, "message": message, "request_id": uuid4().hex, "retryable": status in (429, 503)},
        status_code=status,
        headers={"Cache-Control": "no-store", **({"Retry-After": "1"} if status == 429 else {})},
    )


def create_app(directory: Path = WORK, *, data=PUBLIC, permissions=POLICY, clock=None):
    api = FastAPI(docs_url=None, redoc_url=None)
    seats = asyncio.Semaphore(4)

    @api.middleware("http")
    async def guard(request: Request, call_next):
        if int(request.headers.get("content-length", "0")) > 32768:
            return failure("too_large", "请求内容过长", 413)
        if seats.locked():
            return failure("busy", "查询较多，请稍后重试", 429)
        async with seats:
            response = await call_next(request)
            response.headers["Cache-Control"] = "no-store"
            return response

    @api.exception_handler(RequestValidationError)
    async def invalid(request, exc):
        return failure("invalid", "请检查问题长度和检索范围", 422)

    @api.exception_handler(Updating)
    async def updating(request, exc):
        return failure("version_changed", "通知正在更新或暂时无法核验，请稍后刷新。", 503)

    @api.exception_handler(sqlite3.Error)
    async def unavailable(request, exc):
        return failure("not_ready", "检索索引暂不可用，请使用站内搜索", 503)

    @api.get(PREFIX + "/healthz")
    def health():
        return {"ok": True}

    @api.get(PREFIX + "/readyz")
    def ready():
        with closing(connect(directory)) as db:
            info = json.loads(db.execute("SELECT manifest FROM snapshot").fetchone()[0])
            live = read_current(directory, data, permissions)
            return {
                "ready": True,
                "mode": "local",
                "capabilities": ["extractive", "rule"],
                "counts": {**info["counts"], "notice": len(live["rows"])},
                "generation": live["generation"],
            }

    def run(query, *, answer):
        with closing(connect(directory)) as db:
            scope = query.scope.model_dump(exclude_none=True)
            filters = {"course_id": "course_id", "file_id": "file_id"}
            tests, values = [], []
            for name, field in filters.items():
                if name in scope:
                    tests.append(f"json_extract(meta_json, '$.{field}') = ?")
                    values.append(scope[name])
            if tests and not db.execute("SELECT 1 FROM docs WHERE " + " AND ".join(tests), values).fetchone():
                return failure("invalid_scope", "该资料未收录或范围不匹配", 422)
            info = json.loads(db.execute("SELECT manifest FROM snapshot").fetchone()[0])
            result = retrieve(
                db,
                query.question,
                scope,
                5 if answer else query.limit,
                now=clock() if clock else None,
                data=data,
                permissions=permissions,
            )
            info["counts"]["notice"] = result.pop("notice_count")
            result.update(request_id=uuid4().hex, snapshot=info["snapshot"], coverage=info["counts"])
            if answer:
                primary = result["evidence"][:1] if result["mode"] == "extractive" else result["evidence"]
                result["claims"] = [
                    {"text": e.get("answer", e["quote"]), "evidence_ids": [e["id"]]} for e in primary
                ]
            for item in result["evidence"]:
                item.pop("answer", None)
            return result

    @api.post(PREFIX + "/ask")
    def ask(query: Ask):
        return run(query, answer=True)

    @api.post(PREFIX + "/search")
    def search(query: Search):
        return run(query, answer=False)

    return api


app = create_app()
