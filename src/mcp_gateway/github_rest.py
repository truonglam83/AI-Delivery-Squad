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

    def add_labels(self, number: int, labels: list[str]) -> None:
        self._r("POST", f"/issues/{number}/labels", {"labels": labels})

    def assign(self, number: int, logins: list[str]) -> None:
        self._r("POST", f"/issues/{number}/assignees", {"assignees": logins})

    # ---- chuẩn bị repo (PM đăng nhập lần đầu) / bắt đầu task
    def ensure_labels(self, labels: dict[str, str]) -> list[str]:
        """Tạo label còn thiếu (tên → màu hex không có #). Trả về các label vừa tạo."""
        have = {l["name"].lower() for l in self._r("GET", "/labels?per_page=100") or []}
        made = []
        for name, color in labels.items():
            if name.lower() not in have:
                self._r("POST", "/labels", {"name": name, "color": color})
                made.append(name)
        return made

    def branch_sha(self, branch: str) -> str | None:
        try:
            return self._r("GET", f"/git/ref/heads/{branch}")["object"]["sha"]
        except Exception:  # noqa: BLE001  (404: chưa có branch)
            return None

    def create_branch(self, branch: str, base: str) -> bool:
        """Tạo branch từ base trên GitHub. Đã có thì thôi (trả False)."""
        if self.branch_sha(branch):
            return False
        sha = self.branch_sha(base)
        if not sha:
            raise RuntimeError(f"Repo {self.repo} chưa có branch {base}")
        self._r("POST", "/git/refs", {"ref": f"refs/heads/{branch}", "sha": sha})
        return True

    def put_file(self, branch: str, path: str, content: bytes, message: str) -> str:
        """Ghi một file lên branch (tạo mới hoặc ghi đè), trả link xem file trên GitHub."""
        import base64
        import urllib.error

        body = {"message": message, "content": base64.b64encode(content).decode(), "branch": branch}
        try:
            cur = self._r("GET", f"/contents/{path}?ref={branch}")
            if isinstance(cur, dict) and cur.get("sha"):
                body["sha"] = cur["sha"]
        except urllib.error.HTTPError as e:
            if e.code != 404:
                raise
        d = self._r("PUT", f"/contents/{path}", body)
        return d["content"]["html_url"]

    def delete_branch(self, branch: str) -> None:
        self._r("DELETE", f"/git/refs/heads/{branch}")

    def find_open_pr(self, head_branch: str) -> tuple[int, str] | None:
        owner = self.repo.split("/")[0]
        prs = self._r("GET", f"/pulls?state=open&head={owner}:{head_branch}")
        return (prs[0]["number"], prs[0]["html_url"]) if prs else None

    def open_pr(self, head_branch: str, title: str, body: str, base: str = "develop") -> tuple[int, str]:
        d = self._r("POST", "/pulls", {"head": head_branch, "base": base, "title": title, "body": body})
        return d["number"], d["html_url"]

    def request_review(self, pr_number: int, logins: list[str]) -> None:
        self._r("POST", f"/pulls/{pr_number}/requested_reviewers", {"reviewers": logins})

    def ci_status(self, pr_number: int) -> tuple[str, list[str]]:
        """CI trên commit cuối của MR: pending | success | failure | none (repo không có CI), kèm check đỏ."""
        sha = self._r("GET", f"/pulls/{pr_number}")["head"]["sha"]
        runs = self._r("GET", f"/commits/{sha}/check-runs?per_page=100").get("check_runs", [])
        combined = self._r("GET", f"/commits/{sha}/status")
        statuses = combined.get("statuses", []) if isinstance(combined, dict) else []
        bad_conc = {"failure", "cancelled", "timed_out", "action_required", "startup_failure"}
        failures = [f"{r['name']}: {r.get('details_url') or r.get('html_url') or ''}".rstrip(": ")
                    for r in runs if r.get("status") == "completed" and r.get("conclusion") in bad_conc]
        failures += [f"{s['context']}: {s.get('target_url') or ''}".rstrip(": ") for s in statuses if s.get("state") in ("failure", "error")]
        if failures:
            return "failure", failures
        if any(r.get("status") != "completed" for r in runs) or any(s.get("state") == "pending" for s in statuses):
            return "pending", []
        return ("success" if runs or statuses else "none"), []

    def branch_behind(self, branch: str, base: str) -> int:
        """Số commit của base mà branch chưa có (GitHub compare base...branch)."""
        from urllib.parse import quote

        return int(self._r("GET", f"/compare/{quote(base, safe='')}...{quote(branch, safe='')}").get("behind_by", 0))

    def merge_base_into(self, branch: str, base: str) -> str:
        """Merge base vào branch ngay trên GitHub (như "Update branch"). Trả updated | none | conflict."""
        import urllib.error

        try:
            d = self._r("POST", "/merges", {"base": branch, "head": base,
                                            "commit_message": f"Merge {base} vào {branch}: cập nhật trước khi test"})
        except urllib.error.HTTPError as e:
            if e.code == 409:
                return "conflict"
            raise
        return "updated" if d else "none"  # 204: không có gì để merge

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
