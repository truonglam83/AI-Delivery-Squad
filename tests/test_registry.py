"""Validator phải chấp nhận registry thật và bắt được từng loại lỗi."""

import shutil
from pathlib import Path

import pytest
import yaml

from src.registry import validate
from src.registry.export import export_workflow
from src.registry.prompt import build_prompt

ROOT = Path(__file__).resolve().parent.parent
DIRS = ["skills", "agents", "workflows", "config", "rules", "knowledge"]


@pytest.fixture()
def sandbox(tmp_path):
    for d in DIRS:
        shutil.copytree(ROOT / d, tmp_path / d, ignore=shutil.ignore_patterns("__pycache__", "*.py"))
    return tmp_path


def edit(path: Path, fn):
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    fn(data)
    path.write_text(yaml.safe_dump(data, allow_unicode=True, sort_keys=False), encoding="utf-8")


def node(wf: dict, node_id: str) -> dict:
    return next(n for n in wf["nodes"] if n["id"] == node_id)


def codes(root) -> set[str]:
    _, issues = validate(root)
    return {i.code for i in issues if i.level == "error"}


def test_real_registry_is_clean():
    reg, issues = validate()
    assert [str(i) for i in issues if i.level == "error"] == []
    assert len(reg.skills) >= 20 and len(reg.agents) >= 12
    assert set(reg.workflows) == {"project", "task", "change_request", "task_doc_change", "skill_coach"}


def test_every_llm_skill_builds_a_prompt():
    reg, _ = validate()
    for agent in reg.agents.values():
        for sid in agent.skills:
            if reg.skills[sid].kind == "llm":
                prompt = build_prompt(reg, agent.id, sid)
                assert "Định dạng trả về" in prompt and "Checklist bắt buộc" in prompt


def test_export_has_every_node_and_edge():
    reg, _ = validate()
    data = export_workflow(reg, "task")
    assert {n["id"] for n in data["nodes"]} == {n.id for n in reg.workflows["task"].nodes}
    assert any(e["label"] == "status=FAILED" for e in data["edges"])


def test_agent_missing_skill(sandbox):
    edit(sandbox / "agents/dev.yaml", lambda a: a.update(skills=["design-test-cases"]))
    assert {"WF-AGENT", "AGENT-KIND"} <= codes(sandbox) or "WF-AGENT" in codes(sandbox)


def test_bind_type_mismatch(sandbox):
    edit(sandbox / "workflows/task.yaml", lambda w: node(w, "review_ai")["bind"].update(task="issue"))
    assert "WF-TYPE" in codes(sandbox)


def test_unguarded_loop(sandbox):
    def strip(w):
        for n in w["nodes"]:
            if n.get("type") != "debate":  # debate bắt buộc có max_visits (lỗi shape riêng)
                n.pop("max_visits", None)
                n.pop("on_max_visits", None)
    edit(sandbox / "workflows/skill_coach.yaml", strip)
    assert "WF-LOOP" in codes(sandbox)


def test_illegal_status_transition(sandbox):
    edit(sandbox / "workflows/task.yaml", lambda w: node(w, "sync_for_test").update(sets_status="done"))
    assert "WF-STATUS" in codes(sandbox)


def test_route_must_cover_all_values(sandbox):
    edit(sandbox / "workflows/task.yaml", lambda w: node(w, "review_ai")["route"]["cases"].pop("FAILED"))
    assert "WF-ROUTE" in codes(sandbox)


def test_required_input_unbound(sandbox):
    edit(sandbox / "workflows/task.yaml", lambda w: node(w, "design_tests")["bind"].pop("spec"))
    assert "WF-BIND" in codes(sandbox)


def test_dataflow_detects_skipped_producer(sandbox):
    # bỏ qua lập kế hoạch và viết test: implement đọc test_code chưa chắc đã có
    edit(sandbox / "workflows/task.yaml", lambda w: node(w, "dev_run").update(next="implement"))
    assert "WF-DATAFLOW" in codes(sandbox)


