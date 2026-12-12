"""Dựng system prompt cho một lần chạy skill từ khai báo (agent + skill + rules + contract)."""

from __future__ import annotations

import json

from src.contracts.artifacts import CONTRACTS
from src.registry.loader import Registry


def build_prompt(reg: Registry, agent_id: str, skill_id: str) -> str:
    agent, skill = reg.agents[agent_id], reg.skills[skill_id]
    if skill_id not in agent.skills:
        raise ValueError(f"agent {agent_id} không có skill {skill_id}")
    if skill.kind != "llm":
        raise ValueError(f"skill {skill_id} là deterministic, không cần prompt")
    out = [
        f"# Vai trò\nBạn là {agent.name}. {agent.persona}",
        f"# Skill: {skill.name} (v{skill.version})\n{skill.description}",
        reg.skill_docs[skill_id].strip(),
        "# Input bạn nhận\n" + "\n".join(
            f"- `{i.name}` ({i.contract}{'' if i.required else ', tuỳ chọn'}): {i.description}" for i in skill.inputs),
        "# Tool được phép\n" + ("\n".join(f"- {t}" for t in skill.tools) or "- (không có tool, chỉ suy luận trên input)"),
    ]
    for r in skill.rules:
        out.append(f"# Quy chuẩn: {r}\n" + (reg.root / "rules" / f"{r}.md").read_text(encoding="utf-8").strip())
    for k in skill.knowledge:
        out.append(f"# Tri thức: {k}\n" + (reg.root / "knowledge" / f"{k}.md").read_text(encoding="utf-8").strip())
    out.append("# Checklist bắt buộc (output sẽ bị kiểm lại sau khi bạn trả)\n" + "\n".join(
        f"- [{c.severity.upper()}] {c.id}: {c.description}"
        + (" — phải ghi bằng chứng trong phần tự đánh giá" if c.method == "llm" else "")
        for c in skill.checks))
    out.append("# Điều kiện xong\n" + "\n".join(f"- {d}" for d in skill.definition_of_done))
    schema = CONTRACTS[skill.output.contract].model_json_schema()
    out.append(
        "# Định dạng trả về\nChỉ trả về đúng một object JSON khớp schema dưới đây, không thêm field.\n"
        f"```json\n{json.dumps(schema, ensure_ascii=False, indent=1)}\n```")
    return "\n\n".join(out)
