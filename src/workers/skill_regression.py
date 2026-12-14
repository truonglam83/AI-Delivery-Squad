"""A10 run-skill-regression: chạy skill bản cũ và bản đề xuất trên cùng bộ ví dụ đã lưu, chấm bằng checks của skill.

Ví dụ lưu ở `skills/<id>/examples/*.json` dạng {"inputs": {tên input: dữ liệu contract}}.
Engine truyền `ctx.skill_runner(skill_id, version, inputs) -> output` để gọi LLM; worker chỉ so điểm.
"""

from __future__ import annotations

import importlib
import json
from pathlib import Path

from src.contracts.artifacts import CONTRACTS, RegressionResult, SkillPatch

ROOT = Path(__file__).resolve().parents[2]


def blocker_failures(skill, output, inputs: dict) -> int:
    """Số check blocker không đạt: schema (parse được contract) và script."""
    try:
        value = CONTRACTS[skill.output.contract].model_validate(output if isinstance(output, dict) else output.model_dump())
    except Exception:
        return sum(1 for c in skill.checks if c.severity == "blocker")  # không parse được thì coi như hỏng hết
    fails = 0
    for c in skill.checks:
        if c.severity != "blocker" or c.method != "script":
            continue
        mod, fn = c.script.split(":")
        try:
            fails += bool(getattr(importlib.import_module(mod), fn)(value, inputs))
        except Exception:
            fails += 1
    return fails


def _load_inputs(skill, raw: dict) -> dict:
    types = {i.name: i.contract for i in skill.inputs}
    return {k: CONTRACTS[types[k]].model_validate(v) for k, v in raw.items() if k in types}


def run(inputs: dict, ctx=None) -> RegressionResult:
    from src.registry.loader import load_registry

    patch: SkillPatch = inputs["patch"]
    runner = getattr(ctx, "skill_runner", None)
    if runner is None:
        raise RuntimeError("Cần ctx.skill_runner để chạy skill bản cũ và bản mới")
    reg, _ = load_registry(ROOT)
    skill = reg.skills[patch.skill_id]
    files = sorted((ROOT / "skills" / patch.skill_id / "examples").glob("*.json"))
    if not files:
        raise RuntimeError(f"Skill {patch.skill_id} chưa có ví dụ trong examples/, không chạy hồi quy được")
    better = same = 0
    worse: list[str] = []
    for f in files:
        ins = _load_inputs(skill, json.loads(f.read_text())["inputs"])
        old = blocker_failures(skill, runner(patch.skill_id, patch.from_version, ins), ins)
        new = blocker_failures(skill, runner(patch.skill_id, patch.to_version, ins), ins)
        if new < old:
            better += 1
        elif new == old:
            same += 1
        else:
            worse.append(f.stem)
    return RegressionResult(skill_id=patch.skill_id, from_version=patch.from_version, to_version=patch.to_version,
                            examples=len(files), better=better, same=same, worse=len(worse), worse_examples=worse)
