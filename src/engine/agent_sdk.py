"""Runner cho skill cần tool (đọc, sửa code, chạy test, chạy app): Claude Agent SDK, tool chỉ qua lớp MCP.

- Mỗi task có một git worktree riêng (nhánh task/<TASK-ID> tách từ develop) trong bản clone repo thật.
- Tùy chọn SDK lấy từ src/mcp_gateway/connect.py: tắt tool có sẵn của SDK, agent chỉ dùng tool MCP
  theo `tools_allowed` của agent đó (thread MCP sở hữu phần này).
- Kết quả cuối bắt buộc theo JSON schema của contract (output_format), engine kiểm lại bằng Pydantic.
- Chi phí lấy từ ResultMessage.total_cost_usd; mỗi lần gọi có trần riêng (max_budget_usd).
"""

from __future__ import annotations

import asyncio
import os
import subprocess
from pathlib import Path
from typing import Callable

from pydantic import BaseModel, ValidationError

from src.engine.llm import SkillFailed, Usage, load_model_config, render_inputs
from src.engine.samples import contract
from src.registry.loader import Registry
from src.registry.prompt import build_prompt

ROOT = Path(__file__).resolve().parents[2]
# Skill có tool ngoài docs.read thì chạy bằng Agent SDK (docs.read thừa: tài liệu đã nằm trong input)
SDK_TOOLS = {"repo.read", "repo.write", "repo.run_tests", "git.commit", "git.push", "app.run", "app.screenshot"}


def needs_sdk(skill) -> bool:
    return skill.kind == "llm" and bool(set(skill.tools) & SDK_TOOLS)


class Worktrees:
    """Bản clone repo thật ở `repo_dir`; mỗi task một worktree ở `<root>/<TASK-ID>` trên branch `task/<TASK-ID>`.

    Lần đầu mở task: tạo branch từ base và push lên GitHub ngay, nên người xem repo thấy branch
    khi task bắt đầu (tự chạy, hoặc dev bấm Run nếu bật manual_task_start). Branch đã có trên GitHub (chạy lại, máy khác) thì làm tiếp trên branch đó.
    """

    def __init__(self, repo_dir: Path | str, root: Path | str | None = None, base: str = "develop", git=None):
        self.repo = Path(repo_dir).resolve()
        self.root = Path(root or self.repo.parent / f"{self.repo.name}-worktrees").resolve()
        self.base = base
        self.git = git or (lambda *a: subprocess.run(["git", *a], check=True, capture_output=True, text=True).stdout)

    def for_task(self, task_id: str | None) -> Path:
        if not task_id:
            return self.repo  # bước của flow dự án: đọc code nhánh gốc
        path, branch = self.root / task_id, f"task/{task_id}"
        if not path.exists():
            self.root.mkdir(parents=True, exist_ok=True)
            self.git("-C", str(self.repo), "fetch", "origin", self.base)
            try:
                self.git("-C", str(self.repo), "fetch", "origin", f"{branch}:refs/remotes/origin/{branch}")
                remote = True
            except subprocess.CalledProcessError:
                remote = False
            start = f"origin/{branch}" if remote else f"origin/{self.base}"
            self.git("-C", str(self.repo), "worktree", "add", "-B", branch, str(path), start)
            if not remote:
                self.git("-C", str(path), "push", "-u", "origin", branch)
        else:
            # Worktree đã có: kéo branch trên GitHub về (bước sync-branch có thể vừa merge develop vào branch ở remote)
            try:
                self.git("-C", str(path), "fetch", "origin", branch)
                self.git("-C", str(path), "merge", "--ff-only", f"origin/{branch}")
            except subprocess.CalledProcessError:
                pass  # chưa có trên remote hoặc lệch: agent tự xử lý khi push bị từ chối
        return path


def _default_options_fn(agent_id: str, worktree: Path, **kw) -> dict:
    from src.mcp_gateway.connect import sdk_options

    return sdk_options(agent_id, worktree, **kw)


async def _default_query(prompt: str, options):
    from claude_agent_sdk import query

    async for m in query(prompt=prompt, options=options):
        yield m


