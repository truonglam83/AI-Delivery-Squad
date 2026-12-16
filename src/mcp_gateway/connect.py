"""Cấu hình để engine cho một agent chạy bằng Claude Agent SDK, chỉ dùng tool qua MCP.

Dùng ở runner (bước 5, agent viết code A6/A7/A9):

    from claude_agent_sdk import ClaudeAgentOptions
    from src.mcp_gateway.connect import sdk_options

    opts = ClaudeAgentOptions(**sdk_options("dev", worktree), system_prompt=..., max_budget_usd=...)

Kết quả:
- `mcp_servers`: chạy `mcp/server.py --agent <id>` qua stdio, nên quyền lấy từ agents/<id>.yaml.
- `tools=[]`: tắt toàn bộ tool có sẵn của SDK (Bash, Edit, Write...), agent chỉ còn đường đi qua MCP.
- `allowed_tools`: các tool MCP agent được phép, tự chạy không cần hỏi.
- `strict_mcp_config=True`: bỏ qua .mcp.json và cấu hình MCP khác trên máy.

File này không import claude_agent_sdk để test được khi chưa cài SDK.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

from src.mcp_gateway.policy import Policy, mcp_name

ROOT = Path(__file__).resolve().parent.parent.parent
SERVER_NAME = "squad"
SERVER_SCRIPT = ROOT / "mcp" / "server.py"
# Tool đọc tài liệu dự án, agent nào cũng có (xem mcp/server.py).
DOC_TOOL = "squad_doc"
# Bản đồ repo dùng chung (src/kit/repo_map.py), chỉ đọc, agent nào cũng có.
MAP_TOOL = "repo_map"
# Knowledge graph dự án (src/kg), chỉ đọc, agent nào cũng có.
KG_TOOLS = ("kg_search", "kg_explain", "kg_read", "kg_impact", "kg_path")
_PASS_ENV = ("GITHUB_TOKEN", "GITHUB_REPO", "PATH", "HOME", "LANG", "SQUAD_KG_DB", "SQUAD_KG_PROJECT")


def sdk_tool_name(name: str, server: str = SERVER_NAME) -> str:
    """Tên tool như Agent SDK thấy: mcp__<server>__<tool>."""
    return f"mcp__{server}__{name}"


def sdk_options(agent_id: str, worktree: Path, *, docs_dir: Path | None = None, test_command: str | None = None,
                audit_log: Path | None = None, root: Path = ROOT, python: str = sys.executable,
                env: dict[str, str] | None = None) -> dict:
    policy = Policy.for_agent(agent_id, root)  # agent sai tên thì lỗi ngay, trước khi tốn token
    worktree = Path(worktree).resolve()
    args = [str(SERVER_SCRIPT), "--agent", agent_id, "--worktree", str(worktree)]
    if docs_dir:
        args += ["--docs", str(Path(docs_dir).resolve())]
    if test_command:
        args += ["--test-command", test_command]
    if audit_log:
        args += ["--audit", str(Path(audit_log).resolve())]
    src_env = os.environ if env is None else env
    server_env = {k: src_env[k] for k in _PASS_ENV if src_env.get(k)}
    allowed = [sdk_tool_name(DOC_TOOL), sdk_tool_name(MAP_TOOL)] + [sdk_tool_name(t) for t in KG_TOOLS] + [sdk_tool_name(mcp_name(t)) for t in sorted(policy.allowed)]
    return {
        "mcp_servers": {SERVER_NAME: {"type": "stdio", "command": python, "args": args, "env": server_env}},
        "tools": [],
        "allowed_tools": allowed,
        "strict_mcp_config": True,
        "cwd": str(worktree),
    }
