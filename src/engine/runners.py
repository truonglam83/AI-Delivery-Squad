"""Người chạy skill: nhận (agent, skill, inputs) và trả đầu ra theo contract.

Bước 1 chỉ có FakeSkillRunner (trả đầu ra mẫu trong SKILL.md, không gọi LLM).
Bước 2 sẽ thêm runner gọi Claude API / Agent SDK với cùng giao diện.
"""

from __future__ import annotations

from typing import Protocol

from pydantic import BaseModel

from src.engine.samples import sample_output
from src.registry.specs import AgentSpec, SkillSpec


class SkillRunner(Protocol):
    name: str

    def run(self, agent: AgentSpec, skill: SkillSpec, inputs: dict[str, BaseModel], feedback: list[str] | None = None) -> BaseModel: ...


class FakeSkillRunner:
    """Agent giả: luôn trả đầu ra mẫu của skill. Có thể ghi đè từng skill để thử nhánh khác."""

    name = "fake"

    def __init__(self, overrides: dict | None = None):
        # overrides: skill_id → hàm nhận dict đầu ra mẫu, trả dict mới (ví dụ HAPPY_PATH)
        self.overrides = overrides or {}

    def run(self, agent: AgentSpec, skill: SkillSpec, inputs: dict[str, BaseModel], feedback: list[str] | None = None) -> BaseModel:
        out = sample_output(skill.id, skill.output.contract)
        # Mẫu viết cho một task cụ thể: đổi task_id cho khớp task đang chạy để check không báo sai
        task = inputs.get("task")
        if task is not None and "task_id" in type(out).model_fields:
            out = out.model_copy(update={"task_id": task.id})
        patch = self.overrides.get(skill.id)
        if patch:
            out = type(out).model_validate(patch(out.model_dump(mode="json")))
        return out



def _debate_agree(d: dict) -> dict:
    last = {**d["rounds"][-1], "consensus": True, "objections": [o for o in d["rounds"][-1].get("objections", []) if o.get("severity") != "blocker"]}
    return {**d, "rounds": d["rounds"][:-1] + [last]}


def _review_pass(d: dict) -> dict:
    from src.contracts.artifacts import REVIEW_CRITERIA_MAX

    return {**d, "status": "PASSED", "scores": dict(REVIEW_CRITERIA_MAX), "score": sum(REVIEW_CRITERIA_MAX.values()),
            "findings": [f for f in d.get("findings", []) if f.get("severity") != "blocker"]}


def _tests_pass(d: dict) -> dict:
    ex = [{**e, "result": "pass"} for e in d["executions"]]
    return {**d, "executions": ex, "verdict": "pass", "bug_drafts": []}


# Đường "suôn sẻ": PM và BA đồng thuận ngay, AI review đạt, test pass hết, để demo đi tới Done.
HAPPY_PATH = {"critique-requirements": _debate_agree, "review-pull-request": _review_pass, "execute-tests": _tests_pass}


class WorkerRunner:
    """Chạy skill deterministic bằng code Python khai trong `implementation` (ingest, GitHub, chia việc...)."""

    name = "worker"

    def __init__(self, ctx):
        self.ctx = ctx

    def run(self, agent, skill, inputs, feedback=None):
        import importlib

        if not skill.implementation:
            raise RuntimeError(f"{skill.id} không có implementation")
        mod, fn = skill.implementation.split(":")
        return getattr(importlib.import_module(mod), fn)(inputs, self.ctx)


class MixedRunner:
    """Skill llm đi một runner (Claude thật hoặc giả), skill deterministic đi runner khác (worker thật hoặc mẫu)."""

    retries_help = True

    def __init__(self, llm, fallback=None, name: str | None = None):
        self.llm, self.fallback = llm, fallback or FakeSkillRunner()
        self.name = name or f"{llm.name}+{getattr(self.fallback, 'name', 'fake')}"
        self.retries_help = getattr(llm, "retries_help", False)
        self.last_usage = None

    def run(self, agent, skill, inputs, feedback=None):
        if skill.kind == "llm":
            out = self.llm.run(agent, skill, inputs, feedback)
            self.last_usage = getattr(self.llm, "last_usage", None)
            return out
        self.last_usage = None
        return self.fallback.run(agent, skill, inputs, feedback)
