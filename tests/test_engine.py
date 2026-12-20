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


def _gate_events(view):
    return [t for t in view.trace if t.get("event") == "gate"]


def _debates(view, node=None):
    return [t for t in view.trace if t.get("event") == "debate" and (node is None or t["node"] == node)]


def _proj(**kw):
    p = {**PROJECT, **kw}
    if "autonomy" in kw:
        p["autonomy"] = {**PROJECT.get("autonomy", {}), **kw["autonomy"]}
    return p


def test_project_happy_path_runs_without_humans_and_spawns_tasks(eng):
    """Người bấm chạy một lần: hội đồng debate đồng thuận thì mọi cổng tự qua; đầu ra cuối là Lead duyệt evidence."""
    view = eng.start("project", {"project": PROJECT, "source": SOURCE}, runner="fake-happy")
    assert view.state == "done" and view.spawns == "task"
    assert [d["node"] for d in _debates(view)] == ["debate_requirements", "debate_plan"]
    assert all(g["auto"] and g["actor"] == "engine" for g in _gate_events(view))

    kids = eng.spawn_children(view.run_id)
    assert len(kids) >= 1 and eng.spawn_children(view.run_id) == []  # không sinh lần hai
    task = kids[0]
    assert task.waiting["gate"] == "g_evidence" and task.waiting["actor"] == "lan"  # Lead review evidence
    assert all(g["auto"] for g in _gate_events(task))
    task = eng.decide(task.run_id, "approve", actor="lan")
    assert task.state == "done" and task.status == "done" and not task.waiting
    assert [d["node"] for d in _debates(task)] == ["debate_solution", "debate_code", "debate_test"]
    assert "close" in _nodes(task, "skill")
    assert any(t.get("event") == "comment" and t["node"] == "debate_code" and t["target"] == "pull_request" for t in task.trace)


def test_debate_escalates_to_human_after_max_rounds(eng):
    """Agent giả luôn phản đối: hết 2 vòng (debate_max_rounds) thì luật dự án gọi người chốt ở H1, kèm lý do."""
    view = eng.start("project", {"project": PROJECT, "source": SOURCE}, runner="fake")
    rounds = _debates(view, "debate_requirements")
    assert [r["outcome"] for r in rounds] == ["revise", "escalate"]
    assert rounds[-1]["judge_outcome"] == "revise" and "2 vòng" in rounds[-1]["reasons"][0]
    assert _nodes(view, "skill").count("ba_revise") == 1
    w = view.waiting
    assert w["gate"] == "g1_requirements" and w["mode"] == "escalation"
    assert w["escalation"] and "requirements_debate" in w["shows"]
    v = eng.data(view.run_id)["requirements_debate"]
    assert v["outcome"] == "escalate" and len(v["rounds"]) == 2 and v["unresolved"]


def test_human_feedback_starts_new_debate_cycle(eng):
    view = eng.start("project", {"project": PROJECT, "source": SOURCE}, runner="fake")
    view = eng.decide(view.run_id, "change_request", actor="mai", comment="Bổ sung AC cho thu nhập bằng 0")
    v = eng.data(view.run_id)["requirements_debate"]
    assert v["rounds"][2]["cycle"] == 2 and v["rounds"][2]["feedback_at"]  # vòng mới nghe góp ý của người
    assert view.waiting["gate"] == "g1_requirements"  # lượt 2 cũng hết 2 vòng
    assert len(v["rounds"]) == 4


def test_policy_low_confidence_escalates_even_when_judge_agrees(eng):
    view = eng.start("project", {"project": _proj(autonomy={"min_confidence": 0.95}), "source": SOURCE}, runner="fake-happy")
    d = _debates(view, "debate_requirements")[-1]
    assert d["judge_outcome"] == "consensus" and d["outcome"] == "escalate" and "Độ tin cậy" in d["reasons"][0]
    assert view.waiting["gate"] == "g1_requirements"


