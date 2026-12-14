"""Workspace thật: mỗi repo GitHub được bật lên là một workspace, lưu trong SQLite.

Chỉ dùng khi đăng nhập GitHub (ADS_AUTH=github). Người bật phải có quyền ghi repo
và trở thành người tạo (chỉ người tạo sửa role, tắt workspace). Token GitHub của
người bật được giữ ở server để agent ghi lên repo khi chạy thật.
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
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:40] or "ws"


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


class WorkspaceStore:
    def __init__(self, db: str | Path):
        self.db = str(db)
        self._mem = sqlite3.connect(":memory:", check_same_thread=False) if self.db == ":memory:" else None
        self.lock = threading.Lock()
        with self._c() as c:
            c.execute("create table if not exists workspaces (id text primary key, name text, repo text unique,"
                      " members text, created_by text, created_at text, preview text, default_branch text, token text)")

    def _c(self) -> sqlite3.Connection:
        return self._mem or sqlite3.connect(self.db)

    @staticmethod
    def _row(r) -> dict:
        return {"id": r[0], "name": r[1], "repo": r[2], "members": json.loads(r[3]), "createdBy": r[4],
                "createdAt": r[5], "preview": json.loads(r[6] or "null"), "defaultBranch": r[7], "token": r[8]}

    def all(self) -> list[dict]:
        with self._c() as c:
            return [self._row(r) for r in c.execute("select * from workspaces order by created_at")]

    def get(self, wid: str) -> dict | None:
        with self._c() as c:
            r = c.execute("select * from workspaces where id=?", (wid,)).fetchone()
        return self._row(r) if r else None

    def by_repo(self, repo: str) -> dict | None:
        with self._c() as c:
            r = c.execute("select * from workspaces where lower(repo)=lower(?)", (repo,)).fetchone()
        return self._row(r) if r else None

    def create(self, *, name: str, repo: str, members: list[dict], created_by: str, preview: dict | None,
               default_branch: str, token: str, wid: str | None = None) -> dict:
        with self.lock, self._c() as c:
            base = wid or slug(name or repo.split("/")[-1])
            wid, k = base, 1
            while c.execute("select 1 from workspaces where id=?", (wid,)).fetchone():
                k += 1
                wid = f"{base}-{k}"
            c.execute("insert into workspaces values (?,?,?,?,?,?,?,?,?)",
                      (wid, name, repo, json.dumps(members, ensure_ascii=False), created_by, _now(),
                       json.dumps(preview), default_branch, token))
        return self.get(wid)

    def set_members(self, wid: str, members: list[dict]) -> None:
        with self._c() as c:
            c.execute("update workspaces set members=? where id=?", (json.dumps(members, ensure_ascii=False), wid))

    def delete(self, wid: str) -> None:
        with self._c() as c:
            c.execute("delete from workspaces where id=?", (wid,))


def visible_to(ws: dict, login: str) -> bool:
    login = login.lower()
    return ws["createdBy"].lower() == login or any(m["login"].lower() == login for m in ws["members"])


def project_from(ws: dict, template: dict) -> dict:
    """Cấu hình dự án cho engine từ workspace (các giới hạn vòng lấy theo file mẫu)."""
    keep = {k: v for k, v in template.items() if k not in ("name", "repo", "members")}
    return {"name": ws["name"], "repo": ws["repo"], **keep,
            "members": [{"login": m["login"], "role": r} for m in ws["members"] for r in m["roles"]]}
