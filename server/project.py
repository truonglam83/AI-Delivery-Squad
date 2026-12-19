"""Dự án của hệ thống (bản thật): **một dự án duy nhất**, khai trong file cấu hình (`ADS_PROJECT_FILE`).

File dự án ghi tên, repo GitHub và thành viên (GitHub login + role). Có dự án mới thì sửa file đó
(hoặc trỏ `ADS_PROJECT_FILE` sang file khác) rồi khởi động lại server: cùng một workflow, agent, skill,
chỉ đổi repo, thành viên và tài liệu. Dữ liệu run của mỗi repo nằm ở file SQLite riêng nên không lẫn.

Server chỉ lưu thêm ở SQLite những thứ đổi trên UI hoặc lúc đăng nhập:
- role thành viên PM sửa ở trang Repo & thành viên (ghi đè danh sách trong file),
- token GitHub để agent ghi repo: `GITHUB_TOKEN` nếu có, không thì token của PM đăng nhập đầu tiên.
"""

from __future__ import annotations

import json
import re
import sqlite3
import threading
import unicodedata
from datetime import datetime, timezone
from pathlib import Path

ROLES = ("pm", "ba", "lead", "dev", "tester")


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def slug(text: str) -> str:
    text = unicodedata.normalize("NFKD", text.replace("đ", "d").replace("Đ", "D")).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:60] or "du-an"


def members_from_file(project: dict) -> list[dict]:
    """`members: [{login, role}]` của file dự án → `[{login, name, roles}]` (gộp role theo login)."""
    out: dict[str, dict] = {}
    for m in project.get("members") or []:
        login = str(m.get("login") or "").strip()
        if not login:
            continue
        cur = out.setdefault(login.lower(), {"login": login, "name": m.get("name") or login, "roles": []})
        if m.get("role") in ROLES and m["role"] not in cur["roles"]:
            cur["roles"].append(m["role"])
    return list(out.values())


def clean_members(members: list[dict]) -> list[dict]:
    """Bỏ người không có role, bỏ role lạ, gộp login trùng."""
    out: dict[str, dict] = {}
    for m in members:
        login = (m.get("login") or "").strip()
        roles = [r for r in m.get("roles") or [] if r in ROLES]
        if not login or not roles:
            continue
        cur = out.setdefault(login.lower(), {"login": login, "name": m.get("name") or login, "roles": []})
        cur["roles"] += [r for r in roles if r not in cur["roles"]]
    return list(out.values())


class ProjectState:
    """Phần thay đổi lúc chạy của dự án, theo repo: role sửa trên UI, token, đã chuẩn bị repo chưa."""

    def __init__(self, db: str | Path):
        self.db = str(db)
        self._mem = sqlite3.connect(":memory:", check_same_thread=False) if self.db == ":memory:" else None
        self.lock = threading.Lock()
        with self._c() as c:
            c.execute("create table if not exists project_state (repo text primary key, members text,"
                      " token text, token_by text, prepared_at text)")

    def _c(self) -> sqlite3.Connection:
        return self._mem or sqlite3.connect(self.db)

    def _get(self, repo: str, col: str):
        with self._c() as c:
            r = c.execute(f"select {col} from project_state where lower(repo)=lower(?)", (repo,)).fetchone()
        return r[0] if r else None

    def _set(self, repo: str, **vals) -> None:
        with self.lock, self._c() as c:
            c.execute("insert or ignore into project_state (repo) values (?)", (repo,))
            for k, v in vals.items():
                c.execute(f"update project_state set {k}=? where lower(repo)=lower(?)", (v, repo))

    def members(self, repo: str) -> list[dict] | None:
        raw = self._get(repo, "members")
        return json.loads(raw) if raw else None

    def set_members(self, repo: str, members: list[dict]) -> None:
        self._set(repo, members=json.dumps(members, ensure_ascii=False))

    def token(self, repo: str) -> tuple[str | None, str | None]:
        return self._get(repo, "token"), self._get(repo, "token_by")

    def set_token(self, repo: str, token: str, by: str) -> None:
        self._set(repo, token=token, token_by=by)

    def prepared(self, repo: str) -> bool:
        return bool(self._get(repo, "prepared_at"))

    def mark_prepared(self, repo: str) -> None:
        self._set(repo, prepared_at=_now())


def is_member(members: list[dict], login: str) -> bool:
    return any(m["login"].lower() == login.lower() for m in members)


def engine_project(template: dict, members: list[dict]) -> dict:
    """Cấu hình dự án cho engine: file dự án, thành viên lấy theo bản đang dùng (có thể đã sửa trên UI)."""
    return {**template, "members": [{"login": m["login"], "role": r} for m in members for r in m["roles"]]}
