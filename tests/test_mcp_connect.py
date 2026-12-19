"""Cấu hình Agent SDK do connect.py sinh ra phải chạy được server thật và khớp quyền agent."""

import asyncio
import subprocess
from pathlib import Path

import pytest

from src.mcp_gateway.connect import sdk_options, sdk_tool_name

ROOT = Path(__file__).resolve().parent.parent


def test_dev_options(tmp_path):
    o = sdk_options("dev", tmp_path, env={"GITHUB_TOKEN": "t", "GITHUB_REPO": "a/b", "SECRET": "x"})
    assert o["tools"] == [] and o["strict_mcp_config"] is True and o["cwd"] == str(tmp_path.resolve())
    assert set(o["allowed_tools"]) == {sdk_tool_name(n) for n in [
        "squad_doc", "repo_map", "kg_search", "kg_explain", "kg_read", "kg_impact", "kg_path",
        "repo_read", "repo_write", "repo_run_tests", "git_commit", "git_push"]}
    srv = o["mcp_servers"]["squad"]
    assert srv["type"] == "stdio" and srv["args"][1:3] == ["--agent", "dev"]
    assert srv["env"] == {"GITHUB_TOKEN": "t", "GITHUB_REPO": "a/b"}  # không lộ biến môi trường khác


def test_read_only_agent_gets_no_write_tool(tmp_path):
    o = sdk_options("reviewer", tmp_path, env={})
    assert not any(t.endswith(("repo_write", "git_push", "git_commit", "merge_pr")) for t in o["allowed_tools"])


def test_unknown_agent_fails_fast(tmp_path):
    with pytest.raises(ValueError):
        sdk_options("khong-co", tmp_path, env={})


def test_config_starts_real_server(tmp_path):
    """Chạy đúng command/args/env mà SDK sẽ chạy, rồi gọi tool như agent."""
    mcp = pytest.importorskip("mcp")
    from mcp.client.stdio import StdioServerParameters

    wt = tmp_path / "wt"
    wt.mkdir()
    subprocess.run(["git", "init", "-q", "-b", "feature/x"], cwd=wt, check=True)
    (wt / "a.txt").write_text("hi", encoding="utf-8")
    o = sdk_options("dev", wt, audit_log=tmp_path / "audit.jsonl")
    srv = o["mcp_servers"]["squad"]

    async def run():
        async with mcp.Client(StdioServerParameters(command=srv["command"], args=srv["args"], env=srv["env"])) as c:
            names = {t.name for t in (await c.list_tools()).tools}
            assert {sdk_tool_name(n) for n in names} == set(o["allowed_tools"])
            doc = await c.call_tool("squad_doc", {"kind": "rules", "name": "coding_standards"})
            assert not doc.is_error and doc.content[0].text.startswith("#")
            listing = await c.call_tool("squad_doc", {"kind": "skills"})
            assert "implement-task" in listing.content[0].text
            bad = await c.call_tool("squad_doc", {"kind": "rules", "name": "../README"})
            assert bad.is_error
            ok = await c.call_tool("repo_read", {"path": "a.txt"})
            assert ok.content[0].text == "hi"

    asyncio.run(run())
    assert (tmp_path / "audit.jsonl").exists()
