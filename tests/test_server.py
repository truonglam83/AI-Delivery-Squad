"""Server API nối UI với engine (agent giả)."""

import os

os.environ.setdefault("ADS_NO_AUTOAPP", "1")

import pytest
from fastapi.testclient import TestClient

import yaml

from server.app import ROOT, create_app

W = "/api/project"


DEMO = yaml.safe_load((ROOT / "config" / "project.demo.yaml").read_text(encoding="utf-8"))
# Dự án bật lại cổng người để thử thao tác trên UI: dev bấm Run, Lead/reviewer/tester luôn duyệt
MANUAL = {**DEMO, "manual_task_start": True, "manual_test_start": True,
          "autonomy": {"always_human": ["g1_requirements", "g1b_plan", "g_solution_review", "g3_peer_review", "g4_test_signoff"]}}


@pytest.fixture
def c():
    return TestClient(create_app(":memory:", project=MANUAL))


def test_default_demo_runs_to_done_without_humans():
    """Mặc định: hội đồng agent tự debate và tự chốt; người duy nhất cần bấm là Lead duyệt evidence ở cuối."""
    auto = TestClient(create_app(":memory:"))
    issues = auto.get(f"{W}/issues").json()
    assert len(issues) >= 2 and all(i["status"] == "Testing" and i["needsConfirm"] for i in issues)
    run = auto.get(f"{W}/issues/12/run").json()
    assert run["currentNode"] == "g_evidence" and run["waitingFor"] == "lan" and run["confirm"]["gate"] == "g_evidence"
    for i in issues:
        assert auto.post(f"{W}/issues/{i['number']}/gates/g_evidence", json={"decision": "approve", "actor": "lan"}).status_code == 204
    issues = auto.get(f"{W}/issues").json()
    assert all(i["status"] == "Done" for i in issues)
    run = auto.get(f"{W}/issues/12/run").json()
    assert run["status"] == "done"
    debates = [s for s in run["steps"] if s["label"].startswith("Hội đồng debate")]
    assert len(debates) == 3 and all("đồng thuận" in s["summary"] for s in debates)
    assert any(a["kind"] == "test_result" and "bằng chứng" in a["title"] for a in run["artifacts"])
    assert auto.get(f"{W}/project-runs").json()[0]["stage"] == "issues_created"


def test_seed_creates_issues_waiting_for_dev(c):
    issues = c.get(f"{W}/issues").json()
    assert [i["status"] for i in issues] == ["Todo"] * len(issues) and len(issues) >= 2
    run = c.get(f"{W}/issues/12/run").json()
    assert run["status"] == "waiting" and run["currentNode"] == "dev_run" and run["waitingFor"] == "an"
    assert "confirm" not in run and not issues[0]["needsConfirm"]  # nút bấm bắt đầu không phải need: confirm
    assert c.get(f"{W}/project-runs").json()[0]["stage"] == "issues_created"


def test_only_waiting_person_can_act(c):
    assert c.post(f"{W}/issues/12/run", json={"actor": "chi"}).status_code == 403
    assert c.post(f"{W}/issues/12/gates/g_solution_review", json={"decision": "approve", "actor": "lan"}).status_code == 409


def test_full_task_through_api(c):
    assert c.post(f"{W}/issues/12/run", json={"actor": "an"}).status_code == 204
    run = c.get(f"{W}/issues/12/run").json()
    assert run["currentNode"] == "g_solution_review" and run["waitingFor"] == "lan"
    assert "luôn cần người" in run["waitingNote"]  # lý do hội đồng gọi người
    # Khối "Agent cần bạn chốt": câu hỏi, lý do, nhận xét soạn sẵn; issue mang label need: confirm
    conf = run["confirm"]
    assert conf["gate"] == "g_solution_review" and conf["question"] and conf["reasons"] and conf["draft"]
    iss = next(i for i in c.get(f"{W}/issues").json() if i["number"] == 12)
    assert iss["needsConfirm"] and "need: confirm" in iss["labels"]
    assert any(a["kind"] == "review" for a in run["artifacts"])  # bản review A8 soạn sẵn
    # Nút "yêu cầu sửa" của UI gửi reject: cổng H4 hiểu là change_request
    assert c.post(f"{W}/issues/12/gates/g_solution_review", json={"decision": "reject", "actor": "lan", "comment": "Đổi hướng"}).status_code == 204
    assert c.get(f"{W}/issues/12/run").json()["currentNode"] == "g_solution_review"
    for gate, actor in [("g_solution_review", "lan"), ("g3_peer_review", "chi")]:
        assert c.post(f"{W}/issues/12/gates/{gate}", json={"decision": "approve", "actor": actor}).status_code == 204
    assert c.get(f"{W}/issues/12").json()["status"] == "Need test"
    assert c.post(f"{W}/issues/12/run", json={"actor": "binh"}).status_code == 204
    assert c.post(f"{W}/issues/12/gates/g4_test_signoff", json={"decision": "approve", "actor": "binh"}).status_code == 204
    assert c.get(f"{W}/issues/12/run").json()["currentNode"] == "g_evidence"  # Lead duyệt evidence mới Done
    assert c.post(f"{W}/issues/12/gates/g_evidence", json={"decision": "approve", "actor": "lan"}).status_code == 204
    issue = c.get(f"{W}/issues/12").json()
    assert issue["status"] == "Done" and c.get(f"{W}/issues/12/run").json()["status"] == "done"


