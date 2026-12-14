"""Bản clone repo của mỗi workspace trên server, xác thực bằng token GitHub.

Token không nằm trong URL remote: đặt bằng `http.extraHeader` trong `.git/config` của bản clone
(chỉ server đọc được). Agent commit với tên "AI Delivery Squad".
"""

from __future__ import annotations

import base64
import subprocess
from pathlib import Path
from typing import Callable

Git = Callable[..., str]
AUTHOR = ("AI Delivery Squad", "ai-delivery-squad@users.noreply.github.com")


def _git(*a: str) -> str:
    return subprocess.run(["git", *a], check=True, capture_output=True, text=True).stdout


def _auth_header(token: str) -> str:
    return "Authorization: Basic " + base64.b64encode(f"x-access-token:{token}".encode()).decode()


def ensure_clone(repo: str, token: str, dest: Path | str, *, host: str = "https://github.com", git: Git = _git) -> Path:
    """Clone `owner/name` vào dest nếu chưa có, không thì fetch. Trả về đường dẫn bản clone."""
    dest = Path(dest)
    url = f"{host}/{repo}.git"
    header = f"http.{host}/.extraheader"
    if not (dest / ".git").exists():
        dest.parent.mkdir(parents=True, exist_ok=True)
        git("-c", f"{header}={_auth_header(token)}", "clone", url, str(dest))
    git("-C", str(dest), "config", header, _auth_header(token))  # token mới nhất của người bật workspace
    git("-C", str(dest), "config", "user.name", AUTHOR[0])
    git("-C", str(dest), "config", "user.email", AUTHOR[1])
    git("-C", str(dest), "fetch", "--prune", "origin")
    return dest


def standard_labels(status_labels: dict[str, str]) -> dict[str, str]:
    """Label hệ thống dùng trên issue, kèm màu."""
    colors = {"todo": "ededed", "in_progress": "fbca04", "in_review": "1d76db", "need_test": "c5def5",
              "testing": "5319e7", "done": "0e8a16"}
    out = {name: colors.get(k, "ededed") for k, name in status_labels.items()}
    out.update({"type: task": "0052cc", "type: bug": "d73a4a", "severity: critical": "b60205", "severity: major": "d93f0b",
                "severity: minor": "fbca04", "severity: trivial": "fef2c0", "doc-changed": "e99695", "change-request": "c2e0c6",
                "need: confirm": "d93f0b"})
    return out
