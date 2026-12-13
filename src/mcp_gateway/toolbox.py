"""Phần thực thi của từng tool trong config/tools.yaml. Không kiểm quyền ở đây (Gateway lo)."""

from __future__ import annotations

import shlex
import subprocess
from pathlib import Path
from typing import Any, Callable

from src.workers.context import GitHubClient

# Agent không bao giờ được push thẳng lên các nhánh này (xem docs/BRANCHING.md).
PROTECTED_BRANCHES = {"main", "master", "develop"}
MAX_OUTPUT = 6000


class ToolError(Exception):
    """Lỗi trả về cho agent đọc được, không phải bug của server."""


def _tail(text: str) -> str:
    return text if len(text) <= MAX_OUTPUT else "...(cắt bớt)...\n" + text[-MAX_OUTPUT:]


class ToolBox:
    def __init__(self, worktree: Path, docs_dir: Path | None = None, github: GitHubClient | None = None,
                 test_command: str = "python -m pytest -q"):
        self.worktree = worktree.resolve()
        self.docs_dir = (docs_dir or worktree).resolve()
        self.github = github
        self.test_command = test_command
        self._impl: dict[str, Callable[..., Any]] = {
            "docs.read": self.docs_read,
            "repo.read": self.repo_read,
            "repo.write": self.repo_write,
            "repo.run_tests": self.repo_run_tests,
            "app.run": self.app_run,
            "git.commit": self.git_commit,
            "git.push": self.git_push,
            "github.read_issue": self.github_read_issue,
            "github.create_issue": self.github_create_issue,
            "github.update_labels": self.github_update_labels,
            "github.assign": self.github_assign,
            "github.comment": self.github_comment,
            "github.read_pr": self.github_read_pr,
            "github.open_pr": self.github_open_pr,
            "github.merge_pr": self.github_merge_pr,
            "github.close_issue": self.github_close_issue,
        }

    def run(self, tool_id: str, **args: Any) -> Any:
        fn = self._impl.get(tool_id)
        if fn is None:
            raise ToolError(f"tool '{tool_id}' chưa có phần thực thi")
        return fn(**args)

    # ------------------------------------------------------------ helpers
    def _inside(self, base: Path, rel: str) -> Path:
        """Chặn đường dẫn thoát ra ngoài thư mục được phép (../, đường dẫn tuyệt đối, .git)."""
        p = (base / rel).resolve()
        if p != base and base not in p.parents:
            raise ToolError(f"đường dẫn '{rel}' nằm ngoài {base.name}/")
        if ".git" in p.relative_to(base).parts:
            raise ToolError("không được đọc hay sửa thư mục .git")
        return p

    def _git(self, *args: str) -> str:
        r = subprocess.run(["git", *args], cwd=self.worktree, capture_output=True, text=True, timeout=120)
        if r.returncode != 0:
            raise ToolError(f"git {' '.join(args)} lỗi: {(r.stderr or r.stdout).strip()}")
        return r.stdout.strip()

    def _gh(self) -> GitHubClient:
        if self.github is None:
            raise ToolError("chưa cấu hình GitHub (đặt GITHUB_TOKEN và GITHUB_REPO)")
        return self.github

    # ------------------------------------------------------------ docs / repo
    def docs_read(self, path: str) -> str:
        from src.ingestor import InputIngestor  # import muộn: pandas nặng
        p = self._inside(self.docs_dir, path)
        if not p.is_file():
            raise ToolError(f"không thấy file '{path}'")
        return InputIngestor().ingest(p)

    def repo_read(self, path: str = ".") -> str:
        p = self._inside(self.worktree, path)
        if p.is_dir():
            names = sorted(c.name + ("/" if c.is_dir() else "") for c in p.iterdir() if c.name != ".git")
            return "\n".join(names)
        if not p.is_file():
            raise ToolError(f"không thấy '{path}'")
        return p.read_text(encoding="utf-8", errors="replace")

    def repo_write(self, path: str, content: str) -> str:
        p = self._inside(self.worktree, path)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, encoding="utf-8")
        return f"đã ghi {path} ({len(content)} ký tự)"

    def repo_run_tests(self) -> dict:
        try:
            r = subprocess.run(shlex.split(self.test_command), cwd=self.worktree, capture_output=True,
                               text=True, timeout=900)
        except subprocess.TimeoutExpired:
            raise ToolError("test chạy quá 15 phút")
        return {"command": self.test_command, "exit_code": r.returncode, "passed": r.returncode == 0,
                "output": _tail(r.stdout + r.stderr)}

    def app_run(self) -> str:
        raise ToolError("app.run chưa làm (Phase 8: sandbox chạy app)")

    # ------------------------------------------------------------ git
    def git_commit(self, message: str) -> dict:
        self._git("add", "-A")
        if not self._git("status", "--porcelain"):
            raise ToolError("không có thay đổi để commit")
        self._git("commit", "-m", message)
        return {"sha": self._git("rev-parse", "HEAD"), "branch": self._git("branch", "--show-current")}

    def git_push(self) -> dict:
        branch = self._git("branch", "--show-current")
        if branch in PROTECTED_BRANCHES or not branch:
            raise ToolError(f"không được push nhánh '{branch}', hãy làm trên feature/... hoặc fix/...")
        self._git("push", "-u", "origin", branch)
        return {"branch": branch}

    # ------------------------------------------------------------ github
    def github_read_issue(self, number: int) -> dict:
        return self._gh().read_issue(number)

    def github_create_issue(self, title: str, body: str, labels: list[str] | None = None) -> dict:
        number, url = self._gh().create_issue(title, body, labels or [])
        return {"number": number, "url": url}

    def github_update_labels(self, number: int, labels: list[str]) -> str:
        self._gh().set_labels(number, labels)
        return "ok"

    def github_assign(self, number: int, logins: list[str]) -> str:
        self._gh().assign(number, logins)
        return "ok"

    def github_comment(self, number: int, body: str) -> dict:
        return {"url": self._gh().comment(number, body)}

    def github_read_pr(self, number: int) -> dict:
        return self._gh().read_pr(number)

    def github_open_pr(self, head_branch: str, title: str, body: str) -> dict:
        gh = self._gh()
        existing = gh.find_open_pr(head_branch)
        number, url = existing or gh.open_pr(head_branch, title, body)
        return {"number": number, "url": url, "created": existing is None}

    def github_merge_pr(self, number: int) -> dict:
        return {"sha": self._gh().merge_pr(number)}

    def github_close_issue(self, number: int, comment: str) -> str:
        self._gh().close_issue(number, comment)
        return "ok"
