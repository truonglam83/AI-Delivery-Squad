"""Sinh docs/AGENTS_AND_SKILLS.md từ registry: mọi agent, skill và chỗ dùng trong workflow.

Chạy lại sau khi sửa YAML: `python -m src.registry catalog > docs/AGENTS_AND_SKILLS.md`.
"""

from __future__ import annotations

import re
from pathlib import Path

from src.registry.loader import Registry

ROOT = Path(__file__).resolve().parents[2]
CODE = {"pm": "A1", "ba": "A2", "tech_lead": "A3", "qa_designer": "A4", "solution": "A5", "test_writer": "A6",
        "dev": "A7", "reviewer": "A8", "qa_runner": "A9", "skill_coach": "A10", "ingestor": "W1", "github_sync": "W2",
        "assigner": "W3", "test_reporter": "W4", "skill_regression": "W5"}
MODEL = {"reasoning": "Suy luận (thiết kế)", "analysis": "Phân tích (PM, BA)", "light": "Nhẹ (soạn chữ)", "worker": "Thực thi", "verifier": "Verifier (khác họ)", "none": "Không dùng LLM"}


def _order(agent_id: str) -> tuple[int, int]:
    c = CODE.get(agent_id, "Z99")
    return (0 if c[0] == "A" else 1, int(c[1:]) if c[1:].isdigit() else 99)


def _section(md: str, title: str) -> str:
    m = re.search(rf"## {title}\n(.*?)(?=\n## |\Z)", md, re.S)
    return m.group(1).strip() if m else ""


def _usage(reg: Registry) -> dict[str, list[str]]:
    used: dict[str, list[str]] = {}
    for wf in reg.workflows.values():
        for n in wf.nodes:
            if n.type == "skill" and n.skill:
                used.setdefault(n.skill, []).append(f"`{wf.id}#{n.id}`")
            if n.assist:
                used.setdefault(n.assist.skill, []).append(f"`{wf.id}#{n.id}` (soạn review)")
    return used


def build_catalog(reg: Registry) -> str:
    used = _usage(reg)
    agents = sorted(reg.agents.values(), key=lambda a: _order(a.id))
    out = ["# Agent và skill", "",
           "File này sinh tự động từ `agents/`, `skills/`, `workflows/` bằng "
           "`python -m src.registry catalog > docs/AGENTS_AND_SKILLS.md`. Sửa YAML rồi chạy lại, không sửa tay.", "",
           f"Tổng: {len(reg.agents)} agent, {len(reg.skills)} skill, {len(reg.workflows)} workflow.", "",
           "## Bảng agent", "", "| Mã | Agent | Model | Quyền | Skill |", "|---|---|---|---|---|"]
    for a in agents:
        out.append(f"| {CODE.get(a.id, '')} | {a.name} (`{a.id}`) | {MODEL[a.model]} | {'Ghi' if a.access == 'write' else 'Đọc'} | "
                   + ", ".join(f"[{s}](#{s})" for s in a.skills) + " |")
    out.append("")
    for a in agents:
        out += [f"## {CODE.get(a.id, '')} {a.name}", "", a.persona, "",
                f"- File: `agents/{a.id}.yaml`",
                f"- Model: {MODEL[a.model]}, quyền {'ghi' if a.access == 'write' else 'chỉ đọc'}",
                f"- Tool được dùng: {', '.join(f'`{t}`' for t in a.tools_allowed) or 'không'}", ""]
        for sid in a.skills:
            s = reg.skills[sid]
            md_path = ROOT / "skills" / sid / "SKILL.md"
            md = md_path.read_text(encoding="utf-8") if md_path.exists() else ""
            ins = ", ".join(f"`{i.name}` ({i.contract}{'' if i.required else ', không bắt buộc'})" for i in s.inputs)
            out += [f"### {sid}", "", f"**{s.name}** · v{s.version} · {'LLM' if s.kind == 'llm' else 'code, không dùng LLM'}", "",
                    s.description, ""]
            goal = _section(md, "Mục tiêu")
            if goal:
                out += [f"**Mục tiêu:** {goal}", ""]
            out += [f"- **Đầu vào:** {ins}", f"- **Đầu ra:** `{s.output.contract}`: {s.output.description}"]
            if s.preconditions:
                out.append(f"- **Điều kiện:** {'; '.join(s.preconditions)}")
            out.append(f"- **Dùng ở:** {', '.join(used.get(sid, [])) or 'chưa nối vào workflow (agent gọi khi cần)'}")
            out += ["- **Các bước:**"] + [f"    {st.id}. {st.action}" for st in s.steps]
            out += ["- **Check:**"] + [f"    - `{c.id}` ({c.method}, {c.severity}): {c.description}" for c in s.checks]
            dont = _section(md, "Không được làm")
            if dont:
                out += ["- **Không được làm:**"] + [f"    {ln.strip()}" for ln in dont.splitlines() if ln.strip()]
            out.append("")
    return "\n".join(out).rstrip() + "\n"
