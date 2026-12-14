"""Đo token và tiền input tiết kiệm được nhờ bộ đồ nghề, trên flow mẫu (agent giả, không tốn token).

    python -m src.kit report              # flow dự án + 1 task
    python -m src.kit report --tasks 5    # flow dự án + 5 task chạy nối nhau

Cách đo:
1. Chạy flow dự án rồi task bằng agent giả (đường suôn sẻ), ghi lại mọi lần gọi skill LLM và input thật của lần đó.
2. Dựng request theo cách cũ (một khối system mở đầu bằng vai trò, JSON thụt lề, một mốc cache 5 phút)
   và cách mới (src/kit/prompt.py).
3. Giả lập prompt cache theo đúng luật API: so tiền tố tới từng mốc, mốc hết hạn sau TTL tính từ lần dùng cuối.
   Giả định thời gian: bước Messages API 1,5 phút, bước Agent SDK 10 phút (bước SDK chỉ làm trôi đồng hồ,
   không tính tiền vì cache của nó do Claude Code tự quản).
4. Token ước lượng offline ~3,5 ký tự/token như `src/engine/estimate.py`. Output không đổi nên không tính.

Input của agent giả nhỏ hơn thật (tài liệu, code thật dài hơn), nên phần tiết kiệm nhờ cache là cận dưới
cho khối system, còn phần JSON gọn sẽ lớn hơn khi input thật lớn.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field

import yaml
from pydantic import BaseModel

from src.engine.agent_sdk import needs_sdk
from src.engine.llm import load_model_config
from src.kit import prompt as kit

CHARS_PER_TOKEN = 3.5
API_MINUTES, SDK_MINUTES = 1.5, 10.0
TTL_MIN = {"5m": 5.0, "1h": 60.0, None: 5.0}


def tokens(text: str) -> int:
    return int(len(text) / CHARS_PER_TOKEN)


# ---------------------------------------------------------------- cách cũ (trước bộ đồ nghề), giữ để so sánh
def legacy_system(reg, agent_id: str, skill_id: str) -> str:
    from src.contracts.artifacts import CONTRACTS

    agent, skill = reg.agents[agent_id], reg.skills[skill_id]
    out = [f"# Vai trò\nBạn là {agent.name}. {agent.persona}",
           f"# Skill: {skill.name} (v{skill.version})\n{skill.description}", reg.skill_docs[skill_id].strip(),
           "# Input bạn nhận\n" + "\n".join(f"- `{i.name}` ({i.contract}): {i.description}" for i in skill.inputs),
           "# Tool được phép\n" + ("\n".join(f"- {t}" for t in skill.tools) or "- (không có tool)")]
    for r in skill.rules:
        out.append(f"# Quy chuẩn: {r}\n" + (reg.root / "rules" / f"{r}.md").read_text(encoding="utf-8").strip())
    for k in skill.knowledge:
        out.append(f"# Tri thức: {k}\n" + (reg.root / "knowledge" / f"{k}.md").read_text(encoding="utf-8").strip())
    out.append("# Checklist bắt buộc\n" + "\n".join(f"- [{c.severity.upper()}] {c.id}: {c.description}" for c in skill.checks))
    out.append("# Điều kiện xong\n" + "\n".join(f"- {d}" for d in skill.definition_of_done))
    schema = CONTRACTS[skill.output.contract].model_json_schema()
    out.append(f"# Định dạng trả về\n```json\n{json.dumps(schema, ensure_ascii=False, indent=1)}\n```")
    return "\n\n".join(out)


def legacy_user(inputs: dict) -> str:
    parts = []
    for name, val in inputs.items():
        data = val.model_dump(mode="json") if isinstance(val, BaseModel) else val
        parts.append(f"## {name}\n```json\n{json.dumps(data, ensure_ascii=False, indent=1)}\n```")
    return "# Input\n\n" + "\n\n".join(parts) + "\n\nTrả về đúng một object JSON theo định dạng đã nêu."


# ---------------------------------------------------------------- giả lập cache
@dataclass
class Segment:
    text: str
    ttl: str | None = None  # None = không đặt mốc cache sau đoạn này
    cached: bool = False


@dataclass
class Bill:
    input_tokens: int = 0     # token trả giá đầy đủ
    cache_read: int = 0
    cache_write_5m: int = 0
    cache_write_1h: int = 0
    usd: float = 0.0
    calls: int = 0

    def total_tokens(self) -> int:
        return self.input_tokens + self.cache_read + self.cache_write_5m + self.cache_write_1h


@dataclass
class CacheSim:
    prices: dict
    entries: dict = field(default_factory=dict)  # (model, hash tiền tố) -> hết hạn lúc (phút)

    def request(self, model: str, segs: list[Segment], now: float, bill: Bill) -> None:
        p = self.prices[model]
        h = hashlib.sha256(model.encode())
        marks = []  # (chỉ số đoạn, key, ttl)
        for i, s in enumerate(segs):
            h.update(s.text.encode())
            if s.ttl:
                marks.append((i, h.hexdigest(), s.ttl))
        hit = -1
        for k, (i, key, _) in enumerate(marks):
            if self.entries.get(key, -1) >= now:
                hit = k
        n = [tokens(s.text) for s in segs]
        read_upto = marks[hit][0] + 1 if hit >= 0 else 0
        read = sum(n[:read_upto])
        w5 = w1 = 0
        start = read_upto
        for k, (i, key, ttl) in enumerate(marks):
            if k <= hit:
                self.entries[key] = now + TTL_MIN[ttl]  # đọc làm mới hạn
                continue
            seg_tokens = sum(n[start:i + 1])
            if ttl == "1h":
                w1 += seg_tokens
            else:
                w5 += seg_tokens
            self.entries[key] = now + TTL_MIN[ttl]
            start = i + 1
        plain = sum(n[start:])
        bill.cache_read += read
        bill.cache_write_5m += w5
        bill.cache_write_1h += w1
        bill.input_tokens += plain
        bill.calls += 1
        bill.usd += (plain * p["input"] + read * p["cache_read"] + w5 * p["cache_write"] + w1 * 2 * p["input"]) / 1e6


# ---------------------------------------------------------------- ghi lại các lần gọi trên flow mẫu
@dataclass
class Call:
    agent: str
    skill: str
    inputs: dict
    sdk: bool


def record_calls(tasks: int = 1) -> tuple[object, list[Call], list[Call]]:
    """Chạy flow dự án + task bằng agent giả. Trả (registry, lần gọi của flow dự án, lần gọi của một task)."""
    from src.engine.core import ROOT, Engine
    from src.engine.runners import HAPPY_PATH, FakeSkillRunner

    calls: list[Call] = []

    class Spy(FakeSkillRunner):
        def run(self, agent, skill, inputs, feedback=None):
            if skill.kind == "llm":
                calls.append(Call(agent.id, skill.id, dict(inputs), needs_sdk(skill)))
            return super().run(agent, skill, inputs, feedback)

    eng = Engine(":memory:", runners={"spy": Spy(HAPPY_PATH)})
    project = yaml.safe_load((ROOT / "config" / "project.example.yaml").read_text(encoding="utf-8"))
    view = eng.start("project", {"project": project, "source": {"paths": ["samples/yeu_cau_tinh_thue.docx"]}}, runner="spy")
    n_project = len(calls)
    kids = eng.spawn_children(view.run_id)
    for k in kids:
        if k.state == "waiting" and k.waiting and k.waiting.get("gate") == "g_evidence":
            eng.decide(k.run_id, "approve", actor=k.waiting.get("actor") or "lan")
    project_calls, rest = calls[:n_project], calls[n_project:]
    # Mỗi run task trong flow mẫu giống nhau; lấy run đầu làm mẫu một task
    per_task = rest[: len(rest) // max(len(kids), 1)] if kids else rest
    return eng.reg, project_calls, per_task


def simulate(reg, calls: list[Call], layout: str, cfg: dict) -> tuple[Bill, int]:
    cache_cfg = cfg.get("cache", {})
    sim = CacheSim(cfg["prices"])
    bill, now, chars = Bill(), 0.0, 0
    for c in calls:
        if c.sdk:
            now += SDK_MINUTES
            continue
        model = cfg["tiers"][reg.agents[c.agent].model]["model"]
        if layout == "old":
            segs = [Segment(legacy_system(reg, c.agent, c.skill), "5m"), Segment(legacy_user(c.inputs))]
        else:
            parts = kit.build_parts(reg, c.agent, c.skill)
            segs = []
            if parts.shared:
                segs.append(Segment(parts.shared, cache_cfg.get("shared_ttl") or "5m"))
            segs += [Segment(parts.skill, cache_cfg.get("skill_ttl") or "5m"), Segment(parts.role)]
            content = kit.user_content(c.inputs, ttl=cache_cfg.get("round_ttl"))
            if isinstance(content, str):
                segs.append(Segment(content))
            else:
                segs += [Segment(content[0]["text"], cache_cfg.get("round_ttl") or "5m"), Segment(content[1]["text"])]
        chars += sum(len(s.text) for s in segs)
        sim.request(model, segs, now, bill)
        now += API_MINUTES
    return bill, chars


def report(tasks: int = 1) -> str:
    cfg = load_model_config()
    reg, project_calls, per_task = record_calls()
    calls = project_calls + per_task * tasks
    api = [c for c in calls if not c.sdk]
    old, old_chars = simulate(reg, calls, "old", cfg)
    new, new_chars = simulate(reg, calls, "new", cfg)

    def row(name, a, b, fmt="{:,}"):
        diff = (1 - b / a) * 100 if a else 0
        return f"{name:<38} {fmt.format(a):>12} {fmt.format(b):>12} {diff:>7.0f}%"

    eff_old = old.input_tokens + old.cache_write_5m * 1.25 + old.cache_write_1h * 2 + old.cache_read * 0.05
    eff_new = new.input_tokens + new.cache_write_5m * 1.25 + new.cache_write_1h * 2 + new.cache_read * 0.05
    out = [f"Flow dự án + {tasks} task: {len(api)} lần gọi Messages API ({len(calls) - len(api)} bước Agent SDK không tính)",
           f"{'':<38} {'Cũ':>12} {'Mới':>12} {'Giảm':>8}",
           row("Ký tự gửi đi", old_chars, new_chars),
           row("Token input (ước lượng)", old.total_tokens(), new.total_tokens()),
           row("  trong đó trả giá đầy đủ", old.input_tokens, new.input_tokens),
           row("  ghi cache", old.cache_write_5m + old.cache_write_1h, new.cache_write_5m + new.cache_write_1h),
           row("  đọc từ cache (giá ~5%)", old.cache_read, new.cache_read),
           row("Token quy đổi theo giá", int(eff_old), int(eff_new)),
           row("Tiền input (USD)", old.usd, new.usd, "{:.3f}"),
           "",
           f"Giả định: {CHARS_PER_TOKEN} ký tự/token; bước API {API_MINUTES} phút, bước SDK {SDK_MINUTES} phút; "
           f"cache {cfg.get('cache', {})}. Input agent giả nhỏ hơn thật.",
           "\"Giảm\" âm ở dòng đọc cache là tốt: nhiều token được đọc lại từ cache hơn."]
    return "\n".join(out)
