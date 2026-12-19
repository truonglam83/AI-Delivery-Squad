"""Dự án đang chạy (bản thật): hệ thống chỉ chạy **một dự án một lúc**, gắn với một repo GitHub.

Chỉ dùng khi đăng nhập GitHub (ADS_AUTH=github). Người mở dự án phải có quyền ghi repo và
trở thành người tạo (chỉ người tạo sửa role, kết thúc dự án). Token GitHub của người mở được
giữ ở server để agent ghi lên repo khi chạy thật.

Có dự án mới thì kết thúc dự án cũ rồi mở dự án mới: cùng một workflow, cùng agent và skill,
chỉ đổi repo, thành viên và tài liệu. Dự án đã kết thúc được giữ trong bảng `project_history`
(dữ liệu run của nó vẫn nằm ở file `project-<id>.sqlite`).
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
_COLS = "id text primary key, name text, repo text, members text, created_by text, created_at text," \
        " preview text, default_branch text, token text"


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def slug(text: str) -> str:
    text = unicodedata.normalize("NFKD", text.replace("đ", "d").replace("Đ", "D")).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:40] or "du-an"


def clean_members(members: list[dict], creator: str, creator_name: str) -> list[dict]:
    """Bỏ người không có role, bỏ role lạ, gộp login trùng; người tạo luôn có role PM."""
    out: dict[str, dict] = {}
    for m in members:
        login = (m.get("login") or "").strip()
        roles = [r for r in m.get("roles") or [] if r in ROLES]
        if not login or not roles:
            continue
        cur = out.setdefault(login.lower(), {"login": login, "name": m.get("name") or login, "roles": []})
        cur["roles"] += [r for r in roles if r not in cur["roles"]]
    me = out.setdefault(creator.lower(), {"login": creator, "name": creator_name or creator, "roles": []})
    if "pm" not in me["roles"]:
        me["roles"].insert(0, "pm")
    return list(out.values())


class ProjectStore:
    """Giữ đúng một dự án đang chạy (bảng `project` có tối đa một dòng)."""

    def __init__(self, db: str | Path):
        self.db = str(db)
        self._mem = sqlite3.connect(":memory:", check_same_thread=False) if self.db == ":memory:" else None
        self.lock = threading.Lock()
        with self._c() as c:
            c.execute(f"create table if not exists project ({_COLS})")
            c.execute(f"create table if not exists project_history ({_COLS}, closed_at text, closed_by text)")

    def _c(self) -> sqlite3.Connection:
        return self._mem or sqlite3.connect(self.db)

    @staticmethod
    def _row(r) -> dict:
        return {"id": r[0], "name": r[1], "repo": r[2], "members": json.loads(r[3]), "createdBy": r[4],
                "createdAt": r[5], "preview": json.loads(r[6] or "null"), "defaultBranch": r[7], "token": r[8]}

    def current(self) -> dict | None:
        with self._c() as c:
            r = c.execute("select * from project limit 1").fetchone()
        return self._row(r) if r else None

    def create(self, *, name: str, repo: str, members: list[dict], created_by: str, preview: dict | None,
               default_branch: str, token: str) -> dict:
        with self.lock, self._c() as c:
            if c.execute("select 1 from project").fetchone():
                raise ValueError("Đang có dự án chạy. Kết thúc dự án hiện tại trước khi mở dự án mới.")
            # id mới cho mỗi lần mở dự án, kể cả mở lại cùng repo, để dữ liệu run không lẫn với dự án cũ
            base = slug(name or repo.split("/")[-1])
            pid, k = base, 1
            while c.execute("select 1 from project_history where id=?", (pid,)).fetchone():
                k += 1
                pid = f"{base}-{k}"
            c.execute("insert into project values (?,?,?,?,?,?,?,?,?)",
                      (pid, name, repo, json.dumps(members, ensure_ascii=False), created_by, _now(),
                       json.dumps(preview), default_branch, token))
        return self.current()

    def set_members(self, members: list[dict]) -> None:
        with self._c() as c:
            c.execute("update project set members=?", (json.dumps(members, ensure_ascii=False),))

    def close(self, by: str) -> None:
        """Kết thúc dự án: chuyển sang lịch sử (bỏ token), để mở dự án mới."""
        with self.lock, self._c() as c:
            r = c.execute("select * from project limit 1").fetchone()
            if not r:
                return
            c.execute("insert or replace into project_history values (?,?,?,?,?,?,?,?,?,?,?)",
                      (*r[:8], "", _now(), by))
            c.execute("delete from project")

    def history(self) -> list[dict]:
        with self._c() as c:
            rows = c.execute("select * from project_history order by closed_at").fetchall()
        return [{**self._row(r[:9]), "closedAt": r[9], "closedBy": r[10]} for r in rows]


def is_member(rec: dict, login: str) -> bool:
    login = login.lower()
    return rec["createdBy"].lower() == login or any(m["login"].lower() == login for m in rec["members"])


def project_from(rec: dict, template: dict) -> dict:
    """Cấu hình dự án cho engine (các giới hạn vòng, luật autonomy lấy theo file mẫu: mọi dự án dùng chung workflow)."""
    keep = {k: v for k, v in template.items() if k not in ("name", "repo", "members")}
    return {"name": rec["name"], "repo": rec["repo"], **keep,
            "members": [{"login": m["login"], "role": r} for m in rec["members"] for r in m["roles"]]}
