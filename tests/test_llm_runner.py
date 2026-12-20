"""Runner gọi Claude, kiểm bằng client giả (không tốn token)."""

import json
import re
from types import SimpleNamespace as NS

import pytest
import yaml

from src.engine.core import ROOT, Engine
from src.engine.llm import ClaudeSkillRunner, SkillFailed, extract_json
from src.engine.samples import raw_sample, sample_output

PROJECT = yaml.safe_load((ROOT / "config" / "project.example.yaml").read_text(encoding="utf-8"))
SOURCE = {"paths": ["samples/yeu_cau_tinh_thue.docx"]}


class FakeClaude:
    """Giả client Anthropic: trả đầu ra mẫu của skill (nhận ra skill qua tên trong system prompt)."""

    def __init__(self, reg, script=None, usage=(1000, 500)):
        self.by_name = {s.name: sid for sid, s in reg.skills.items()}
        self.contracts = {sid: s.output.contract for sid, s in reg.skills.items()}
        self.script = script or {}  # skill_id → list[str] câu trả lời lần lượt
        self.calls = []
        self.usage = usage
        self.beta = NS(messages=NS(stream=self._stream))

    def _stream(self, **kw):
        self.calls.append(kw)
        system = "\n".join(b["text"] for b in kw["system"])
        name = re.search(r"# Skill: (.+?) \(v", system).group(1)
        sid = self.by_name[name]
        queue = self.script.get(sid)
        if queue:
            text = queue.pop(0)
        else:
            out = sample_output(sid, self.contracts[sid]).model_dump(mode="json")
            text = "```json\n" + json.dumps(out, ensure_ascii=False) + "\n```"
        stop = "refusal" if text == "REFUSE" else "end_turn"
        msg = NS(content=[NS(type="text", text=text)], stop_reason=stop, stop_details=NS(category="cyber"),
                 usage=NS(input_tokens=self.usage[0], output_tokens=self.usage[1], cache_read_input_tokens=0,
                          cache_creation_input_tokens=0))

        class Ctx:
            def __enter__(s):
                return NS(get_final_message=lambda: msg)

            def __exit__(s, *a):
                return False
        return Ctx()


@pytest.fixture
def eng():
    return Engine(":memory:")


def _run_skill(eng, client, skill_id, agent_id, inputs):
    r = ClaudeSkillRunner(eng.reg, client=client)
    return r, r.run(eng.reg.agents[agent_id], eng.reg.skills[skill_id], inputs)


def test_extract_json_handles_fences_and_prose():
    assert extract_json('Đây:\n```json\n{"a": 1}\n```') == {"a": 1}
    assert extract_json('Kết quả {"a": {"b": 2}} xong') == {"a": {"b": 2}}


def test_request_uses_tier_model_cached_system_and_counts_cost(eng):
    fake = FakeClaude(eng.reg)
    docs = sample_output("ingest-documents", "DocumentBundle")
    project = eng.reg  # unused
    r, out = _run_skill(eng, fake, "analyze-scope", "pm", {"documents": docs})
    kw = fake.calls[0]
    assert kw["model"] == "claude-sonnet-5-5" and kw["output_config"] == {"effort": "high"}  # PM dùng tầng analysis (Sonnet)
    # Khối rules (dùng chung nhiều skill) cache 1h, khối skill cache 5m, khối vai trò đứng cuối không cache
    assert [b.get("cache_control") for b in kw["system"]] == [
        {"type": "ephemeral", "ttl": "1h"}, {"type": "ephemeral"}, None]
    assert kw["system"][0]["text"].startswith("# Quy chuẩn: pm_rules") and kw["system"][2]["text"].startswith("# Vai trò")
    assert "documents" in kw["messages"][0]["content"]
    assert type(out).__name__ == "ScopeAnalysis"
    assert r.last_usage.calls == 1 and r.last_usage.cost_usd == pytest.approx((1000 * 2 + 500 * 10) / 1e6)  # giá Sonnet


def test_invalid_json_is_repaired(eng):
    fake = FakeClaude(eng.reg, script={"analyze-scope": ["không có json", '{"sai": 1}']})
    r, out = _run_skill(eng, fake, "analyze-scope", "pm", {"documents": sample_output("ingest-documents", "DocumentBundle")})
    assert len(fake.calls) == 3 and r.last_usage.calls == 3
    assert "JSON chưa hợp lệ" in fake.calls[2]["messages"][-1]["content"]


