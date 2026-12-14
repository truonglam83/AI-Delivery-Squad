"""Đăng nhập bằng GitHub (OAuth App) cho Workspace.

Bật khi có GITHUB_CLIENT_ID và GITHUB_CLIENT_SECRET (ADS_AUTH=github). Không có thì
chạy chế độ demo: không đăng nhập, UI chọn người ở thanh trên như trước.

Luồng: /api/auth/github/login chuyển sang GitHub → GitHub gọi lại
/api/auth/github/callback với code → server đổi code lấy token, đọc /user, tạo
phiên (cookie httpOnly `ads_sid`). Token GitHub chỉ nằm ở server, không gửi về trình duyệt.
"""

from __future__ import annotations

import json
import os
import secrets
import sqlite3
import time
import urllib.parse
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

COOKIE = "ads_sid"
STATE_COOKIE = "ads_oauth_state"
SESSION_TTL = 7 * 24 * 3600
SCOPES = "read:user repo"

# transport(method, url, headers, body) -> json; tiêm vào để test không gọi GitHub thật
Transport = Callable[[str, str, dict, bytes | None], Any]


def _http(method: str, url: str, headers: dict, body: bytes | None) -> Any:
    req = urllib.request.Request(url, method=method, data=body, headers=headers)
    with urllib.request.urlopen(req, timeout=30) as r:
        raw = r.read()
    return json.loads(raw) if raw else None


@dataclass
class AuthConfig:
    mode: str  # "github" | "demo"
    client_id: str = ""
    client_secret: str = ""
    public_url: str = "http://localhost:5173"  # gốc trang web (qua proxy Vite thì là cổng 5173)
    secure_cookie: bool = False

    @classmethod
    def from_env(cls) -> "AuthConfig":
        cid, sec = os.environ.get("GITHUB_CLIENT_ID", ""), os.environ.get("GITHUB_CLIENT_SECRET", "")
        mode = os.environ.get("ADS_AUTH") or ("github" if cid and sec else "demo")
        if mode == "github" and not (cid and sec):
            raise SystemExit("ADS_AUTH=github cần GITHUB_CLIENT_ID và GITHUB_CLIENT_SECRET (OAuth App trên GitHub).")
        url = os.environ.get("ADS_PUBLIC_URL", "http://localhost:5173").rstrip("/")
        return cls(mode, cid, sec, url, url.startswith("https://"))

    @property
    def callback(self) -> str:
        return f"{self.public_url}/api/auth/github/callback"


class Sessions:
    """Phiên đăng nhập lưu trong SQLite (sống qua lần khởi động lại server)."""

    def __init__(self, db: str | Path):
        self.db = str(db)
        self._mem = sqlite3.connect(":memory:", check_same_thread=False) if self.db == ":memory:" else None
        if not self._mem:
            Path(self.db).parent.mkdir(parents=True, exist_ok=True)
        with self._c() as c:
            c.execute("create table if not exists sessions (sid text primary key, login text, name text,"
                      " avatar text, token text, expires real)")

    def _c(self) -> sqlite3.Connection:
        return self._mem or sqlite3.connect(self.db)

    def create(self, user: dict, token: str) -> str:
        sid = secrets.token_urlsafe(32)
        with self._c() as c:
            c.execute("insert into sessions values (?,?,?,?,?,?)",
                      (sid, user["login"], user.get("name") or user["login"], user.get("avatar_url") or "",
                       token, time.time() + SESSION_TTL))
        return sid

    def get(self, sid: str | None) -> dict | None:
        if not sid:
            return None
        with self._c() as c:
            row = c.execute("select login, name, avatar, token, expires from sessions where sid=?", (sid,)).fetchone()
        if not row or row[4] < time.time():
            return None
        return {"login": row[0], "name": row[1], "avatarUrl": row[2], "token": row[3]}

    def delete(self, sid: str | None) -> None:
        if sid:
            with self._c() as c:
                c.execute("delete from sessions where sid=?", (sid,))


class GitHubOAuth:
    def __init__(self, cfg: AuthConfig, transport: Transport = _http,
                 web: str = "https://github.com", api: str = "https://api.github.com"):
        self.cfg, self.send, self.web, self.api = cfg, transport, web, api

    def authorize_url(self, state: str) -> str:
        q = urllib.parse.urlencode({"client_id": self.cfg.client_id, "redirect_uri": self.cfg.callback,
                                    "scope": SCOPES, "state": state, "allow_signup": "false"})
        return f"{self.web}/login/oauth/authorize?{q}"

    def exchange(self, code: str) -> str:
        body = urllib.parse.urlencode({"client_id": self.cfg.client_id, "client_secret": self.cfg.client_secret,
                                       "code": code, "redirect_uri": self.cfg.callback}).encode()
        r = self.send("POST", f"{self.web}/login/oauth/access_token",
                      {"Accept": "application/json", "Content-Type": "application/x-www-form-urlencoded"}, body)
        if not r or "access_token" not in r:
            raise PermissionError((r or {}).get("error_description") or "GitHub không trả token")
        return r["access_token"]

    def _get(self, token: str, path: str) -> Any:
        return self.send("GET", self.api + path, {"Accept": "application/vnd.github+json",
                                                  "Authorization": f"Bearer {token}",
                                                  "X-GitHub-Api-Version": "2022-11-28"}, None)

    def user(self, token: str) -> dict:
        return self._get(token, "/user")

    def repos(self, token: str) -> list[dict]:
        """Repo người dùng vào được (chủ, collaborator, thành viên tổ chức), mới cập nhật trước."""
        out: list[dict] = []
        for page in range(1, 4):  # tối đa 300 repo
            batch = self._get(token, f"/user/repos?per_page=100&page={page}&sort=updated"
                                     "&affiliation=owner,collaborator,organization_member") or []
            out += batch
            if len(batch) < 100:
                break
        return out


    def repo(self, token: str, full_name: str) -> dict:
        return self._get(token, f"/repos/{full_name}")

    def collaborators(self, token: str, full_name: str) -> list[str]:
        try:
            return [c["login"] for c in self._get(token, f"/repos/{full_name}/collaborators?per_page=100") or []]
        except Exception:  # noqa: BLE001  (không có quyền xem collaborator thì để trống)
            return []


def repo_entry(r: dict) -> dict:
    """Repo GitHub → RepoEntry của UI (thêm vài trường để hiển thị giống GitHub)."""
    perms = r.get("permissions") or {}
    return {
        "fullName": r["full_name"], "sshUrl": r.get("ssh_url") or f"git@github.com:{r['full_name']}.git",
        "webUrl": r.get("html_url"), "description": r.get("description") or "",
        "defaultBranch": r.get("default_branch") or "main", "private": bool(r.get("private")),
        "sshAccess": False, "canWrite": bool(perms.get("push")), "collaborators": [],
        "language": r.get("language"), "stars": r.get("stargazers_count", 0),
        "updatedAt": r.get("pushed_at") or r.get("updated_at"),
        "ownerAvatar": (r.get("owner") or {}).get("avatar_url"), "fork": bool(r.get("fork")),
        "archived": bool(r.get("archived")),
    }
