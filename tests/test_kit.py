"""Bộ đồ nghề dùng chung: prompt theo khối cho cache, JSON gọn, phần chung của vòng debate, bản đồ repo."""

import json
import subprocess

import pytest
import yaml

from src.contracts.artifacts import DebateContext
from src.engine.core import ROOT, Engine
from src.kit.compact import compact_json, prune, strip_titles
from src.kit.prompt import build_parts, render_inputs, system_blocks, user_content
from src.kit.repo_map import RepoMapCache, build_repo_map, cache_key
from src.registry.loader import load_registry


@pytest.fixture(scope="module")
def reg():
    return load_registry()[0]


def test_same_skill_gives_same_cacheable_prefix_for_every_agent(reg):
    """debate-critique chạy bởi nhiều agent: mọi thứ trước khối vai trò phải giống hệt từng byte."""
    agents = [a for a in reg.agents.values() if "debate-critique" in a.skills]
    assert len(agents) >= 5
    parts = [build_parts(reg, a.id, "debate-critique") for a in agents]
    assert len({(p.shared, p.skill) for p in parts}) == 1
    assert len({p.role for p in parts}) == len(agents)
    assert all(p.role.startswith("# Vai trò") for p in parts)


def test_skills_with_same_rules_share_the_rules_block(reg):
    by_rules = {}
    for sid, s in reg.skills.items():
        if s.kind == "llm" and s.rules == ["testing_standards"] and not s.knowledge:
            agent = next(a for a in reg.agents.values() if sid in a.skills)
            by_rules[sid] = build_parts(reg, agent.id, sid).shared
    assert len(by_rules) >= 3 and len(set(by_rules.values())) == 1


def test_rules_block_order_is_fixed_whatever_the_yaml_order(reg):
    agent = next(a for a in reg.agents.values() if "implement-task" in a.skills)
    skill = reg.skills["implement-task"]
    before = build_parts(reg, agent.id, "implement-task").shared
    skill.rules.reverse()
    try:
        assert build_parts(reg, agent.id, "implement-task").shared == before
    finally:
        skill.rules.reverse()


def test_every_llm_prompt_keeps_all_content(reg):
    for agent in reg.agents.values():
        for sid in agent.skills:
            s = reg.skills[sid]
            if s.kind != "llm":
                continue
            text = build_parts(reg, agent.id, sid).text()
            assert all(f"# Quy chuẩn: {r}" in text for r in s.rules)
            assert all(f"# Tri thức: {k}" in text for k in s.knowledge)
            assert agent.name in text and "Định dạng trả về" in text


def test_system_blocks_ttl_order():
    from src.kit.prompt import PromptParts

    p = PromptParts("rules", "skill", "role")
    assert system_blocks(p, "1h", "5m")[0]["cache_control"] == {"type": "ephemeral", "ttl": "1h"}
    assert len(system_blocks(PromptParts("", "skill", "role"))) == 2
    with pytest.raises(ValueError):
        system_blocks(p, "5m", "1h")  # khối sau không được sống lâu hơn khối trước


def test_compact_json_drops_empty_and_whitespace():
    data = {"a": 1, "b": None, "c": "", "d": [], "e": {}, "f": False, "g": 0, "h": [{"x": None, "y": 2}]}
    assert prune(data) == {"a": 1, "f": False, "g": 0, "h": [{"y": 2}]}
    assert compact_json(data) == '{"a":1,"f":false,"g":0,"h":[{"y":2}]}'


def test_strip_titles_keeps_field_named_title():
    schema = {"title": "Task", "type": "object",
              "properties": {"title": {"title": "Title", "type": "string"}, "id": {"title": "Id", "type": "string"}},
              "$defs": {"X": {"title": "X", "type": "object"}}}
    assert strip_titles(schema) == {"type": "object", "properties": {"title": {"type": "string"}, "id": {"type": "string"}},
                                    "$defs": {"X": {"type": "object"}}}


def _ctx(speaker, current=()):
    return DebateContext(debate_id="debate_solution", question="Đúng chưa?", round=1, max_rounds=3, speaker=speaker,
                         lens="góc nhìn " + speaker, subject={"task": {"id": "TASK-001", "note": "x" * 50}}, current=list(current))


