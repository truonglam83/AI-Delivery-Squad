"""Lớp MCP: chặn quyền theo agent, chặn đường dẫn, ghi log, resource, và server thật qua stdio."""

import asyncio
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from src.mcp_gateway import Gateway, PermissionDenied, Policy, ToolBox, ToolError, mcp_name
from src.mcp_gateway.audit import AuditLog
from src.mcp_gateway.github_rest import GitHubRestClient
from src.mcp_gateway.resources import ResourceStore

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture()
def repo(tmp_path):
    wt = tmp_path / "wt"
    wt.mkdir()
    subprocess.run(["git", "init", "-q", "-b", "feature/T1-demo"], cwd=wt, check=True)
    subprocess.run(["git", "config", "user.email", "a@b.c"], cwd=wt, check=True)
    subprocess.run(["git", "config", "user.name", "a"], cwd=wt, check=True)
    (wt / "a.txt").write_text("xin chào", encoding="utf-8")
    return wt


def gateway(agent, wt, tmp_path, github=None):
    log = tmp_path / "audit.jsonl"
    return Gateway(Policy.for_agent(agent, ROOT), ToolBox(wt, github=github), AuditLog(log)), log


def test_policy_follows_agent_yaml():
    assert Policy.for_agent("dev", ROOT).allowed == {"repo.read", "repo.write", "repo.run_tests", "git.commit", "git.push"}
    assert Policy.for_agent("reviewer", ROOT).allowed == {"github.read_pr", "repo.read"}


def test_read_only_agent_never_gets_write_tools(tmp_path):
    agents = tmp_path / "agents"
    import shutil
    for d in ["agents", "config", "skills", "workflows"]:
        shutil.copytree(ROOT / d, tmp_path / d)
    p = agents / "reviewer.yaml"
    p.write_text(p.read_text(encoding="utf-8").replace("[github.read_pr, repo.read]",
                                                       "[github.read_pr, repo.read, repo.write]"), encoding="utf-8")
    assert "repo.write" not in Policy.for_agent("reviewer", tmp_path).allowed


def test_unknown_agent():
    with pytest.raises(ValueError, match="Agent hợp lệ"):
        Policy.for_agent("hacker", ROOT)


def test_denied_tool_is_logged(repo, tmp_path):
    gw, log = gateway("dev", repo, tmp_path)
    with pytest.raises(PermissionDenied):
        gw.call("github.merge_pr", number=1)
    entry = json.loads(log.read_text(encoding="utf-8").splitlines()[-1])
    assert entry["result"] == "denied" and entry["tool"] == "github.merge_pr" and entry["agent"] == "dev"


def test_dev_read_write_commit(repo, tmp_path):
    gw, log = gateway("dev", repo, tmp_path)
    assert gw.call("repo.read", path="a.txt") == "xin chào"
    gw.call("repo.write", path="src/b.py", content="x = 1\n")
    out = gw.call("git.commit", message="feat: thêm b")
    assert out["branch"] == "feature/T1-demo" and len(out["sha"]) == 40
    lines = [json.loads(x) for x in log.read_text(encoding="utf-8").splitlines()]
    assert lines[1]["args"]["content"] == "<6 ký tự>"  # không ghi nội dung file vào log


@pytest.mark.parametrize("path", ["../x", "/etc/passwd", ".git/config"])
def test_path_escape_blocked(repo, tmp_path, path):
    gw, _ = gateway("dev", repo, tmp_path)
    with pytest.raises(ToolError):
        gw.call("repo.read", path=path)


def test_push_to_protected_branch_blocked(repo, tmp_path):
    subprocess.run(["git", "checkout", "-q", "-b", "develop"], cwd=repo, check=True)
    gw, _ = gateway("dev", repo, tmp_path)
    with pytest.raises(ToolError, match="không được push"):
        gw.call("git.push")


def test_run_tests_reports_exit_code(repo, tmp_path):
    box = ToolBox(repo, test_command=f"{sys.executable} -c \"import sys; print('ok'); sys.exit(1)\"")
    out = box.run("repo.run_tests")
    assert out["exit_code"] == 1 and out["passed"] is False and "ok" in out["output"]


def test_github_tools_use_client(repo, tmp_path):
    calls = []

    def fake(method, path, body):
        calls.append((method, path, body))
        return {"number": 7, "html_url": "https://x/7", "sha": "abc"}

    gh = GitHubRestClient("acme/app", transport=fake)
    gw, _ = gateway("github_sync", repo, tmp_path, github=gh)
    assert gw.call("github.merge_pr", number=7) == {"sha": "abc"}
    assert calls[-1] == ("PUT", "/repos/acme/app/pulls/7/merge", {"merge_method": "squash"})


def test_resources():
    store = ResourceStore(ROOT)
    assert "coding_standards" in store.names("rules")
    assert "implement-task" in store.names("skills")
    assert store.read("agents", "dev").startswith("id: dev")
    with pytest.raises(ValueError):
        store.read("rules", "../README")


def test_mcp_name():
    assert mcp_name("github.read_pr") == "github_read_pr"


def test_server_over_stdio(repo, tmp_path):
    """Chạy mcp/server.py thật như Claude Code chạy, rồi gọi qua giao thức MCP."""
    mcp = pytest.importorskip("mcp")
    from mcp.client.stdio import StdioServerParameters

    (repo / "NOTES.md").write_text("# Ghi chú\n\n## Quy trình bàn giao\n\nBàn giao qua PR vào develop.\n", encoding="utf-8")

    async def run():
        params = StdioServerParameters(command=sys.executable, args=[
            str(ROOT / "mcp" / "server.py"), "--agent", "dev", "--worktree", str(repo),
            "--audit", str(tmp_path / "audit.jsonl")],
            env={**os.environ, "SQUAD_KG_DB": str(tmp_path / "kg.sqlite"), "SQUAD_KG_PROJECT": "t"})
        async with mcp.Client(params) as c:
            names = {t.name for t in (await c.list_tools()).tools}
            assert names == {"squad_doc", "repo_map", "kg_search", "kg_explain", "kg_read", "kg_impact", "kg_path",
                             "repo_read", "repo_write", "repo_run_tests", "git_commit", "git_push"}
            kg = await c.call_tool("kg_search", {"query": "quy trinh ban giao"})
            assert "sec:NOTES.md#L3" in kg.content[0].text  # tự index worktree lần đầu, tìm không dấu vẫn ra
            rule = await c.read_resource("squad://rules/coding_standards")
            assert rule.contents[0].text.startswith("#")
            ok = await c.call_tool("repo_read", {"path": "a.txt"})
            assert ok.content[0].text == "xin chào"
            bad = await c.call_tool("repo_read", {"path": "../x"})
            assert bad.is_error and "nằm ngoài" in bad.content[0].text

    asyncio.run(run())
