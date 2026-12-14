"""Dựng prompt theo khối, khối dùng chung nhiều nhất đứng trước, để prompt cache dùng chung được giữa các lần gọi.

Prompt cache của Claude so khớp theo tiền tố: chỉ phần đầu giống hệt từng byte mới đọc lại được từ cache.
Trước đây system prompt mở đầu bằng "Bạn là <agent>", nên 8 agent cùng chạy `debate-critique` (cùng skill,
cùng rules, cùng schema) vẫn mỗi người ghi cache riêng. Thứ tự mới:

    system  = [1. Rules + knowledge của skill, xếp theo thứ tự cố định]  ← mốc cache (TTL dài: dùng chung nhiều skill)
              [2. Skill: hướng dẫn, input, tool, checklist, điều kiện xong, schema gọn]  ← mốc cache
              [3. Vai trò: agent nào đang chạy]                                           (vài trăm ký tự, không cache)
    message = [4. Phần chung của vòng debate: câu hỏi, nội dung đang debate, lịch sử]   ← mốc cache (chỉ node debate)
              [5. Phần riêng: ai đang nói, góc nhìn, lượt đã nói trong vòng]

- Khối 1 giống nhau giữa mọi skill có cùng bộ rule (ví dụ 10 skill chỉ dùng `testing_standards`).
- Khối 1+2 giống nhau giữa mọi agent chạy cùng một skill trên cùng model.
- Khối 4 giống nhau giữa mọi thành viên hội đồng trong cùng một vòng.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from functools import lru_cache
from typing import Any

from pydantic import BaseModel

from src.kit.compact import compact_json, compact_schema, to_data

# Field của input dùng chung cho mọi người nói trong một vòng debate; phần còn lại là riêng từng người.
SHARED_INPUT_FIELDS: dict[str, tuple[str, ...]] = {
    "DebateContext": ("debate_id", "question", "round", "max_rounds", "subject", "history", "human_feedback", "reserve"),
}


@dataclass(frozen=True)
class PromptParts:
    shared: str  # rules + knowledge (có thể rỗng)
    skill: str   # mọi thứ của skill, không phụ thuộc agent
    role: str    # agent đang chạy

    def text(self) -> str:
        return "\n\n".join(p for p in (self.shared, self.skill, self.role) if p)


def _ref_order(reg) -> dict[str, int]:
    """Thứ tự cố định cho rules/knowledge: dùng nhiều trước. Skill có tập rule lồng nhau dễ chung tiền tố hơn."""
    return _ref_order_cached(_signature(reg))


def _signature(reg) -> tuple:
    return tuple(sorted((sid, tuple(s.rules), tuple(s.knowledge)) for sid, s in reg.skills.items() if s.kind == "llm"))


@lru_cache(maxsize=8)
def _ref_order_cached(sig: tuple) -> dict[str, int]:
    count = Counter()
    for _, rules, knowledge in sig:
        count.update(f"rules/{r}" for r in rules)
        count.update(f"knowledge/{k}" for k in knowledge)
    # rules trước knowledge, trong mỗi nhóm dùng nhiều trước, hoà thì theo tên
    keys = sorted(count, key=lambda k: (not k.startswith("rules/"), -count[k], k))
    return {k: i for i, k in enumerate(keys)}


@lru_cache(maxsize=64)
def _read(path: str) -> str:
    from pathlib import Path

    return Path(path).read_text(encoding="utf-8").strip()


def shared_block(reg, skill) -> str:
    order = _ref_order(reg)
    refs = [f"rules/{r}" for r in skill.rules] + [f"knowledge/{k}" for k in skill.knowledge]
    out = []
    for ref in sorted(refs, key=lambda r: order.get(r, 10_000)):
        kind, name = ref.split("/", 1)
        head = "Quy chuẩn" if kind == "rules" else "Tri thức"
        out.append(f"# {head}: {name}\n" + _read(str(reg.root / kind / f"{name}.md")))
    return "\n\n".join(out)


def skill_block(reg, skill) -> str:
    from src.contracts.artifacts import CONTRACTS

    out = [
        f"# Skill: {skill.name} (v{skill.version})\n{skill.description}",
        reg.skill_docs[skill.id].strip(),
        "# Input bạn nhận\n" + "\n".join(
            f"- `{i.name}` ({i.contract}{'' if i.required else ', tuỳ chọn'}): {i.description}" for i in skill.inputs),
        "# Tool được phép\n" + ("\n".join(f"- {t}" for t in skill.tools) or "- (không có tool, chỉ suy luận trên input)"),
        "# Checklist bắt buộc (output sẽ bị kiểm lại sau khi bạn trả)\n" + "\n".join(
            f"- [{c.severity.upper()}] {c.id}: {c.description}"
            + (" — phải ghi bằng chứng trong phần tự đánh giá" if c.method == "llm" else "")
            for c in skill.checks),
        "# Điều kiện xong\n" + "\n".join(f"- {d}" for d in skill.definition_of_done),
        "# Định dạng trả về\nChỉ trả về đúng một object JSON khớp schema dưới đây, không thêm field.\n"
        f"```json\n{compact_schema(CONTRACTS[skill.output.contract].model_json_schema())}\n```",
    ]
    return "\n\n".join(out)


def role_block(agent, skill) -> str:
    applies = " Quy chuẩn và tri thức ở đầu prompt là phần áp dụng cho skill này." if (skill.rules or skill.knowledge) else ""
    return f"# Vai trò\nBạn là {agent.name}. {agent.persona}\nBạn đang chạy skill \"{skill.name}\" mô tả ở trên.{applies}"


def build_parts(reg, agent_id: str, skill_id: str) -> PromptParts:
    agent, skill = reg.agents[agent_id], reg.skills[skill_id]
    if skill_id not in agent.skills:
        raise ValueError(f"agent {agent_id} không có skill {skill_id}")
    if skill.kind != "llm":
        raise ValueError(f"skill {skill_id} là deterministic, không cần prompt")
    return PromptParts(shared_block(reg, skill), skill_block(reg, skill), role_block(agent, skill))


def _cc(ttl: str | None) -> dict:
    return {"type": "ephemeral", **({"ttl": ttl} if ttl and ttl != "5m" else {})}


def _ttl_rank(ttl: str | None) -> int:
    return 1 if ttl == "1h" else 0


def system_blocks(parts: PromptParts, shared_ttl: str | None = None, skill_ttl: str | None = None) -> list[dict]:
    """System prompt cho Messages API, có mốc cache sau khối dùng chung và sau khối skill.

    TTL dài phải đứng trước TTL ngắn (luật của API), nên shared_ttl >= skill_ttl.
    """
    if _ttl_rank(skill_ttl) > _ttl_rank(shared_ttl) and parts.shared:
        raise ValueError("TTL cache của khối skill không được dài hơn khối rules (khối đứng trước phải sống lâu hơn)")
    blocks = []
    if parts.shared:
        blocks.append({"type": "text", "text": parts.shared, "cache_control": _cc(shared_ttl)})
    blocks.append({"type": "text", "text": parts.skill, "cache_control": _cc(skill_ttl)})
    blocks.append({"type": "text", "text": parts.role})
    return blocks


# ---------------------------------------------------------------- input
def _section(name: str, value: Any) -> str:
    return f"## {name}\n```json\n{compact_json(value)}\n```"


def split_inputs(inputs: dict[str, Any]) -> tuple[list[str], list[str]]:
    """(phần dùng chung giữa các lần gọi trong cùng một bước, phần riêng của lần gọi này)."""
    shared, own = [], []
    for name, val in inputs.items():
        fields = SHARED_INPUT_FIELDS.get(type(val).__name__) if isinstance(val, BaseModel) else None
        if not fields:
            own.append(_section(name, val))
            continue
        data = to_data(val)
        common = {k: data[k] for k in fields if k in data}
        rest = {k: v for k, v in data.items() if k not in fields}
        shared.append(_section(f"{name} (phần chung của vòng)", common))
        own.append(_section(f"{name} (phần của lượt này)", rest))
    return shared, own


INPUT_HEAD = "# Input\n\n"
INPUT_TAIL = "\n\nTrả về đúng một object JSON theo định dạng đã nêu."


def render_inputs(inputs: dict[str, Any]) -> str:
    shared, own = split_inputs(inputs)
    return INPUT_HEAD + "\n\n".join(shared + own) + INPUT_TAIL


def user_content(inputs: dict[str, Any], extra: str = "", ttl: str | None = None) -> str | list[dict]:
    """Nội dung user message. Có phần dùng chung (vòng debate) thì tách thành khối riêng có mốc cache."""
    shared, own = split_inputs(inputs)
    if not shared:
        return INPUT_HEAD + "\n\n".join(own) + INPUT_TAIL + extra
    return [{"type": "text", "text": INPUT_HEAD + "\n\n".join(shared), "cache_control": _cc(ttl)},
            {"type": "text", "text": "\n\n".join(own) + INPUT_TAIL + extra}]


def content_text(content: str | list[dict]) -> str:
    return content if isinstance(content, str) else "\n\n".join(b["text"] for b in content)


__all__ = ["PromptParts", "build_parts", "system_blocks", "render_inputs", "user_content", "content_text"]
