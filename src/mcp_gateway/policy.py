"""Quyền dùng tool của từng agent, đọc từ config/tools.yaml và agents/*.yaml."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from src.registry.loader import load_registry


def mcp_name(tool_id: str) -> str:
    """`repo.read` -> `repo_read`. Claude API không cho dấu chấm trong tên tool."""
    return tool_id.replace(".", "_")


@dataclass(frozen=True)
class Policy:
    agent_id: str
    agent_access: str               # "read" | "write"
    effects: dict[str, str]         # tool_id -> "read" | "write" (toàn bộ tools.yaml)
    allowed: frozenset[str]         # tool_id agent này được gọi

    @classmethod
    def for_agent(cls, agent_id: str, root: Path | None = None) -> "Policy":
        reg, _ = load_registry(root)
        if reg.tools is None:
            raise ValueError("Không đọc được config/tools.yaml")
        agent = reg.agents.get(agent_id)
        if agent is None:
            known = ", ".join(sorted(reg.agents))
            raise ValueError(f"Không có agent '{agent_id}'. Agent hợp lệ: {known}")
        effects = {t.id: t.effect for t in reg.tools.tools}
        allowed = {t for t in agent.tools_allowed if t in effects}
        if agent.access == "read":  # agent chỉ đọc thì không bao giờ được tool ghi
            allowed = {t for t in allowed if effects[t] == "read"}
        return cls(agent_id, agent.access, effects, frozenset(allowed))

    def check(self, tool_id: str) -> str | None:
        """Trả lý do từ chối, hoặc None nếu được phép."""
        if tool_id not in self.effects:
            return f"tool '{tool_id}' không có trong config/tools.yaml"
        if tool_id not in self.allowed:
            return f"agent '{self.agent_id}' không có quyền dùng '{tool_id}' (xem tools_allowed trong agents/{self.agent_id}.yaml)"
        return None
