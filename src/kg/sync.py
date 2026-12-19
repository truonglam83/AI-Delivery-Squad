"""Đưa dự án vào knowledge graph tự động, tuần tự theo từng bước của run engine.

Hệ thống chạy một dự án (file `ADS_PROJECT_FILE`, docs/DECISIONS.md mục 9). Đổi dự án thì engine dùng file DB khác
(`project-<id>.sqlite`), nên graph cũng sang file khác (`project-<id>-knowledge.sqlite`), không lẫn dữ liệu.

Engine gọi `on_step` sau mỗi node của mọi workflow (project, task, change_request...):
1. Lần đầu gặp một dự án: index repo đích (code, docs) vào dự án đó.
2. Sau mỗi bước: index state của run (tài liệu khách đã gộp, REQ, US, AC, TASK, API, bảng, TC, BUG...).
   Incremental theo sha nên bước nào không đổi state thì không tốn gì.

Nhãn dự án trong graph lấy từ `ProjectConfig.name` trong state (cột `project`).
Lỗi khi index không bao giờ làm hỏng run: ghi log rồi bỏ qua.
"""

from __future__ import annotations

import logging
import re
from pathlib import Path

from src.kg import build
from src.kg.store import KnowledgeStore

log = logging.getLogger(__name__)


def project_key(data: dict) -> str | None:
    """Khoá dự án trong graph: ProjectConfig.name, viết thường, chỉ chữ số và gạch."""
    proj = data.get("project")
    name = proj.get("name") if isinstance(proj, dict) else getattr(proj, "name", None)
    if not name:
        return None
    return re.sub(r"[^\w.-]+", "-", str(name).strip().lower()).strip("-") or None


class KnowledgeSync:
    def __init__(self, db: Path | str, repo_dir: Path | str | None = None):
        self.db = str(db)
        self.store = KnowledgeStore(db)
        self.repo_dir = Path(repo_dir) if repo_dir else None
        self._repo_done: set[str] = set()

    def env(self, project: str | None) -> dict[str, str]:
        """Biến môi trường cho MCP server của agent: agent hỏi đúng graph của dự án đang chạy."""
        if not project or self.db == ":memory:":
            return {}
        return {"SQUAD_KG_DB": self.db, "SQUAD_KG_PROJECT": project}

    def on_step(self, run_id: str, data: dict) -> str | None:
        """Index state hiện tại của run. Trả tên dự án đã cập nhật (None nếu run không có ProjectConfig)."""
        project = project_key(data)
        if not project:
            return None
        try:
            if self.repo_dir and project not in self._repo_done and self.repo_dir.is_dir():
                build.index_repo(self.store, project, self.repo_dir)
                self._repo_done.add(project)
            build.index_artifacts(self.store, project, f"run:{run_id}", data)
        except Exception:  # graph là phần phụ, không được làm dừng flow giao hàng
            log.exception("knowledge graph: index run %s lỗi", run_id)
        return project

    def status(self, project: str) -> dict:
        return self.store.stats(project)
