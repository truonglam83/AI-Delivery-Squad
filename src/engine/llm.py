"""Runner gọi Claude thật cho skill kind=llm (agent trả JSON, không dùng tool).

- System prompt dựng theo khối (src/kit/prompt.py): rules/knowledge, skill, vai trò. Mốc cache sau khối
  rules và sau khối skill, nên agent khác nhau chạy cùng skill dùng chung cache.
- Input gửi dạng JSON gọn; vòng debate tách phần chung (có mốc cache) và phần riêng của người nói. Câu trả lời phải là một object JSON khớp contract.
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
from src.kit import prompt as kit
from src.registry.loader import Registry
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
    write = getattr(u, "cache_creation_input_tokens", 0) or 0
    write_1h = getattr(getattr(u, "cache_creation", None), "ephemeral_1h_input_tokens", 0) or 0
    write_1h = min(write_1h, write)  # ghi cache 1h giá 2x input, phần còn lại (5m) giá cache_write
    return (getattr(u, "input_tokens", 0) * p["input"] + getattr(u, "output_tokens", 0) * p["output"]
            + (getattr(u, "cache_read_input_tokens", 0) or 0) * p["cache_read"]
            + (write - write_1h) * p["cache_write"] + write_1h * 2 * p["input"]) / 1_000_000


def extract_json(text: str):
    m = _FENCE.search(text)
    body = m.group(1) if m else text
    start = body.find("{")
    if start < 0:
        raise ValueError("Không thấy object JSON trong câu trả lời")
    obj, _ = json.JSONDecoder().raw_decode(body[start:])
    return obj


def render_inputs(inputs: dict) -> str:
    return kit.render_inputs(inputs)


FEEDBACK_HEAD = "\n\n# Lần trước bị check chặn, sửa các lỗi sau\n"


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

    def tier(self, agent: AgentSpec, skill: SkillSpec | None = None) -> dict:
        name = (skill.model if skill is not None and skill.model else None) or agent.model
        t = self.cfg["tiers"].get(name)
        if not t:
            raise SkillFailed(f"Agent {agent.id} (skill {getattr(skill, 'id', '')}) có model={name}, không có trong config/models.yaml")
        return t

    def _call(self, model: str, effort: str, system: list, messages: list) -> tuple[str, object]:
        with self.client.beta.messages.stream(
            model=model,
            max_tokens=self.cfg.get("max_tokens", 32000),
            system=system,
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
        t = self.tier(agent, skill)
        model_cls = contract(skill.output.contract)
        cache = self.cfg.get("cache", {})
        system = kit.system_blocks(kit.build_parts(self.reg, agent.id, skill.id),
                                   shared_ttl=cache.get("shared_ttl"), skill_ttl=cache.get("skill_ttl"))
        extra = FEEDBACK_HEAD + "\n".join(f"- {f}" for f in feedback) if feedback else ""
        messages = [{"role": "user", "content": kit.user_content(inputs, extra, ttl=cache.get("round_ttl"))}]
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
