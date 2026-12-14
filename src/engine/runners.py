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
        if task is not None and "ac_evidence" in type(out).model_fields and out.ac_evidence:
            # Mẫu chỉ ghi bằng chứng cho AC của task mẫu: phủ cho mọi AC của task đang chạy
            first = next(iter(out.ac_evidence.values()))
            out = out.model_copy(update={"ac_evidence": {a: out.ac_evidence.get(a, first) for a in task.ac_ids}})
        if "branch" in type(out).model_fields and inputs.get("bugs") is not None:
            # Vòng sửa bug sau khi task đã merge: agent thật tách branch mới (SK-IMPL-07), agent giả cũng vậy
            from src.workers.github_ops import merged_branch, open_bugs

            bugs = open_bugs(inputs["bugs"])
            if merged_branch(inputs) and bugs:
                out = out.model_copy(update={"branch": f"bug/{bugs[0].bug_id}-fix", "fixed_bugs": [b.number for b in bugs],
                                            "root_causes": {b.number: "Sai điều kiện biên khi tính" for b in bugs}})
        patch = self.overrides.get(skill.id)
        if patch:
            out = type(out).model_validate(patch(out.model_dump(mode="json")))
        ctx = inputs.get("context")
        if ctx is not None and type(ctx).__name__ == "DebateContext":
            out = _fit_debate(out, ctx)
        return out


def _fit_debate(out: BaseModel, ctx) -> BaseModel:
    """Mẫu viết cho vòng 1: đánh số lại điểm theo vòng đang chạy và cho trọng tài chỉ giữ điểm có người nêu."""
    from src.contracts.artifacts import DebateJudgement, DebateTurn

    if isinstance(out, DebateTurn):
        taken = {p.id for sp in ctx.current for p in sp.turn.points}
        pts, k = [], 0
        for p in out.points:
            k += 1
            while f"P{ctx.round}-{k:02d}" in taken:
                k += 1
            pts.append(p.model_copy(update={"id": f"P{ctx.round}-{k:02d}"}))
        note = out.note
        if ctx.current and pts:
            # Người nói sau không lặp lại điểm đã có
            pts, note = [], "Không có điểm mới ngoài ý kiến của người nói trước."
        stance = out.stance if (pts or out.rebuttals or out.stance == "agree") else "agree"
        return DebateTurn(stance=stance, points=pts, resolved=[], rebuttals=[], note=note)
    if isinstance(out, DebateJudgement):
        raised = [p for sp in ctx.current for p in sp.turn.points]
        blockers = [p for p in raised if p.severity == "blocker"]
        data = out.model_dump(mode="json")
        data["invite"] = [a for a in out.invite if a in ctx.reserve]
        if out.outcome == "consensus":
            data["unresolved"] = [p.model_dump(mode="json") for p in raised if p.severity != "blocker"]
        elif blockers:
            data["unresolved"] = [p.model_dump(mode="json") for p in blockers]
        elif out.outcome == "revise":
            data.update(outcome="consensus", unresolved=[])
        return DebateJudgement.model_validate(data)
    return out



def _critic_agree(d: dict) -> dict:
    return {**d, "stance": "agree", "points": [p for p in d.get("points", []) if p.get("severity") != "blocker"],
            "rebuttals": [], "note": d.get("note") or "Đồng ý với đề xuất."}


def _judge_consensus(d: dict) -> dict:
    return {**d, "outcome": "consensus", "recommendation": "approve", "confidence": 0.9, "risk": "low",
            "unresolved": [], "invite": [], "escalation_reason": "",
            "summary": "Hội đồng thống nhất: không còn điểm chặn, đi tiếp không cần người chốt."}


def _review_pass(d: dict) -> dict:
    from src.contracts.artifacts import REVIEW_CRITERIA_MAX

    return {**d, "status": "PASSED", "scores": dict(REVIEW_CRITERIA_MAX), "score": sum(REVIEW_CRITERIA_MAX.values()),
            "findings": [f for f in d.get("findings", []) if f.get("severity") != "blocker"]}


def _tests_pass(d: dict) -> dict:
    ex = [{**e, "result": "pass"} for e in d["executions"]]
    return {**d, "executions": ex, "verdict": "pass", "bug_drafts": []}


# Đường "suôn sẻ": mọi hội đồng debate đồng thuận ngay (không cần người chốt), AI review đạt, test pass hết, để demo đi tới Done.
HAPPY_PATH = {"debate-critique": _critic_agree, "debate-judge": _judge_consensus,
              "review-pull-request": _review_pass, "execute-tests": _tests_pass}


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