def test_always_human_gate_waits_and_change_request_loops_back(eng):
    proj = _proj(autonomy={"always_human": ["g_solution_review"]})
    view = eng.start("project", {"project": proj, "source": SOURCE}, runner="fake-happy")
    task = eng.spawn_children(view.run_id)[0]
    w = task.waiting
    assert w["gate"] == "g_solution_review" and w["actor"] == "lan" and any("luôn cần người" in r for r in w["escalation"])
    task = eng.decide(task.run_id, "change_request", actor="lan", comment="Tách hàm tính bậc riêng")
    assert task.waiting["gate"] == "g_solution_review"
    assert _nodes(task, "skill").count("propose_solution") == 2
    assert len(_debates(task, "debate_solution")) == 2
    dec = eng.data(task.run_id)["solution_decision"]
    assert dec["decision"] == "change_request" and dec["comment"] == "Tách hàm tính bậc riêng"
    task = eng.decide(task.run_id, "approve", actor="lan")
    assert task.waiting["gate"] == "g_evidence"
    assert eng.decide(task.run_id, "approve", actor="lan").state == "done"


def test_invalid_decision_is_rejected(eng):
    proj = _proj(autonomy={"always_human": ["g_solution_review"]})
    view = eng.start("project", {"project": proj, "source": SOURCE}, runner="fake-happy")
    task = eng.spawn_children(view.run_id)[0]
    with pytest.raises(EngineError):
        eng.decide(task.run_id, "reject", actor="lan")  # H4 chỉ có approve | change_request


def _task_inputs(eng):
    view = eng.start("project", {"project": PROJECT, "source": SOURCE}, runner="fake-happy")
    d = eng.data(view.run_id)
    return {"project": d["project"], "task": d["tasks"]["tasks"][0], "issue": d["issues"]["issues"][0],
            "assignment": d["assignments"]["assignments"][0], "spec": d["spec"]}


def test_manual_start_flags_bring_back_run_buttons(eng):
    proj = _proj(manual_task_start=True, manual_test_start=True)
    view = eng.start("project", {"project": proj, "source": SOURCE}, runner="fake-happy")
    task = eng.spawn_children(view.run_id)[0]
    assert task.waiting["gate"] == "dev_run" and task.waiting["mode"] == "trigger"
    task = eng.decide(task.run_id, actor="an")
    assert task.waiting["gate"] == "tester_run"
    task = eng.decide(task.run_id, actor="binh")
    assert task.waiting["gate"] == "g_evidence"
    assert eng.decide(task.run_id, "approve", actor="lan").state == "done"


def test_panel_changes_with_data_and_judge_invites(eng):
    """Hội đồng động: thành viên có when chỉ vào khi điều kiện đúng; dự bị vào khi trọng tài mời."""
    view = eng.start("project", {"project": PROJECT, "source": SOURCE}, runner="fake-happy")
    task = eng.spawn_children(view.run_id)[0]
    starts = {t["node"]: t for t in task.trace if t.get("event") == "debate_start"}
    impact = eng.data(task.run_id)["solution"]["impact"]
    # hội đồng tối đa 3 agent chính: Review Agent là dự bị, trọng tài mời khi thấy rủi ro bảo mật
    assert "reviewer" not in starts["debate_solution"]["panel"] and "reviewer" in starts["debate_solution"]["reserve"]
    assert all(len(t["panel"]) <= 3 for t in starts.values())
    assert starts["debate_test"]["panel"] == ["qa_runner"]  # test pass: dev và QA Designer không cần vào
    assert "qa_designer" in starts["debate_code"]["reserve"]

    def invite(d):
        return {**d, "invite": ["reviewer"]}

    eng.runners["inv"] = FakeSkillRunner({"debate-judge": invite})
    view = eng.start("project", {"project": PROJECT, "source": SOURCE}, runner="inv")
    view = eng.decide(view.run_id, "approve", actor="mai")  # H1 (agent giả luôn phản đối nên phải chốt)
    plan = [t for t in view.trace if t.get("event") == "debate_start" and t["node"] == "debate_plan"]
    assert "reviewer" not in plan[0]["panel"] and "reviewer" in plan[0]["reserve"]
    assert "reviewer" in plan[1]["panel"]