def test_workflow_export_for_diagram(c):
    wf = c.get(f"{W}/workflows/task").json()
    nodes = {n["id"]: n for n in wf["nodes"]}
    assert {"dev_run", "debate_solution", "g_solution_review", "build_evidence", "done"} <= set(nodes)
    assert nodes["debate_code"]["kind"] == "debate" and nodes["debate_code"]["judge"] == "Debate Moderator"
    assert nodes["g3_peer_review"]["kind"] == "escalation"


def test_project_gates_on_ui_when_not_auto_approved():
    c = TestClient(create_app(":memory:", auto_approve_project=False, project=MANUAL))
    runs = c.get(f"{W}/project-runs").json()
    assert len(runs) == 1 and runs[0]["gate"] == "g1_requirements" and runs[0]["waitingRole"] == "pm"
    assert runs[0]["draft"].startswith("Kết quả:") and "requirements" in runs[0]["shows"]
    assert runs[0]["escalation"] and runs[0]["debateRound"] == 1
    rid = runs[0]["id"]
    assert c.get(f"{W}/project-runs/{rid}/data/requirements").status_code == 200
    assert c.get(f"{W}/issues").json() == []
    # Dev không được duyệt H1; PM gửi Change request quay lại BA sửa
    assert c.post(f"{W}/project-runs/{rid}/gates/g1_requirements", json={"decision": "approve", "actor": "an"}).status_code == 403
    assert c.post(f"{W}/project-runs/{rid}/gates/g1_requirements", json={"decision": "reject", "actor": "mai", "comment": "Thiếu AC"}).status_code == 204
    assert c.get(f"{W}/project-runs").json()[0]["gate"] == "g1_requirements"
    assert c.post(f"{W}/project-runs/{rid}/gates/g1_requirements", json={"decision": "approve", "actor": "mai"}).status_code == 204
    assert c.get(f"{W}/project-runs").json()[0]["gate"] == "g1b_plan"
    assert c.post(f"{W}/project-runs/{rid}/gates/g1b_plan", json={"decision": "approve", "actor": "lan"}).status_code == 204
    assert c.get(f"{W}/project-runs").json()[0]["stage"] == "issues_created"
    assert [i["number"] for i in c.get(f"{W}/issues").json()] == [12]


def test_run_exposes_debate_minutes_for_ui():
    """UI xem được biên bản debate: từng vòng, agent nào đồng ý/phản đối, điểm nêu ra, kết luận trọng tài."""
    auto = TestClient(create_app(":memory:"))
    run = auto.get(f"{W}/issues/12/run").json()
    ds = {d["nodeId"]: d for d in run["debates"]}
    assert set(ds) == {"debate_solution", "debate_code", "debate_test"}
    d = ds["debate_solution"]
    assert d["outcome"] == "consensus" and d["question"] and d["rounds"]
    sp = d["rounds"][0]["speeches"]
    assert sp and all(s["stance"] in ("agree", "object") and s["agent"] for s in sp)
    assert d["rounds"][0]["judgement"]["summary"]
    assert run["confirm"]["gate"] == "g_evidence" and "evidenceUrl" in run["confirm"]


def test_bug_issues_show_as_own_issues_linked_to_parent():
    """Bug tester log hiện như issue riêng: type bug, link issue gốc, MR sửa bug, trạng thái theo vòng sửa."""
    from server import mapping
    from src.engine.core import Engine
    from src.engine.runners import HAPPY_PATH, FakeSkillRunner
    from tests.test_engine import PROJECT, SOURCE

    eng = Engine(":memory:")
    view = eng.start("project", {"project": PROJECT, "source": SOURCE}, runner="fake-happy")
    d = eng.data(view.run_id)
    inputs = {"project": d["project"], "task": d["tasks"]["tasks"][0], "issue": d["issues"]["issues"][0],
              "assignment": d["assignments"]["assignments"][0], "spec": d["spec"]}
    calls = {"n": 0}

    def judge(dd):
        calls["n"] += 1
        out = HAPPY_PATH["debate-judge"](dd)
        return {**out, "recommendation": "change_request", "summary": "Case fail là bug thật, cần log bug và sửa."} if calls["n"] == 3 else out

    happy = {k: v for k, v in HAPPY_PATH.items() if k != "execute-tests"}
    eng.runners["bug"] = FakeSkillRunner({**happy, "debate-judge": judge})
    task = eng.start("task", inputs, runner="bug")
    bugs = mapping.bug_issues(eng.view(task.run_id), eng.data(task.run_id))
    parent = inputs["issue"]["number"]
    assert bugs and all(b["type"] == "bug" and b["parent"] == parent and "type: bug" in b["labels"] for b in bugs)
    assert all(b["status"] in ("In progress", "In review", "Need test", "Testing", "Done") for b in bugs)


def test_gate_without_actor_needs_role(c):
    """Cổng không gán người (vd budget_limit, skill_failed của task) chỉ người đúng role được bấm: dev không nâng được trần chi phí."""
    p = c.app.state.project
    rid = p.run_id(12)
    view = p.engine.view(rid)
    view.waiting = {"gate": "budget_limit", "mode": "approval", "role": "lead", "actor": None, "options": ["approve", "reject"]}
    p.engine.view = lambda r, _v=view: _v
    with pytest.raises(Exception) as e:
        p._check_waiting(12, "an", "budget_limit")
    assert getattr(e.value, "status_code", None) == 403
    assert p._check_waiting(12, "lan", "budget_limit")["gate"] == "budget_limit"
