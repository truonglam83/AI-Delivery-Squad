"""Ngữ cảnh engine truyền cho worker: client GitHub và nhãn trạng thái."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable, Protocol


class GitHubClient(Protocol):
    def create_issue(self, title: str, body: str, labels: list[str]) -> tuple[int, str]: ...
    def set_labels(self, number: int, labels: list[str]) -> None: ...
    def add_labels(self, number: int, labels: list[str]) -> None: ...  # thêm, giữ label cũ
    def assign(self, number: int, logins: list[str]) -> None: ...
    def find_open_pr(self, head_branch: str) -> tuple[int, str] | None: ...
    def open_pr(self, head_branch: str, title: str, body: str, base: str) -> tuple[int, str]: ...
    def request_review(self, pr_number: int, logins: list[str]) -> None: ...
    def merge_pr(self, pr_number: int) -> str: ...
    def close_issue(self, number: int, comment: str) -> None: ...
    # Dùng bởi lớp MCP (src/mcp_gateway)
    def read_issue(self, number: int) -> dict: ...
    def comment(self, number: int, body: str) -> str: ...
    def read_pr(self, number: int) -> dict: ...
    # Tuỳ chọn: so branch với nhánh gốc và kéo nhánh gốc vào branch trước khi test, trước khi merge
    # def branch_behind(self, branch: str, base: str) -> int
    # def merge_base_into(self, branch: str, base: str) -> str   # updated | none | conflict
    # Tuỳ chọn: đẩy evidence lên git (client nào không có thì evidence chỉ nằm ở máy chạy engine)
    # def create_branch(self, branch: str, base: str) -> bool
    # def put_file(self, branch: str, path: str, content: bytes, message: str) -> str


@dataclass
class WorkerContext:
    github: GitHubClient | None = None
    status_labels: dict[str, str] = field(default_factory=dict)
    ci_wait_seconds: float = 900  # chờ CI của MR tối đa bao lâu trước khi merge
    ci_poll_seconds: float = 15
    base_branch: str = "develop"  # branch task tách từ develop, MR vào develop; develop lên main theo lịch release
    evidence_dir: str = "artifacts/test-evidence"  # nơi lưu ảnh chụp và file xlsx test case
    skill_runner: Callable[[str, str, dict], Any] | None = None  # (skill_id, version, inputs) -> output; A10 chạy hồi quy skill
    doc_changed_label: str = "doc-changed"  # issue đang làm dở mà tài liệu đổi
    confirm_label: str = "need: confirm"
    mentioned: set = field(default_factory=set)  # (issue, cổng, lượt) đã mention người cần chốt, tránh mention lặp khi resume  # task đang dừng chờ người chốt (hội đồng leo thang, bằng chứng thiếu, vượt số vòng)
    type_labels: dict[str, str] = field(default_factory=lambda: {"task": "type: task", "bug": "type: bug"})