def test_failed_tests_bring_dev_into_debate_and_judge_can_send_back_as_bug(eng):
    from src.engine.runners import HAPPY_PATH

    def bug(d):
        return {**HAPPY_PATH["debate-judge"](d), "recommendation": "change_request",
                "summary": "Case TC-002 fail là bug thật của code, cần log bug và sửa."}

    happy = {k: v for k, v in HAPPY_PATH.items() if k != "execute-tests"}
    view = eng.start("project", {"project": PROJECT, "source": SOURCE}, runner="fake-happy")
    d = eng.data(view.run_id)
    inputs = {"project": d["project"], "task": d["tasks"]["tasks"][0], "issue": d["issues"]["issues"][0],
              "assignment": d["assignments"]["assignments"][0], "spec": d["spec"]}
    calls = {"n": 0}

    def judge(dd):
        calls["n"] += 1
        return bug(dd) if calls["n"] == 3 else HAPPY_PATH["debate-judge"](dd)  # debate_test lần đầu: bug thật

    eng.runners["bug"] = FakeSkillRunner({**happy, "debate-judge": judge})
    task = eng.start("task", inputs, runner="bug")
    starts = [t for t in task.trace if t.get("event") == "debate_start" and t["node"] == "debate_test"]
    assert set(starts[0]["panel"]) == {"qa_runner", "qa_designer", "dev"}
    g4 = [g for g in _gate_events(task) if g["node"] == "g4_test_signoff"]
    assert g4[0]["decision"] == "change_request" and g4[0]["auto"]
    assert "log_bugs" in _nodes(task, "skill") and "analyze_root_cause" in _nodes(task, "skill")


def test_escalation_approve_resets_loop_counter(eng):
    view = eng.start("task", _task_inputs(eng), runner="fake")  # AI review mẫu FAILED: vòng code lặp
    for _ in range(4):
        if view.waiting["gate"] == "escalate":
            break
        view = eng.decide(view.run_id, "approve", actor=view.waiting.get("actor") or "lan")
    assert view.waiting["gate"] == "escalate"
    first = _nodes(view, "skill").count("implement")
    view = eng.decide(view.run_id, "approve", actor="lan", comment="Cho thêm vòng")
    for _ in range(4):
        if view.waiting["gate"] == "escalate":
            break
        view = eng.decide(view.run_id, "approve", actor=view.waiting.get("actor") or "lan")
    assert view.waiting["gate"] == "escalate"
    assert _nodes(view, "skill").count("implement") == 2 * first


def test_evidence_pack_posted_and_always_human_can_require_verify(eng):
    view = eng.start("project", {"project": PROJECT, "source": SOURCE}, runner="fake-worker")  # worker thật gom bằng chứng
    task = eng.spawn_children(view.run_id)[0]
    ev = eng.data(task.run_id)["evidence"]
    assert ev["complete"] and ev["pr_url"] and ev["report_xlsx"] and ev["screenshots"]
    assert {d["debate_id"] for d in ev["debates"]} == {"debate_solution", "debate_code", "debate_test"}
    assert any(t.get("event") == "comment" and t["node"] == "build_evidence" for t in task.trace)

    proj = _proj(autonomy={"always_human": ["g_evidence"]})
    view = eng.start("project", {"project": proj, "source": SOURCE}, runner="fake-worker")
    task = eng.spawn_children(view.run_id)[0]
    assert task.waiting["gate"] == "g_evidence" and "evidence" in task.waiting["shows"]
    assert eng.decide(task.run_id, "approve", actor="binh").state == "done"


def test_need_confirm_label_only_while_waiting_for_a_human(eng):
    """Task dừng chờ người thì issue có label need: confirm; người chốt xong thì label được gỡ."""
    proj = _proj(autonomy={"always_human": ["g_evidence"]})
    view = eng.start("project", {"project": proj, "source": SOURCE}, runner="fake-worker")
    task = eng.spawn_children(view.run_id)[0]
    number = eng.data(task.run_id)["issue"]["number"]
    assert task.waiting["gate"] == "g_evidence"
    assert "need: confirm" in eng.github.issues[number]["labels"]
    # người cần chốt được mention trên GitHub đúng một lần, kèm link evidence
    who = task.waiting["actor"]
    mentions = [b for n, b in eng.github.comments if n == number and f"@{who} cần bạn chốt" in b]
    assert len(mentions) == 1 and "g_evidence" in mentions[0]
    eng.view(task.run_id)
    eng.decide(task.run_id, "approve", actor="binh")
    assert len([b for n, b in eng.github.comments if n == number and "cần bạn chốt" in b]) == 1
    assert "need: confirm" not in eng.github.issues[number]["labels"]
    labels = [t for t in eng.view(task.run_id).trace if t.get("event") == "label"]
    assert [t["on"] for t in labels] == [False]


