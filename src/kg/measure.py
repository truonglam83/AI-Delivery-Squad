"""Đo token đọc tài liệu: cách cũ (grep rồi đọc cả file) so với hỏi knowledge graph.

Cách cũ: agent tìm file chứa mọi từ khoá của câu hỏi rồi đọc trọn các file đó (tối đa 5 file đầu).
Cách mới: kg_search (top 8) + kg_explain node đầu + kg_read node đầu.
Token ước lượng ~3,5 ký tự/token như src/kit/savings.py. Đây là ước lượng offline, không gọi API.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from src.kg.build import list_repo_files
from src.kg.query import KnowledgeGraph
from src.kg.store import fold

CHARS_PER_TOKEN = 3.5
MAX_FILES = 5

# Câu hỏi mẫu cho repo này: kiểu agent hay phải tra khi làm task
SAMPLE_QUESTIONS = [
    "debate hướng xử lý leo thang người",
    "git_push chặn nhánh develop",
    "skill nào tạo TaskPlan",
    "quy tắc đặt tên nhánh feature",
    "AutonomyPolicy min_confidence",
    "repo_map cache theo commit",
    "agent reviewer được dùng tool nào",
    "migration reversible",
]


def tokens(text: str) -> int:
    return int(len(text) / CHARS_PER_TOKEN)


@dataclass
class Row:
    question: str
    files: list[str]
    old_tokens: int
    new_tokens: int

    @property
    def saved(self) -> float:
        return 1 - self.new_tokens / self.old_tokens if self.old_tokens else 0.0


def measure(kg: KnowledgeGraph, root: Path, questions: list[str] | None = None) -> list[Row]:
    files = [f for f in list_repo_files(root) if f.endswith((".md", ".yaml", ".yml"))]
    texts = {f: (root / f).read_text(encoding="utf-8", errors="replace") for f in files}
    folded = {f: fold(t) for f, t in texts.items()}
    rows = []
    for q in questions or SAMPLE_QUESTIONS:
        terms = [t for t in fold(q).split() if len(t) > 2]
        hit = [f for f in files if all(t in folded[f] for t in terms)][:MAX_FILES]
        if not hit:  # không file nào có đủ từ: agent thường đọc file khớp nhiều từ nhất
            ranked = sorted(files, key=lambda f: -sum(t in folded[f] for t in terms))
            hit = ranked[:2]
        old = sum(tokens(texts[f]) for f in hit)
        res = kg.search(q)
        new_text = res
        first = res.splitlines()[0][2:].split(" ")[0] if res.startswith("- ") else ""
        if first:
            new_text += kg.explain(first) + kg.read(first)
        rows.append(Row(q, hit, old, tokens(new_text)))
    return rows


def report(rows: list[Row]) -> str:
    lines = ["| Câu hỏi | Cách cũ (đọc file) | Knowledge graph | Tiết kiệm |", "|---|---:|---:|---:|"]
    for r in rows:
        lines.append(f"| {r.question} | {r.old_tokens:,} ({len(r.files)} file) | {r.new_tokens:,} | {r.saved:.0%} |")
    old, new = sum(r.old_tokens for r in rows), sum(r.new_tokens for r in rows)
    lines.append(f"| **Tổng** | **{old:,}** | **{new:,}** | **{1 - new / old:.0%}** |" if old else "")
    return "\n".join(lines)
