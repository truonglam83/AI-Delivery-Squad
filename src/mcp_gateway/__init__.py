"""Lõi của lớp MCP: chặn quyền theo agent, ghi log, và phần thực thi tool.

Không phụ thuộc thư viện `mcp`, nên test được độc lập. File `mcp/server.py` ở gốc repo
chỉ là lớp vỏ mỏng gắn lõi này vào MCP server.
"""

from src.mcp_gateway.gateway import Gateway, PermissionDenied, ToolError
from src.mcp_gateway.policy import Policy, mcp_name
from src.mcp_gateway.toolbox import ToolBox

__all__ = ["Gateway", "PermissionDenied", "Policy", "ToolBox", "ToolError", "mcp_name"]
