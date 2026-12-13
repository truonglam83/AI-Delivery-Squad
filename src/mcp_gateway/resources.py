"""Resource chỉ đọc: rules, knowledge, skills, agents, workflows đang nằm trong repo."""

from __future__ import annotations

import re
from pathlib import Path

_NAME = re.compile(r"^[a-z0-9_-]+$")


class ResourceStore:
    # kind -> (thư mục, mẫu file với {name}, mô tả)
    KINDS = {
        "rules": ("rules", "{name}.md", "Bộ quy chuẩn trong rules/, ví dụ squad://rules/coding_standards"),
        "knowledge": ("knowledge", "{name}.md", "Tri thức tĩnh trong knowledge/, ví dụ squad://knowledge/architecture"),
        "skills": ("skills", "{name}/SKILL.md", "Hướng dẫn của một skill, ví dụ squad://skills/implement-task"),
        "agents": ("agents", "{name}.yaml", "Khai báo một agent, ví dụ squad://agents/dev"),
        "workflows": ("workflows", "{name}.yaml", "Khai báo một workflow, ví dụ squad://workflows/task"),
    }

    def __init__(self, root: Path):
        self.root = root

    def names(self, kind: str) -> list[str]:
        folder, pattern, _ = self.KINDS[kind]
        glob = pattern.replace("{name}", "*")
        base = self.root / folder
        if "/" in pattern:
            return sorted(p.parent.name for p in base.glob(glob))
        return sorted(p.name[: -len(pattern) + len("{name}")] for p in base.glob(glob))

    def read(self, kind: str, name: str) -> str:
        if kind not in self.KINDS:
            raise ValueError(f"loại resource '{kind}' không có")
        if not _NAME.match(name) or name not in self.names(kind):
            raise ValueError(f"không có squad://{kind}/{name}. Có: {', '.join(self.names(kind))}")
        folder, pattern, _ = self.KINDS[kind]
        return (self.root / folder / pattern.format(name=name)).read_text(encoding="utf-8")

    def index(self) -> str:
        lines = []
        for kind in self.KINDS:
            lines.append(f"## {kind}")
            lines += [f"- squad://{kind}/{n}" for n in self.names(kind)]
        return "\n".join(lines)
