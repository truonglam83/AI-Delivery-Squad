"""Cửa duy nhất agent đi qua: kiểm quyền -> chạy tool -> ghi log."""

from __future__ import annotations

from typing import Any

from src.mcp_gateway.audit import AuditLog
from src.mcp_gateway.policy import Policy
from src.mcp_gateway.toolbox import ToolBox, ToolError


class PermissionDenied(Exception):
    pass


# Không ghi nội dung file vào log, chỉ ghi độ dài, để log không phình to.
_BIG_ARGS = {"content", "body"}


def _loggable(args: dict[str, Any]) -> dict[str, Any]:
    return {k: (f"<{len(v)} ký tự>" if k in _BIG_ARGS and isinstance(v, str) else v) for k, v in args.items()}


class Gateway:
    def __init__(self, policy: Policy, toolbox: ToolBox, audit: AuditLog | None = None):
        self.policy, self.toolbox, self.audit = policy, toolbox, audit or AuditLog(None)

    def call(self, tool_id: str, **args: Any) -> Any:
        effect = self.policy.effects.get(tool_id, "?")
        base = {"agent": self.policy.agent_id, "tool": tool_id, "effect": effect, "args": _loggable(args)}
        reason = self.policy.check(tool_id)
        if reason:
            self.audit.write(**base, result="denied", error=reason)
            raise PermissionDenied(reason)
        try:
            out = self.toolbox.run(tool_id, **args)
        except ToolError as e:
            self.audit.write(**base, result="error", error=str(e))
            raise
        self.audit.write(**base, result="ok")
        return out


__all__ = ["Gateway", "PermissionDenied", "ToolError"]