def test_state_survives_restart(tmp_path):
    db = tmp_path / "e.sqlite"
    view = Engine(db).start("project", {"project": PROJECT, "source": SOURCE}, runner="fake")
    again = Engine(db)
    assert again.view(view.run_id).waiting["gate"] == "g1_requirements"
    assert again.decide(view.run_id, "approve", actor="pm").waiting["gate"] == "g1b_plan"


def test_fake_worker_runs_real_github_workers_on_fake_github():
    """Agent giả + worker thật trên GitHub giả: tạo issue, label, MR, reviewer, merge, đóng issue."""
    eng = Engine(":memory:")
    proj = yaml.safe_load((ROOT / "config" / "project.demo.yaml").read_text(encoding="utf-8"))
    view = eng.start("project", {"project": proj, "source": SOURCE}, runner="fake-worker")
    view, _ = _drive(eng, view)
    gh = eng.github
    assert view.state == "done" and len(gh.issues) >= 2
    assert all(i["labels"] == ["status: Todo", "type: task"] for i in gh.issues.values())
    task, gates = _drive(eng, eng.spawn_children(view.run_id)[0])
    # hội đồng debate đồng thuận: chỉ cổng cuối cần người (Lead duyệt evidence đã đẩy lên git)
    assert task.state == "done" and gates == ["g_evidence"]
    ev = eng.data(task.run_id)["evidence"]
    assert ev["evidence_branch"].startswith("evidence/") and ev["evidence_url"]
    assert any(c[0] == "put_file" and c[1] == ev["evidence_branch"] for c in gh.calls)
    n = eng.data(task.run_id)["issue"]["number"]
    pr = next(iter(gh.prs.values()))
    a = eng.data(task.run_id)["assignment"]
    assert pr["state"] == "merged" and pr["reviewers"] == [a["reviewer"]] and pr["assignees"] == [a["developer"]]
    assert gh.issues[n]["state"] == "closed" and a["tester"] in gh.issues[n]["assignees"]
    labels_seen = [c[2][0] for c in gh.calls if c[0] == "set_labels" and c[1] == n]
    labels_seen = [l for i, l in enumerate(labels_seen) if i == 0 or l != labels_seen[i - 1]]
    assert labels_seen[:4] == ["status: In progress", "status: In review", "status: Need test", "status: Testing"]
    assert any(num == n and "AI Delivery Squad · propose_solution" in body for num, body in gh.comments)


def test_close_refuses_when_last_test_run_failed():
    from src.engine.runners import HAPPY_PATH, MixedRunner, WorkerRunner

    eng = Engine(":memory:")
    happy = {k: v for k, v in HAPPY_PATH.items() if k != "execute-tests"}  # test mẫu còn case fail
    eng.runners["fw"] = MixedRunner(FakeSkillRunner(happy), WorkerRunner(eng.ctx), "fw")
    view, _ = _drive(eng, eng.start("project", {"project": PROJECT, "source": SOURCE}, runner="fake-happy"))
    d = eng.data(view.run_id)
    eng._graphs.clear()
    task = eng.start("task", {"project": d["project"], "task": d["tasks"]["tasks"][0], "issue": d["issues"]["issues"][0],
                              "assignment": d["assignments"]["assignments"][0], "spec": d["spec"]}, runner="fw")
    # Gói bằng chứng thấy test case chưa pass: dừng ở cổng verify, gọi tester kèm danh sách thiếu
    assert task.waiting["gate"] == "g_evidence" and task.waiting["actor"] == "lan"
    missing = eng.data(task.run_id)["evidence"]["missing"]
    assert any("chưa pass" in m for m in missing)
    # Người cố duyệt vẫn không đóng được: tool close kiểm lần chạy test cuối
    task = eng.decide(task.run_id, "approve", actor="lan")
    fails = [t for t in task.trace if t.get("event") == "failed"]
    assert fails and fails[0]["node"] == "close" and "chưa pass" in fails[0]["error"]