class AgentSdkRunner:
    name = "agent-sdk"
    retries_help = True

    def __init__(self, reg: Registry, worktrees: Worktrees | None, cfg: dict | None = None,
                 options_fn: Callable[..., dict] = _default_options_fn, query_fn=_default_query,
                 options_cls=None, test_command: str | None = None, docs_dir: Path | None = None,
                 github_env: dict[str, str] | None = None):
        self.reg, self.worktrees = reg, worktrees
        self.cfg = cfg or load_model_config()
        self.options_fn, self.query_fn = options_fn, query_fn
        self.options_cls = options_cls
        self.test_command, self.docs_dir = test_command, docs_dir
        # GitHub của dự án đang chạy (repo, token) cho MCP server của agent; None = lấy GITHUB_* từ môi trường
        self.github_env = github_env
        # Knowledge graph của dự án đang chạy (SQUAD_KG_DB, SQUAD_KG_PROJECT), Engine đặt trước mỗi bước
        self.kg_env: dict[str, str] = {}
        self.repo_map_chars = int(self.cfg.get("repo_map_chars", 8000))  # 0 = không gửi bản đồ repo
        self.last_usage = Usage()

    def _options(self, agent, skill, worktree: Path):
        tier = self.cfg["tiers"][skill.model or agent.model]
        extra = {"env": {**os.environ, **(self.github_env or {}), **self.kg_env}} if self.github_env or self.kg_env else {}
        kw = dict(self.options_fn(agent.id, worktree, docs_dir=self.docs_dir, test_command=self.test_command,
                                  audit_log=ROOT / "logs" / "mcp_audit.jsonl", **extra))
        kw.update(system_prompt=build_prompt(self.reg, agent.id, skill.id), model=tier["model"], effort=tier["effort"],
                  max_budget_usd=self.cfg.get("sdk_max_budget_usd", 3.0), max_turns=self.cfg.get("sdk_max_turns", 60),
                  output_format={"type": "json_schema", "schema": contract(skill.output.contract).model_json_schema()},
                  permission_mode="dontAsk", setting_sources=[])
        if self.options_cls is None:
            from claude_agent_sdk import ClaudeAgentOptions

            self.options_cls = ClaudeAgentOptions
        return self.options_cls(**kw)

    def _repo_map(self, worktree: Path) -> str:
        """Bản đồ repo dùng chung (src/kit/repo_map.py), cache theo commit nên nhiều agent, nhiều bước chỉ tính một lần."""
        if not self.repo_map_chars:
            return ""
        from src.kit.repo_map import RepoMapCache

        try:
            return RepoMapCache(ROOT / ".runs" / "cache" / "repo_map", self.repo_map_chars).get(worktree)
        except OSError:
            return ""

    async def _run(self, prompt: str, options):
        result = None
        async for m in self.query_fn(prompt, options):
            if type(m).__name__ == "ResultMessage":
                result = m
        return result

    def run(self, agent, skill, inputs: dict, feedback: list[str] | None = None) -> BaseModel:
        if self.worktrees is None:
            raise SkillFailed(f"{skill.id} cần repo thật để làm việc: chạy engine với --repo-dir <bản clone repo>")
        task = inputs.get("task")
        worktree = self.worktrees.for_task(getattr(task, "id", None))
        prompt = render_inputs(inputs) + (
            f"\n\nBạn làm việc trong worktree `{worktree}` (nhánh task/{getattr(task, 'id', '')}), chỉ bằng các tool MCP được cấp. "
            "Xong việc thì trả kết quả cuối đúng schema đã cho.")
        repo_map = self._repo_map(worktree)
        if repo_map:
            prompt += ("\n\n" + repo_map + "\n\nBản đồ trên đã có sẵn (tool repo_map trả lại đúng nội dung này): "
                       "đọc thẳng file cần dùng bằng repo_read, đừng liệt kê lại từng thư mục.")
        if feedback:
            prompt += "\n\n# Lần trước bị check chặn, sửa các lỗi sau\n" + "\n".join(f"- {f}" for f in feedback)
        res = asyncio.run(self._run(prompt, self._options(agent, skill, worktree)))
        tier = self.cfg["tiers"][skill.model or agent.model]
        self.last_usage = Usage(model=tier["model"], calls=1, cost_usd=float(getattr(res, "total_cost_usd", 0) or 0))
        u = getattr(res, "usage", None) or {}
        self.last_usage.input_tokens = int(u.get("input_tokens", 0) or 0)
        self.last_usage.output_tokens = int(u.get("output_tokens", 0) or 0)
        self.last_usage.cache_read = int(u.get("cache_read_input_tokens", 0) or 0)
        if res is None or getattr(res, "is_error", False):
            raise SkillFailed(f"{skill.id}: Agent SDK lỗi ({getattr(res, 'subtype', 'không có kết quả')}): {getattr(res, 'errors', '')}")
        data = getattr(res, "structured_output", None)
        try:
            if data is None:
                from src.engine.llm import extract_json

                data = extract_json(getattr(res, "result", "") or "")
            return contract(skill.output.contract).model_validate(data)
        except (ValueError, ValidationError) as e:
            raise SkillFailed(f"{skill.id}: kết quả sai contract {skill.output.contract}: {str(e)[:300]}")


class RoutedLLM:
    """Chọn đường cho skill llm: có tool thao tác code thì Agent SDK, không thì Messages API."""

    retries_help = True

    def __init__(self, api_runner, sdk_runner):
        self.api, self.sdk = api_runner, sdk_runner
        self.name = "claude"
        self.last_usage = None

    def run(self, agent, skill, inputs, feedback=None):
        use_sdk = needs_sdk(skill)
        if use_sdk and self.sdk.worktrees is None and set(skill.tools) <= {"repo.read", "docs.read"}:
            use_sdk = False  # chưa có repo (dự án mới): bước chỉ đọc code thì suy luận trên input
        r = self.sdk if use_sdk else self.api
        try:
            return r.run(agent, skill, inputs, feedback)
        finally:
            self.last_usage = r.last_usage
