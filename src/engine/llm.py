"""Runner gọi Claude thật cho skill kind=llm (agent trả JSON, không dùng tool).

- System prompt dựng từ khai báo (src/registry/prompt.py), đánh dấu cache vì cố định theo agent + skill.
- Input gửi dạng JSON. Câu trả lời phải là một object JSON khớp contract.
- JSON hỏng hoặc sai contract: gửi lỗi lại cho model sửa, tối đa `repair_attempts` lần.
- Engine gọi lại với `feedback` khi check báo blocker (xem graph.py).
- Mỗi lần gọi ghi usage và chi phí vào `last_usage` để engine cộng dồn, so với trần ngân sách.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path

import yaml
from pydantic import BaseModel, ValidationError

from src.engine.samples import contract
from src.registry.loader import Registry
from src.registry.prompt import build_prompt
from src.registry.specs import AgentSpec, SkillSpec

ROOT = Path(__file__).resolve().parents[2]
_FENCE = re.compile(r"```(?:json)?\s*(.*?)```", re.S)


class SkillFailed(RuntimeError):
    pass


@dataclass
class Usage:
    model: str = ""
    input_tokens: int = 0
    output_tokens: int = 0
    cache_read: int = 0
    cache_write: int = 0
    cost_usd: float = 0.0
    calls: int = 0

    def add(self, other: "Usage") -> None:
        self.model = other.model or self.model
        for f in ("input_tokens", "output_tokens", "cache_read", "cache_write", "cost_usd", "calls"):
            setattr(self, f, getattr(self, f) + getattr(other, f))


def load_model_config(path: Path | None = None) -> dict:
    return yaml.safe_load((path or ROOT / "config" / "models.yaml").read_text(encoding="utf-8"))


def cost_of(cfg: dict, model: str, u) -> float:
    p = cfg["prices"].get(model)
    if not p:
        return 0.0
    return (getattr(u, "input_tokens", 0) * p["input"] + getattr(u, "output_tokens", 0) * p["output"]
            + (getattr(u, "cache_read_input_tokens", 0) or 0) * p["cache_read"]
            + (getattr(u, "cache_creation_input_tokens", 0) or 0) * p["cache_write"]) / 1_000_000


def extract_json(text: str):
    m = _FENCE.search(text)
    body = m.group(1) if m else text
    start = body.find("{")
    if start < 0:
        raise ValueError("Không thấy object JSON trong câu trả lời")
    obj, _ = json.JSONDecoder().raw_decode(body[start:])
    return obj


def render_inputs(inputs: dict) -> str:
    parts = []
    for name, val in inputs.items():
        data = val.model_dump(mode="json") if isinstance(val, BaseModel) else val
        parts.append(f"## {name}\n```json\n{json.dumps(data, ensure_ascii=False, indent=1)}\n```")
    return "# Input\n\n" + "\n\n".join(parts) + "\n\nTrả về đúng một object JSON theo định dạng đã nêu."


class ClaudeSkillRunner:
    name = "claude"
    retries_help = True  # chạy lại có thể ra kết quả khác (khác agent giả)

    def __init__(self, reg: Registry, client=None, cfg: dict | None = None, repair_attempts: int = 2):
        self.reg = reg
        self.cfg = cfg or load_model_config()
        self.repair_attempts = repair_attempts
        if client is None:
            import anthropic

            client = anthropic.Anthropic()
        self.client = client
        self.last_usage = Usage()

    def tier(self, agent: AgentSpec) -> dict:
        t = self.cfg["tiers"].get(agent.model)
        if not t:
            raise SkillFailed(f"Agent {agent.id} có model={agent.model}, không có trong config/models.yaml")
        return t

    def _call(self, model: str, effort: str, system: str, messages: list) -> tuple[str, object]:
        with self.client.beta.messages.stream(
            model=model,
            max_tokens=self.cfg.get("max_tokens", 32000),
            system=[{"type": "text", "text": system, "cache_control": {"type": "ephemeral"}}],
            messages=messages,
            output_config={"effort": effort},
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
        ) as stream:
            msg = stream.get_final_message()
        if msg.stop_reason == "refusal":
            cat = getattr(getattr(msg, "stop_details", None), "category", None)
            raise SkillFailed(f"Model từ chối trả lời (refusal, {cat})")
        text = "".join(b.text for b in msg.content if getattr(b, "type", "") == "text")
        return text, msg

    def run(self, agent: AgentSpec, skill: SkillSpec, inputs: dict, feedback: list[str] | None = None) -> BaseModel:
        if skill.kind != "llm":
            raise SkillFailed(f"{skill.id} là skill deterministic, cần worker, không gọi LLM")
        t = self.tier(agent)
        model_cls = contract(skill.output.contract)
        system = build_prompt(self.reg, agent.id, skill.id)
        user = render_inputs(inputs)
        if feedback:
            user += "\n\n# Lần trước bị check chặn, sửa các lỗi sau\n" + "\n".join(f"- {f}" for f in feedback)
        messages = [{"role": "user", "content": user}]
        self.last_usage = Usage()
        error = ""
        for _ in range(self.repair_attempts + 1):
            text, msg = self._call(t["model"], t["effort"], system, messages)
            u = msg.usage
            self.last_usage.add(Usage(model=t["model"], input_tokens=u.input_tokens, output_tokens=u.output_tokens,
                                      cache_read=getattr(u, "cache_read_input_tokens", 0) or 0,
                                      cache_write=getattr(u, "cache_creation_input_tokens", 0) or 0,
                                      cost_usd=cost_of(self.cfg, t["model"], u), calls=1))
            try:
                return model_cls.model_validate(extract_json(text))
            except (ValueError, ValidationError) as e:
                error = str(e)[:2000]
                messages += [{"role": "assistant", "content": msg.content},
                             {"role": "user", "content": f"JSON chưa hợp lệ theo contract {skill.output.contract}:\n{error}\nTrả lại toàn bộ object JSON đã sửa."}]
        raise SkillFailed(f"{skill.id}: sau {self.repair_attempts + 1} lần vẫn sai contract: {error[:300]}")
