"""Runner Agent SDK (agent viết code qua MCP), kiểm bằng SDK giả: không gọi CLI, không tốn token."""

from types import SimpleNamespace as NS

import pytest

from src.engine.agent_sdk import AgentSdkRunner, RoutedLLM, Worktrees, needs_sdk
from src.engine.core import Engine
from src.engine.llm import SkillFailed
from src.engine.samples import sample_output


class ResultMessage(NS):
    pass


def fake_query(result):
    calls = []

    async def q(prompt, options):
        calls.append((prompt, options))
        yield NS(kind="assistant")
        yield result
    return q, calls


def opts_fn(agent_id, worktree, **kw):
    return {"mcp_servers": {"squad": {"type": "stdio", "command": "python", "args": ["mcp/server.py", "--agent", agent_id]}},
            "tools": [], "allowed_tools": [f"mcp__squad__repo_write"], "strict_mcp_config": True, "cwd": str(worktree)}


@pytest.fixture
def reg():
    return Engine(":memory:").reg


@pytest.fixture
def wt(tmp_path):
    cmds = []
    return Worktrees(tmp_path / "repo", tmp_path / "wt", git=lambda *a: cmds.append(a) or ""), cmds


def _inputs():
    return {"task": sample_output("breakdown-tasks", "TaskPlan").tasks[0],
            "solution": sample_output("propose-solution", "SolutionProposal")}


def test_routing_by_skill_tools(reg):
    assert needs_sdk(reg.skills["implement-task"]) and needs_sdk(reg.skills["write-tests"])
    assert not needs_sdk(reg.skills["analyze-scope"])  # chỉ docs.read: tài liệu đã có trong input
    assert not needs_sdk(reg.skills["consolidate-requirements"])


def test_sdk_runner_builds_mcp_only_options_and_parses_structured_output(reg, wt):
    worktrees, cmds = wt
    out = sample_output("implement-task", "ImplementationResult").model_dump(mode="json")
    q, calls = fake_query(ResultMessage(is_error=False, structured_output=out, total_cost_usd=0.42,
                                        usage={"input_tokens": 9000, "output_tokens": 3000}, result=""))
    r = AgentSdkRunner(reg, worktrees, options_fn=opts_fn, query_fn=q, options_cls=lambda **kw: kw)
    res = r.run(reg.agents["dev"], reg.skills["implement-task"], _inputs())
    assert type(res).__name__ == "ImplementationResult"
    prompt, o = calls[0]
    assert o["tools"] == [] and o["strict_mcp_config"] and o["model"] == "claude-sonnet-5-5"
    assert o["output_format"]["type"] == "json_schema" and o["max_budget_usd"] > 0
    assert o["cwd"].endswith("TASK-001") and "worktree" in prompt
    assert any(c[:4] == ("-C", str(worktrees.repo), "worktree", "add") for c in cmds)
    assert r.last_usage.cost_usd == 0.42 and r.last_usage.input_tokens == 9000


def test_sdk_error_and_wrong_contract_raise(reg, wt):
    worktrees, _ = wt
    for res in (ResultMessage(is_error=True, subtype="error_max_budget_usd", errors=["budget"], total_cost_usd=3.0, usage={}),
                ResultMessage(is_error=False, structured_output={"sai": 1}, total_cost_usd=0.1, usage={})):
        q, _ = fake_query(res)
        r = AgentSdkRunner(reg, worktrees, options_fn=opts_fn, query_fn=q, options_cls=lambda **kw: kw)
        with pytest.raises(SkillFailed):
            r.run(reg.agents["dev"], reg.skills["implement-task"], _inputs())
        assert r.last_usage.cost_usd > 0  # vẫn tính tiền đã tiêu


def test_without_repo_write_skills_fail_but_read_only_falls_back_to_api(reg):
    api = NS(run=lambda *a, **k: "api", last_usage=None)
    sdk = AgentSdkRunner(reg, None, options_fn=opts_fn, options_cls=lambda **kw: kw)
    routed = RoutedLLM(api, sdk)
    assert routed.run(reg.agents["tech_lead"], reg.skills["design-solution"], {}) == "api"
    with pytest.raises(SkillFailed, match="repo-dir"):
        routed.run(reg.agents["dev"], reg.skills["implement-task"], _inputs())


def test_workspace_github_env_reaches_mcp_server(reg, wt, tmp_path):
    """Chạy qua web: repo và token của workspace phải tới MCP server của agent (không lấy GITHUB_* môi trường)."""
    from src.mcp_gateway.connect import sdk_options

    worktrees, _ = wt
    out = sample_output("implement-task", "ImplementationResult").model_dump(mode="json")
    q, calls = fake_query(ResultMessage(is_error=False, structured_output=out, total_cost_usd=0.1, usage={}, result=""))
    r = AgentSdkRunner(reg, worktrees, options_fn=lambda a, w, **kw: sdk_options(a, w, **kw), query_fn=q,
                       options_cls=lambda **kw: kw, docs_dir=tmp_path / "docs",
                       github_env={"GITHUB_REPO": "acme/app", "GITHUB_TOKEN": "tok-ws"})
    r.run(reg.agents["dev"], reg.skills["implement-task"], _inputs())
    server = calls[0][1]["mcp_servers"]["squad"]
    assert server["env"]["GITHUB_REPO"] == "acme/app" and server["env"]["GITHUB_TOKEN"] == "tok-ws"
    assert "--docs" in server["args"]


def test_engine_passes_sdk_settings(tmp_path):
    eng = Engine(":memory:", repo_dir=tmp_path, docs_dir=tmp_path / "d", test_command="pytest -q",
                 github_env={"GITHUB_REPO": "a/b", "GITHUB_TOKEN": "t"}, sdk_options_cls=lambda **kw: kw)
    eng._ensure_runner("claude")
    sdk = eng.runners["claude"].llm.sdk
    assert sdk.github_env["GITHUB_REPO"] == "a/b" and sdk.test_command == "pytest -q" and sdk.docs_dir == tmp_path / "d"