def test_debate_round_shares_one_cached_block_between_speakers():
    a = user_content({"context": _ctx("tech_lead")}, ttl="5m")
    b = user_content({"context": _ctx("qa_designer")})
    assert isinstance(a, list) and a[0]["text"] == b[0]["text"] and a[0]["cache_control"] == {"type": "ephemeral"}
    assert "tech_lead" in a[1]["text"] and "tech_lead" not in a[0]["text"]
    # input thường vẫn là một chuỗi
    assert isinstance(user_content({"x": {"a": 1}}), str)
    assert "TASK-001" in render_inputs({"context": _ctx("pm")})


def test_claude_runner_sends_debate_rounds_with_shared_block():
    from tests.test_llm_runner import FakeClaude

    project = yaml.safe_load((ROOT / "config" / "project.example.yaml").read_text(encoding="utf-8"))
    eng = Engine(":memory:")
    eng.llm_client = fake = FakeClaude(eng.reg)
    eng.start("project", {"project": project, "source": {"paths": ["samples/yeu_cau_tinh_thue.docx"]}}, runner="claude")
    debate_calls = [c for c in fake.calls if isinstance(c["messages"][0]["content"], list)]
    assert debate_calls, "vòng debate phải gửi phần chung thành khối có mốc cache"
    first = [c["messages"][0]["content"][0]["text"] for c in debate_calls[:2]]
    assert first[0] == first[1]


def _git(cwd, *args):
    subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True)


def test_repo_map_lists_symbols_and_is_cached_per_commit(tmp_path):
    repo = tmp_path / "repo"
    (repo / "app").mkdir(parents=True)
    (repo / "app" / "tax.py").write_text("class TaxBracket:\n    pass\n\ndef compute_tax(x):\n    return x\n\ndef _hidden():\n    pass\n")
    (repo / "web").mkdir()
    (repo / "web" / "api.ts").write_text("export function fetchTax() {}\nexport const Rate = 1\n")
    (repo / "package.json").write_text(json.dumps({"scripts": {"test": "vitest", "build": "vite build"}}))
    (repo / "tests").mkdir()
    (repo / "tests" / "test_tax.py").write_text("def test_a():\n    pass\n")
    _git(repo, "init", "-q")
    _git(repo, "-c", "user.email=a@b.c", "-c", "user.name=a", "add", ".")
    _git(repo, "-c", "user.email=a@b.c", "-c", "user.name=a", "commit", "-qm", "init")

    text = build_repo_map(repo)
    assert "compute_tax" in text and "TaxBracket" in text and "_hidden" not in text
    assert "fetchTax" in text and "npm run test | build" in text and "pytest" in text

    cache = RepoMapCache(tmp_path / "cache")
    key = cache_key(repo)
    assert cache.get(repo) == text and (tmp_path / "cache" / f"{key}.md").exists()
    (repo / "app" / "new.py").write_text("def added():\n    pass\n")
    _git(repo, "add", ".")
    assert cache_key(repo) != key and "added" in cache.get(repo)  # đổi code thì tính lại


def test_repo_map_respects_max_chars(tmp_path):
    for i in range(60):
        d = tmp_path / f"pkg{i}"
        d.mkdir()
        (d / "mod.py").write_text("def f():\n    pass\n")
    text = build_repo_map(tmp_path, max_chars=1500)
    assert len(text) <= 1500 and "Bỏ bớt tên class/hàm" in text and "pkg7/: mod.py" in text
    text = build_repo_map(tmp_path, max_chars=900)
    assert len(text) <= 900 + 20 and "chỉ liệt kê thư mục" in text


def test_report_shows_lower_input_cost():
    from src.engine.llm import load_model_config
    from src.kit.savings import record_calls, simulate

    reg, project_calls, per_task = record_calls()
    calls = project_calls + per_task
    cfg = load_model_config()
    old, old_chars = simulate(reg, calls, "old", cfg)
    new, new_chars = simulate(reg, calls, "new", cfg)
    assert new_chars < old_chars
    assert new.cache_read > old.cache_read
    assert new.usd < old.usd * 0.8
