"""Đọc toàn bộ khai báo skill, agent, workflow từ đĩa thành một Registry."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml
from pydantic import ValidationError

from src.registry.specs import AgentSpec, SkillSpec, StatusSpec, ToolRegistry, WorkflowSpec

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent


@dataclass
class Issue:
    level: str  # "error" | "warning"
    code: str
    where: str
    message: str

    def __str__(self) -> str:
        return f"[{self.level.upper()}] {self.code} {self.where}: {self.message}"


@dataclass
class Registry:
    root: Path
    skills: dict[str, SkillSpec] = field(default_factory=dict)
    skill_docs: dict[str, str] = field(default_factory=dict)
    skill_dirs: dict[str, str] = field(default_factory=dict)
    agents: dict[str, AgentSpec] = field(default_factory=dict)
    workflows: dict[str, WorkflowSpec] = field(default_factory=dict)
    tools: ToolRegistry | None = None
    statuses: StatusSpec | None = None


def _read_yaml(path: Path) -> Any:
    with path.open(encoding="utf-8") as f:
        return yaml.safe_load(f)


def _fmt(err: ValidationError) -> str:
    parts = []
    for e in err.errors():
        loc = ".".join(str(x) for x in e["loc"]) or "(root)"
        parts.append(f"{loc}: {e['msg']}")
    return "; ".join(parts)


def load_registry(root: Path | None = None) -> tuple[Registry, list[Issue]]:
    """Đọc mọi file. Lỗi parse không ném exception mà trả về dạng Issue."""
    root = root or PROJECT_ROOT
    reg = Registry(root=root)
    issues: list[Issue] = []

    def parse(model, path: Path, where: str):
        try:
            return model.model_validate(_read_yaml(path))
        except ValidationError as e:
            issues.append(Issue("error", "PARSE", where, _fmt(e)))
        except (yaml.YAMLError, OSError) as e:
            issues.append(Issue("error", "PARSE", where, str(e)))
        return None

    tools_path = root / "config" / "tools.yaml"
    reg.tools = parse(ToolRegistry, tools_path, "config/tools.yaml") if tools_path.exists() else None
    if reg.tools is None and not tools_path.exists():
        issues.append(Issue("error", "MISSING", "config/tools.yaml", "thiếu file đăng ký tool"))

    status_path = root / "workflows" / "statuses.yaml"
    if status_path.exists():
        reg.statuses = parse(StatusSpec, status_path, "workflows/statuses.yaml")
    else:
        issues.append(Issue("error", "MISSING", "workflows/statuses.yaml", "thiếu file trạng thái"))

    for skill_dir in sorted((root / "skills").glob("*/")):
        spec_path = skill_dir / "skill.yaml"
        where = f"skills/{skill_dir.name}"
        if not spec_path.exists():
            issues.append(Issue("error", "MISSING", where, "thiếu skill.yaml"))
            continue
        spec = parse(SkillSpec, spec_path, where)
        if spec is None:
            continue
        if spec.id in reg.skills:
            issues.append(Issue("error", "DUP", where, f"skill id {spec.id} bị trùng"))
            continue
        reg.skills[spec.id] = spec
        reg.skill_dirs[spec.id] = skill_dir.name
        doc = skill_dir / "SKILL.md"
        reg.skill_docs[spec.id] = doc.read_text(encoding="utf-8") if doc.exists() else ""

    for path in sorted((root / "agents").glob("*.yaml")):
        spec = parse(AgentSpec, path, f"agents/{path.name}")
        if spec is not None:
            if spec.id in reg.agents:
                issues.append(Issue("error", "DUP", f"agents/{path.name}", f"agent id {spec.id} bị trùng"))
            reg.agents[spec.id] = spec

    for path in sorted((root / "workflows").glob("*.yaml")):
        if path.name == "statuses.yaml":
            continue
        spec = parse(WorkflowSpec, path, f"workflows/{path.name}")
        if spec is not None:
            reg.workflows[spec.id] = spec

    return reg, issues