def test_merge_waits_for_green_ci_and_red_ci_goes_back_to_dev():
    """Agent chỉ merge khi CI xanh. CI đỏ: comment check đỏ lên MR, Dev Agent sửa trên cùng MR rồi merge lại."""
    eng = Engine(":memory:")
    eng.ctx.ci_poll_seconds = 0
    proj = yaml.safe_load((ROOT / "config" / "project.demo.yaml").read_text(encoding="utf-8"))
    view, _ = _drive(eng, eng.start("project", {"project": proj, "source": SOURCE}, runner="fake-worker"))
    gh = eng.github
    first_pr = max(gh.prs) + 1 if gh.prs else 1
    gh.ci = {n: [("pending", []), ("failure", ["lint: https://ci/1"]), ("success", [])] for n in range(1, first_pr + 30)}
    task, _ = _drive(eng, eng.spawn_children(view.run_id)[0])
    merges = [t for t in task.trace if t.get("event") == "skill" and t["node"] == "merge"]
    assert len(merges) == 2  # lần đầu CI đỏ không merge, lần sau xanh mới merge
    assert _nodes(task, "skill").count("implement") >= 2
    pr = next(n for n, p in gh.prs.items() if p["state"] == "merged")
    assert any(n == pr and "CI đỏ" in b and "lint" in b for n, b in gh.comments)
    assert task.state == "done"


def _demo_task(eng):
    proj = yaml.safe_load((ROOT / "config" / "project.demo.yaml").read_text(encoding="utf-8"))
    view, _ = _drive(eng, eng.start("project", {"project": proj, "source": SOURCE}, runner="fake-worker"))
    return eng.spawn_children(view.run_id)[0]


def test_merge_only_after_lead_approves_evidence():
    """H6 qua thì chưa merge: kéo develop vào branch, test, gói evidence; Lead duyệt ở H11 rồi mới merge và đóng issue."""
    eng = Engine(":memory:")
    task = _demo_task(eng)
    gh = eng.github
    assert task.state == "waiting" and task.waiting["gate"] == "g_evidence"
    pr_no, pr = next(iter(gh.prs.items()))
    assert pr["state"] == "open" and not any(c[0] == "merge_pr" for c in gh.calls)
    assert _nodes(task, "skill").index("sync_for_test") < _nodes(task, "skill").index("run_tests")
    assert any(c[0] == "branch_behind" and c[2] == "develop" for c in gh.calls), "test trên branch đã so với develop"
    task = eng.decide(task.run_id, "approve", actor="lan")
    assert task.state == "done" and gh.prs[pr_no]["state"] == "merged"
    order = _nodes(task, "skill")
    assert order.index("check_before_merge") < order.index("merge") < order.index("close")


def test_branch_behind_develop_sends_task_back_with_change_request():
    """Develop có commit mới trong lúc test: task bị trả về (Change request trên MR), kéo develop vào branch, review và test lại."""
    eng = Engine(":memory:")
    gh = eng.github
    # lần so đầu (sync_pr, sync_for_test) bằng develop; tới check_before_debate thì develop đã có 2 commit mới
    branch = "task/TASK-002-tax-api"  # branch mẫu của agent giả (cả hai task dùng chung)
    gh.behind = {branch: [0, 0, 2]}
    task = _demo_task(eng)
    order = _nodes(task, "skill")
    i = order.index("check_before_debate")
    assert order[i + 1] == "sync_pr" and "debate_test" not in order[:i]
    assert ("merge_base_into", branch, "develop", "updated") in gh.calls
    pr_no = next(iter(gh.prs))
    assert any(n == pr_no and "Kết quả: Change request" in b and "tụt **2** commit" in b for n, b in gh.comments)
    assert order.count("run_tests") == 2  # test lại trên code mới nhất
    assert task.waiting["gate"] == "g_evidence"


def test_conflict_when_pulling_develop_goes_back_to_dev():
    eng = Engine(":memory:")
    gh = eng.github
    branch = "task/TASK-002-tax-api"  # branch mẫu của agent giả (cả hai task dùng chung)
    gh.behind = {branch: [0, 1]}
    gh.conflicts = {branch}
    task = _demo_task(eng)
    order = _nodes(task, "skill")
    i = order.index("sync_for_test")
    assert order[i + 1] == "implement", "xung đột thì Dev Agent tự gộp develop"
    assert eng.data(task.run_id)["branch_sync"]["action"] == "conflict"