def test_verifier_must_use_other_model(sandbox):
    edit(sandbox / "agents/reviewer.yaml", lambda a: a.update(model="worker"))
    assert "WF-INDEP" in codes(sandbox)


def test_read_only_agent_cannot_write(sandbox):
    edit(sandbox / "agents/reviewer.yaml", lambda a: a["tools_allowed"].append("github.comment"))
    assert "AGENT-ACCESS" in codes(sandbox)


def test_skill_doc_must_explain_every_step(sandbox):
    doc = sandbox / "skills/implement-task/SKILL.md"
    doc.write_text(doc.read_text(encoding="utf-8").replace("**Bước 4.**", "**Phần 4.**"), encoding="utf-8")
    assert "SKILL-DOC" in codes(sandbox)


def test_check_script_must_exist(sandbox):
    def bad(s):
        s["checks"][1]["script"] = "src.checks.code:does_not_exist"
    edit(sandbox / "skills/implement-task/skill.yaml", bad)
    assert "CHECK-SCRIPT" in codes(sandbox)


def test_llm_check_requires_evidence(sandbox):
    def bad(s):
        for c in s["checks"]:
            if c["method"] == "llm":
                c["evidence_required"] = False
    edit(sandbox / "skills/analyze-scope/skill.yaml", bad)
    assert "PARSE" in codes(sandbox)


def test_unknown_contract(sandbox):
    edit(sandbox / "skills/propose-solution/skill.yaml", lambda s: s["output"].update(contract="Plan"))
    assert "REF-CONTRACT" in codes(sandbox)


def test_approval_gate_needs_assist(sandbox):
    edit(sandbox / "workflows/task.yaml", lambda w: node(w, "g3_peer_review").pop("assist"))
    assert "PARSE" in codes(sandbox)


def test_gate_assist_must_be_read_only_drafter(sandbox):
    edit(sandbox / "workflows/task.yaml",
         lambda w: node(w, "g3_peer_review")["assist"].update(agent="dev", skill="implement-task"))
    assert "WF-ASSIST" in codes(sandbox)


def test_task_gates_must_post_to_github(sandbox):
    edit(sandbox / "workflows/task.yaml", lambda w: node(w, "g3_peer_review").pop("post_to"))
    assert "WF-POST" in codes(sandbox)


def test_bind_can_read_a_field_of_state():
    reg, issues = validate()
    node = next(n for n in reg.workflows["task_doc_change"].nodes if n.id == "rewrite_tests")
    assert node.bind["test_suite"] == "suite_update.suite"
    assert not [i for i in issues if "task_doc_change" in str(i) and i.level == "error"]


def test_debate_judge_cannot_sit_in_panel(sandbox):
    edit(sandbox / "workflows/task.yaml", lambda w: node(w, "debate_code").update(judge="reviewer"))
    assert "PARSE" in codes(sandbox)


def test_debate_panel_agent_needs_critique_skill(sandbox):
    edit(sandbox / "agents/tech_lead.yaml", lambda a: a["skills"].remove("debate-critique"))
    assert "WF-DEBATE" in codes(sandbox)


def test_debate_route_must_cover_outcomes(sandbox):
    edit(sandbox / "workflows/task.yaml", lambda w: node(w, "debate_solution")["route"]["cases"].pop("escalate"))
    assert "WF-ROUTE" in codes(sandbox)


def test_escalation_gate_needs_debate_verdict(sandbox):
    edit(sandbox / "workflows/task.yaml", lambda w: node(w, "g3_peer_review").update(debate="review"))
    assert "WF-DEBATE" in codes(sandbox)


def test_debate_subject_must_exist_on_every_path(sandbox):
    edit(sandbox / "workflows/task.yaml", lambda w: node(w, "debate_solution")["subject"].append("merge"))
    assert "WF-DATAFLOW" in codes(sandbox)