def test_refusal_raises(eng):
    fake = FakeClaude(eng.reg, script={"analyze-scope": ["REFUSE"]})
    with pytest.raises(SkillFailed, match="refusal"):
        _run_skill(eng, fake, "analyze-scope", "pm", {"documents": sample_output("ingest-documents", "DocumentBundle")})


def test_project_flow_with_claude_runner_records_cost():
    eng = Engine(":memory:", llm_client=None)
    eng.llm_client = FakeClaude(eng.reg)
    view = eng.start("project", {"project": PROJECT, "source": SOURCE}, runner="claude")
    assert view.waiting["gate"] == "g1_requirements"
    skills = [t for t in view.trace if t.get("event") == "skill"]
    ingest = next(t for t in skills if t["node"] == "ingest")
    assert ingest["usage"]["calls"] == 0  # skill deterministic: chưa gọi LLM
    assert any(t["usage"]["calls"] for t in skills) and view.spent > 0


def test_blocker_check_triggers_retry_with_feedback(eng):
    fake = FakeClaude(eng.reg)
    eng.llm_client = fake
    view = eng.start("project", {"project": PROJECT, "source": SOURCE}, runner="claude")
    retried = [t for t in view.trace if t.get("event") == "skill" and t.get("attempts", 1) > 1]
    if retried:  # mẫu có lỗi blocker thì engine phải gửi lại kèm lỗi
        assert any("Lần trước bị check chặn" in c["messages"][0]["content"] for c in fake.calls)


def test_budget_limit_pauses_and_can_continue_or_stop():
    eng = Engine(":memory:")
    eng.llm_client = FakeClaude(eng.reg, usage=(200_000, 50_000))  # ~1.8 USD mỗi lần gọi Opus
    view = eng.start("project", {"project": PROJECT, "source": SOURCE}, runner="claude", budget_usd=2.0)
    assert view.waiting["gate"] == "budget_limit" and view.spent >= 2.0
    view = eng.decide(view.run_id, "approve", actor="lan")
    assert view.budget > 2.0
    while view.waiting and view.waiting["gate"] != "budget_limit":
        view = eng.decide(view.run_id, "approve", actor="x")
    if view.waiting:
        view = eng.decide(view.run_id, "reject", actor="lan")
        assert view.state == "blocked"


def test_failed_skill_pauses_for_human_then_retries():
    eng = Engine(":memory:")
    eng.llm_client = FakeClaude(eng.reg, script={"analyze-scope": ["REFUSE"]})
    view = eng.start("project", {"project": PROJECT, "source": SOURCE}, runner="claude")
    assert view.waiting["gate"] == "skill_failed" and "refusal" in view.waiting["draft"]["text"]
    view = eng.decide(view.run_id, "approve", actor="lan")  # lần này client trả mẫu hợp lệ
    assert view.waiting["gate"] == "g1_requirements"


def test_estimate_offline_and_with_count_tokens_api(eng):
    from src.engine.estimate import estimate

    rows = estimate(eng.reg, "project")
    assert rows and all(r.input_tokens > 0 and r.counted == "offline" for r in rows)
    api = NS(messages=NS(count_tokens=lambda **kw: NS(input_tokens=1234)))
    rows = estimate(eng.reg, "task", client=api)
    assert all(r.input_tokens == 1234 and r.counted == "api" for r in rows)
    assert {r.node for r in rows} >= {"propose_solution", "implement", "review_ai"}


def test_light_skill_uses_haiku_even_for_opus_agent(eng):
    """Skill soạn chữ khai model: light thì chạy Haiku, dù agent (Reviewer) ở tầng verifier (Opus)."""
    from src.engine.llm import load_model_config

    cfg = load_model_config()
    assert eng.reg.skills["draft-gate-review"].model == "light" and eng.reg.agents["reviewer"].model == "verifier"
    assert cfg["tiers"]["light"]["model"] == "claude-haiku-5-5" and cfg["tiers"]["verifier"]["model"] == "claude-opus-5-5"
    from src.engine.llm import ClaudeSkillRunner

    r = ClaudeSkillRunner(eng.reg, client=object())
    assert r.tier(eng.reg.agents["reviewer"], eng.reg.skills["draft-gate-review"])["model"] == "claude-haiku-5-5"
    assert r.tier(eng.reg.agents["reviewer"], eng.reg.skills["review-pull-request"])["model"] == "claude-opus-5-5"
    assert r.tier(eng.reg.agents["tech_lead"])["model"] == "claude-opus-5-5" and r.tier(eng.reg.agents["ba"])["model"] == "claude-sonnet-5-5"
