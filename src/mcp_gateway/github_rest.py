"""GitHubClient gọi thẳng REST API bằng urllib (không thêm thư viện).

Cần GITHUB_TOKEN và GITHUB_REPO="owner/name". `transport` cho phép test thay bằng hàm giả.
"""

from __future__ import annotations

import json
import urllib.request
from typing import Any, Callable

Transport = Callable[[str, str, dict | None], Any]  # (method, path, body) -> json


class GitHubRestClient:
    def __init__(self, repo: str, token: str = "", api: str = "https://api.github.com",
                 transport: Transport | None = None):
        self.repo, self.token, self.api = repo, token, api.rstrip("/")
        self._send = transport or self._http

    def _http(self, method: str, path: str, body: dict | None) -> Any:
        req = urllib.request.Request(self.api + path, method=method,
                                     data=json.dumps(body).encode() if body is not None else None)
        req.add_header("Accept", "application/vnd.github+json")
        req.add_header("Authorization", f"Bearer {self.token}")
        req.add_header("Content-Type", "application/json")
        with urllib.request.urlopen(req, timeout=30) as r:
            raw = r.read()
        return json.loads(raw) if raw else None

    def _r(self, method: str, path: str, body: dict | None = None) -> Any:
        return self._send(method, f"/repos/{self.repo}{path}", body)

    # ---- GitHubClient
    def create_issue(self, title: str, body: str, labels: list[str]) -> tuple[int, str]:
        d = self._r("POST", "/issues", {"title": title, "body": body, "labels": labels})
        return d["number"], d["html_url"]

    def set_labels(self, number: int, labels: list[str]) -> None:
        self._r("PUT", f"/issues/{number}/labels", {"labels": labels})

    def assign(self, number: int, logins: list[str]) -> None:
        self._r("POST", f"/issues/{number}/assignees", {"assignees": logins})

    def find_open_pr(self, head_branch: str) -> tuple[int, str] | None:
        owner = self.repo.split("/")[0]
        prs = self._r("GET", f"/pulls?state=open&head={owner}:{head_branch}")
        return (prs[0]["number"], prs[0]["html_url"]) if prs else None

    def open_pr(self, head_branch: str, title: str, body: str, base: str = "develop") -> tuple[int, str]:
        d = self._r("POST", "/pulls", {"head": head_branch, "base": base, "title": title, "body": body})
        return d["number"], d["html_url"]

    def request_review(self, pr_number: int, logins: list[str]) -> None:
        self._r("POST", f"/pulls/{pr_number}/requested_reviewers", {"reviewers": logins})

    def merge_pr(self, pr_number: int) -> str:
        return self._r("PUT", f"/pulls/{pr_number}/merge", {"merge_method": "squash"})["sha"]

    def close_issue(self, number: int, comment: str) -> None:
        if comment:
            self.comment(number, comment)
        self._r("PATCH", f"/issues/{number}", {"state": "closed"})

    def read_issue(self, number: int) -> dict:
        d = self._r("GET", f"/issues/{number}")
        comments = self._r("GET", f"/issues/{number}/comments?per_page=100")
        return {"number": d["number"], "title": d["title"], "state": d["state"], "body": d.get("body") or "",
                "labels": [l["name"] for l in d.get("labels", [])],
                "assignees": [a["login"] for a in d.get("assignees", [])],
                "comments": [{"author": c["user"]["login"], "body": c["body"]} for c in comments]}

    def comment(self, number: int, body: str) -> str:
        return self._r("POST", f"/issues/{number}/comments", {"body": body})["html_url"]

    def read_pr(self, number: int) -> dict:
        d = self._r("GET", f"/pulls/{number}")
        files = self._r("GET", f"/pulls/{number}/files?per_page=100")
        reviews = self._r("GET", f"/pulls/{number}/reviews?per_page=100")
        return {"number": d["number"], "title": d["title"], "state": d["state"], "body": d.get("body") or "",
                "head": d["head"]["ref"], "base": d["base"]["ref"], "url": d["html_url"],
                "files": [{"path": f["filename"], "status": f["status"], "patch": f.get("patch", "")} for f in files],
                "reviews": [{"author": r["user"]["login"], "state": r["state"], "body": r.get("body") or ""}
                            for r in reviews]}
