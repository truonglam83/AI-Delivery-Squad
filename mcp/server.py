"""MCP server của AI Delivery Squad.

Chạy:  python mcp/server.py --agent dev --worktree /đường/dẫn/worktree
Agent chỉ thấy và chỉ gọi được tool có trong `tools_allowed` của agents/<agent>.yaml.
Xem mcp/README.md để hiểu từng phần.
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.append(str(ROOT))  # để import src/...; append (không insert) để thư viện `mcp` thật được ưu tiên

from mcp.server.mcpserver import MCPServer  # noqa: E402
from mcp.server.mcpserver.exceptions import ToolError as McpToolError  # noqa: E402

from src.mcp_gateway import Gateway, PermissionDenied, Policy, ToolBox, ToolError, mcp_name  # noqa: E402
from src.mcp_gateway.audit import AuditLog  # noqa: E402
from src.kit.repo_map import RepoMapCache  # noqa: E402
from src.kg.query import KnowledgeGraph  # noqa: E402
from src.mcp_gateway.resources import ResourceStore  # noqa: E402


def build_server(agent: str, worktree: Path, docs_dir: Path | None = None, github=None,
                 test_command: str = "python -m pytest -q", audit_path: Path | None = None,
                 root: Path = ROOT, kg: KnowledgeGraph | None = None) -> MCPServer:
    policy = Policy.for_agent(agent, root)
    gateway = Gateway(policy, ToolBox(worktree, docs_dir, github, test_command), AuditLog(audit_path))
    store = ResourceStore(root)

    class _Gate:
        """Đổi lỗi của gateway thành lỗi MCP để agent đọc được lý do."""
        def call(self, tool_id: str, **args):
            try:
                return gateway.call(tool_id, **args)
            except (ToolError, PermissionDenied) as e:
                raise McpToolError(str(e)) from e
    gate = _Gate()
    server = MCPServer(
        name="ai-delivery-squad",
        instructions=(f"Bạn đang chạy với vai trò agent '{agent}'. Rule, knowledge và hướng dẫn skill của bước này "
                      "đã nằm trong prompt, đừng đọc lại; chỉ dùng squad_doc cho tài liệu chưa có trong prompt. "
                      "Cần biết repo có gì thì gọi repo_map một lần thay vì liệt kê từng thư mục. "
                      "Cần tra tài liệu, yêu cầu, task, API thì hỏi kg_search rồi kg_read đúng đoạn, đừng đọc cả file. "
                      "Chỉ dùng tool được liệt kê."),
    )

    # ---------------------------------------------------------------- resources (chỉ đọc)
    @server.resource("squad://index", name="index", description="Danh sách mọi resource có thể đọc")
    def index() -> str:
        return store.index()

    for kind in store.KINDS:
        def make(kind: str):
            def read(name: str) -> str:
                return store.read(kind, name)
            read.__name__ = f"read_{kind}"
            return read
        server.resource(f"squad://{kind}/{{name}}", name=kind, description=store.KINDS[kind][2])(make(kind))

    # ---------------------------------------------------------------- tool đọc tài liệu, agent nào cũng có
    # Engine tắt tool có sẵn của SDK, nên agent cần một tool để đọc resource squad://...
    @server.tool(name="squad_doc")
    def squad_doc(kind: str, name: str = "") -> str:
        """Đọc tài liệu dự án. kind: rules | knowledge | skills | agents | workflows | index.
        Để trống name (hoặc kind=index) để xem danh sách."""
        if kind == "index":
            return store.index()
        if kind not in store.KINDS:
            raise McpToolError(f"kind phải là index hoặc một trong: {', '.join(store.KINDS)}")
        if not name:
            return "\n".join(store.names(kind))
        try:
            return store.read(kind, name)
        except ValueError as e:
            raise McpToolError(str(e)) from e

    # ---------------------------------------------------------------- bản đồ repo dùng chung, agent nào cũng có
    # Tính một lần mỗi commit (src/kit/repo_map.py), các agent và task sau đọc lại từ cache.
    maps = RepoMapCache(root / ".runs" / "cache" / "repo_map")

    @server.tool(name="repo_map")
    def repo_map() -> str:
        """Bản đồ worktree: cây file, số dòng, class/hàm chính, lệnh test. Gọi trước khi đọc từng file."""
        return maps.get(worktree)

    # ---------------------------------------------------------------- knowledge graph, agent nào cũng có (chỉ đọc)
    # Docs, registry, code, artifact (REQ/US/AC/TASK/TC/BUG) đã index vào SQLite (src/kg). Agent lấy vài node
    # thay vì đọc cả file. Lần đầu chưa có dữ liệu thì tự index worktree (chỉ parse, không gọi LLM).
    graph = kg or KnowledgeGraph()
    built = {"done": False}

    def g() -> KnowledgeGraph:
        if not built["done"]:
            graph.ensure_built(worktree)
            built["done"] = True
        return graph

    @server.tool(name="kg_search")
    def kg_search(query: str, kind: str = "", limit: int = 8) -> str:
        """Tìm trong knowledge graph dự án theo từ khoá (có dấu hay không dấu đều được). Trả id, loại, tóm tắt,
        file:dòng. kind lọc loại node: section, doc, skill, agent, rule, tool, contract, workflow, step, code,
        class, function, requirement, story, acceptance, business_rule, task, test_case, bug, api, entity."""
        return g().search(query, kind, max(1, min(limit, 20)))

    @server.tool(name="kg_explain")
    def kg_explain(node: str) -> str:
        """Một node và mọi quan hệ ra/vào của nó (implements, depends_on, covers, uses_tool, mentions...).
        node: id (vd task:TASK-002, skill:analyze-scope) hoặc tên."""
        return g().explain(node)

    @server.tool(name="kg_read")
    def kg_read(node: str) -> str:
        """Đọc đúng đoạn gốc của một node (section tài liệu, hàm, artifact), không phải cả file."""
        return g().read(node)

    @server.tool(name="kg_impact")
    def kg_impact(node: str, depth: int = 3) -> str:
        """Những gì bị ảnh hưởng nếu node này đổi (story, task, test case, API, tài liệu nhắc tới nó)."""
        return g().impact(node, max(1, min(depth, 5)))

    @server.tool(name="kg_path")
    def kg_path(a: str, b: str) -> str:
        """Đường quan hệ ngắn nhất giữa hai node, vd từ BUG-001 tới REQ-001."""
        return g().path(a, b)

    # ---------------------------------------------------------------- tools (chỉ những tool agent được phép)
    def docs_read(path: str) -> str:
        """Đọc tài liệu đầu vào (docx, xlsx, md, txt) và trả về Markdown."""
        return gate.call("docs.read", path=path)

    def repo_read(path: str = ".") -> str:
        """Đọc một file, hoặc liệt kê thư mục, trong worktree của task."""
        return gate.call("repo.read", path=path)

    def repo_write(path: str, content: str) -> str:
        """Tạo hoặc ghi đè một file trong worktree của task."""
        return gate.call("repo.write", path=path, content=content)

    def repo_run_tests() -> dict:
        """Chạy lệnh test của project trong worktree, trả về exit code và output."""
        return gate.call("repo.run_tests")

    def app_run() -> str:
        """Khởi động app để tester kiểm tra (chưa làm)."""
        return gate.call("app.run")

    def git_commit(message: str) -> dict:
        """Commit mọi thay đổi trong worktree (Conventional Commits)."""
        return gate.call("git.commit", message=message)

    def git_push() -> dict:
        """Push nhánh hiện tại lên origin. Không push được main/develop."""
        return gate.call("git.push")

    def github_read_issue(number: int) -> dict:
        """Đọc issue kèm label, assignee và comment."""
        return gate.call("github.read_issue", number=number)

    def github_create_issue(title: str, body: str, labels: list[str] | None = None) -> dict:
        """Tạo issue mới (task hoặc bug)."""
        return gate.call("github.create_issue", title=title, body=body, labels=labels)

    def github_update_labels(number: int, labels: list[str]) -> str:
        """Thay toàn bộ label của issue."""
        return gate.call("github.update_labels", number=number, labels=labels)

    def github_assign(number: int, logins: list[str]) -> str:
        """Gán assignee cho issue hoặc PR."""
        return gate.call("github.assign", number=number, logins=logins)

    def github_comment(number: int, body: str) -> dict:
        """Viết comment lên issue hoặc PR."""
        return gate.call("github.comment", number=number, body=body)

    def github_read_pr(number: int) -> dict:
        """Đọc PR: file đổi kèm diff, review."""
        return gate.call("github.read_pr", number=number)

    def github_open_pr(head_branch: str, title: str, body: str) -> dict:
        """Mở PR vào develop (nếu đã có PR mở cho nhánh này thì trả PR đó)."""
        return gate.call("github.open_pr", head_branch=head_branch, title=title, body=body)

    def github_merge_pr(number: int) -> dict:
        """Merge PR đã được duyệt (squash)."""
        return gate.call("github.merge_pr", number=number)

    def github_close_issue(number: int, comment: str) -> str:
        """Đóng issue kèm comment."""
        return gate.call("github.close_issue", number=number, comment=comment)

    fns = {f.__name__: f for f in (
        docs_read, repo_read, repo_write, repo_run_tests, app_run, git_commit, git_push, github_read_issue,
        github_create_issue, github_update_labels, github_assign, github_comment, github_read_pr,
        github_open_pr, github_merge_pr, github_close_issue)}
    for tool_id in sorted(policy.allowed):
        fn = fns.get(mcp_name(tool_id))
        if fn is not None:
            server.add_tool(fn, name=mcp_name(tool_id))
    return server


def main() -> None:
    ap = argparse.ArgumentParser(description="MCP server của AI Delivery Squad")
    ap.add_argument("--agent", default=os.getenv("SQUAD_AGENT", "dev"), help="id agent trong agents/*.yaml")
    ap.add_argument("--worktree", default=os.getenv("SQUAD_WORKTREE", "."), help="thư mục code của task")
    ap.add_argument("--docs", default=os.getenv("SQUAD_DOCS_DIR"), help="thư mục tài liệu đầu vào")
    ap.add_argument("--test-command", default=os.getenv("SQUAD_TEST_COMMAND", "python -m pytest -q"))
    ap.add_argument("--audit", default=os.getenv("SQUAD_AUDIT_LOG", str(ROOT / "logs" / "mcp_audit.jsonl")))
    a = ap.parse_args()

    github = None
    if os.getenv("GITHUB_TOKEN") and os.getenv("GITHUB_REPO"):
        from src.mcp_gateway.github_rest import GitHubRestClient
        github = GitHubRestClient(os.environ["GITHUB_REPO"], os.environ["GITHUB_TOKEN"])

    build_server(a.agent, Path(a.worktree), Path(a.docs) if a.docs else None, github,
                 a.test_command, Path(a.audit)).run("stdio")


if __name__ == "__main__":
    main()
