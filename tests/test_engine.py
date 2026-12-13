"""Engine bước 1: chạy workflow YAML bằng LangGraph với agent giả."""

import pytest
import yaml

from src.engine.core import ROOT, Engine
from src.engine.graph import EngineError, GraphBuilder
from src.engine.runners import FakeSkillRunner
from src.engine.samples import sample_output

PROJECT = yaml.safe_load((ROOT / "config" / "project.example.yaml").read_text(encoding="utf-8"))
SOURCE = {"paths": ["samples/yeu_cau_tinh_thue.docx"]}


@pytest.fixture
def eng():
    return Engine(":memory:")


def _drive(eng, view, decision="approve", limit=30):
    gates = []
    for _ in range(limit):
        if view.state != "waiting":
            return view, gates
        w = view.waiting
        gates.append(w["gate"])
        view = eng.decide(view.run_id, None if w["mode"] == "trigger" else decision, actor=w.get("actor") or "x")
    raise AssertionError(f"Không kết thúc sau {limit} cổng: {gates}")


def _nodes(view, *events):
    return [t["node"] for t in view.trace if t.get("event") in events]


def test_every_skill_sample_is_usable_as_fake_output(eng):
    for sid, sk in eng.reg.skills.items():
        sample_output(sid, sk.output.contract)


def test_every_workflow_builds(eng):
    for wf in eng.reg.workflows.values():
        GraphBuilder(eng.reg, wf, FakeSkillRunner()).build()


def test_project_happy_path_spawns_task_runs_to_done(eng):
    view = eng.start("project", {"project": PROJECT, "source": SOURCE}, runner="fake-happy")
    assert view.state == "waiting" and view.waiting["gate"] == "g1_requirements"
    assert view.waiting["draft"]["text"].startswith("Kết quả:")
    view, gates = _drive(eng, view)
    assert gates == ["g1_requirements", "g1b_plan"]
    assert view.state == "done" and view.spawns == "task"

    kids = eng.spawn_children(view.run_id)
    assert len(kids) >= 1 and eng.spawn_children(view.run_id) == []  # không sinh lần hai
    task, gates = _drive(eng, kids[0])
    assert gates == ["dev_run", "g_solution_review", "g3_peer_review", "tester_run", "g4_test_signoff"]
    assert task.state == "done" and task.status == "done"
    assert "close" in _nodes(task, "skill")
    assert any(t.get("event") == "comment" and t["target"] == "issue" for t in task.trace)


def test_debate_loop_stops_at_max_visits(eng):
    view = eng.start("project", {"project": PROJECT, "source": SOURCE}, runner="fake")
    assert _nodes(view, "skill").count("pm_critique") == 3
    assert {"event": "max_visits", "node": "pm_critique", "to": "consolidate"}.items() <= next(
        t for t in view.trace if t.get("event") == "max_visits").items()
    assert view.waiting["gate"] == "g1_requirements"


def _task_inputs(eng):
    view = eng.start("project", {"project": PROJECT, "source": SOURCE}, runner="fake-happy")
    view, _ = _drive(eng, view)
    d = eng.data(view.run_id)
    a = d["assignments"]["assignments"][0]
    return {"project": d["project"], "task": d["tasks"]["tasks"][0], "issue": d["issues"]["issues"][0],
            "assignment": a, "spec": d["spec"]}


def test_change_request_routes_back_and_keeps_comment(eng):
    view = eng.start("task", _task_inputs(eng), runner="fake-happy")
    view = eng.decide(view.run_id, actor="an")  # dev bấm Run
    assert view.waiting["gate"] == "g_solution_review" and view.waiting["actor"] == "lan"
    view = eng.decide(view.run_id, "change_request", actor="lan", comment="Tách hàm tính bậc riêng")
    assert view.waiting["gate"] == "g_solution_review"
    assert _nodes(view, "skill").count("propose_solution") == 2
    dec = eng.data(view.run_id)["solution_decision"]
    assert dec["decision"] == "change_request" and dec["comment"] == "Tách hàm tính bậc riêng"


def test_invalid_decision_is_rejected(eng):
    view = eng.start("task", _task_inputs(eng), runner="fake-happy")
    view = eng.decide(view.run_id, actor="an")
    with pytest.raises(EngineError):
        eng.decide(view.run_id, "reject", actor="lan")  # H4 chỉ có approve | change_request


def test_escalation_approve_resets_loop_counter(eng):
    view = eng.start("task", _task_inputs(eng), runner="fake")  # AI review mẫu FAILED: vòng code lặp
    view = eng.decide(view.run_id, actor="an")
    view = eng.decide(view.run_id, "approve", actor="lan")
    assert view.waiting["gate"] == "escalate"
    first = _nodes(view, "skill").count("implement")
    view = eng.decide(view.run_id, "approve", actor="lan", comment="Cho thêm vòng")
    view = eng.decide(view.run_id, "approve", actor="lan")  # duyệt lại hướng xử lý
    assert view.waiting["gate"] == "escalate"
    assert _nodes(view, "skill").count("implement") == 2 * first


def test_optional_gate_skipped_when_flag_off(eng):
    view = eng.start("project", {"project": {**PROJECT, "plan_review_gate": False}, "source": SOURCE}, runner="fake-happy")
    view, gates = _drive(eng, view)
    assert gates == ["g1_requirements"] and view.state == "done"
    assert any(t.get("node") == "g1b_plan" and t.get("actor") == "engine" for t in view.trace)


def test_state_survives_restart(tmp_path):
    db = tmp_path / "e.sqlite"
    view = Engine(db).start("project", {"project": PROJECT, "source": SOURCE}, runner="fake-happy")
    again = Engine(db)
    assert again.view(view.run_id).waiting["gate"] == "g1_requirements"
    assert again.decide(view.run_id, "approve", actor="pm").waiting["gate"] == "g1b_plan"
