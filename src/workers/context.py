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
    def comment(self, number: int, body: str) -> str: ...  # trả URL của comment


@dataclass
class WorkerContext:
    github: GitHubClient | None = None
    status_labels: dict[str, str] = field(default_factory=dict)
    base_branch: str = "develop"  # branch task tách từ develop, MR vào develop; develop lên main theo lịch release
    evidence_dir: str = "artifacts/test-evidence"  # nơi lưu ảnh chụp và file xlsx test case
    skill_runner: Callable[[str, str, dict], Any] | None = None  # (skill_id, version, inputs) -> output; A10 chạy hồi quy skill
    doc_changed_label: str = "doc-changed"  # issue đang làm dở mà tài liệu đổi
    type_labels: dict[str, str] = field(default_factory=lambda: {"task": "type: task", "bug": "type: bug"})
