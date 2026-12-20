"""Contract tự chặn output sai luật, check script bắt lỗi chéo với input."""

from datetime import datetime

import pytest
from pydantic import ValidationError

from src.checks import code, testing
from src.contracts.artifacts import (
    REVIEW_CRITERIA_MAX, Assignment, BugIssueSet, DebateRound, ImplementationResult, IssueSet,
    Member, Objection, ProjectConfig, PublishedBug, PublishedIssue, ReviewResult, Task, TaskPlan,
    TestCodeResult, TestRunResult, TestSuite,
)
from src.workers import assign, github_ops
from src.workers.context import WorkerContext


def task(tid="TASK-001", points=3, deps=(), acs=("AC-001", "AC-002")):
    return Task(id=tid, title=f"Làm {tid}", description="Mô tả đủ dài", layer="be", story_ids=["US-001"],
                ac_ids=list(acs), estimate_points=points, depends_on=list(deps), definition_of_done=["Có test"])


def full_scores(**over):
    s = dict(REVIEW_CRITERIA_MAX)
    s.update(over)
    return s


def test_review_status_must_follow_rule():
    ReviewResult(status="PASSED", scores=full_scores(), score=100, summary="Đạt toàn bộ tiêu chí")
    with pytest.raises(ValidationError, match="status sai"):
        ReviewResult(status="PASSED", scores=full_scores(**{"REV-FNC-03": 0}), score=80, summary="Thiếu nghiệp vụ")
    with pytest.raises(ValidationError, match="tổng"):
        ReviewResult(status="PASSED", scores=full_scores(), score=95, summary="Cộng sai điểm")


def test_review_blocker_forces_failed():
    finding = {"criterion_id": "REV-BVA-04", "severity": "blocker", "file": "a.py", "problem": "Không chặn âm",
               "evidence": "pass", "fix": "Ném ValueError"}
    with pytest.raises(ValidationError):
        ReviewResult(status="PASSED", scores=full_scores(), score=100, findings=[finding], summary="Có blocker")


def test_task_plan_rejects_cycles():
    with pytest.raises(ValidationError, match="Vòng phụ thuộc"):
        TaskPlan(tasks=[task("TASK-001", deps=["TASK-002"]), task("TASK-002", deps=["TASK-001"])])


def test_four_eyes_rule():
    with pytest.raises(ValidationError, match="reviewer"):
        Assignment(task_id="TASK-001", issue_number=1, developer="an", tester="binh", reviewer="an", lead="lan")


def test_debate_cannot_agree_with_open_blocker():
    o = Objection(target_id="US-001", issue="Vượt phạm vi", proposal="Bỏ story", severity="blocker")
    with pytest.raises(ValidationError):
        DebateRound(round=1, objections=[o], consensus=True)


def test_bug_fix_needs_root_cause():
    base = dict(task_id="TASK-001", branch="task/TASK-001-x", commits=["abc1234 fix"], files_changed=["a.py"],
                tests_added=["t::x"], test_command="pytest", test_passed=True, ac_evidence={}, summary="Sửa bug âm",
                message="Dear @chi,\nĐã sửa bug âm.\nThanks,\nAn")
    with pytest.raises(ValidationError, match="nguyên nhân gốc"):
        ImplementationResult(**base, fixed_bugs=[40])
    ImplementationResult(**base, fixed_bugs=[40], root_causes={40: "Thiếu validate đầu vào"})


def test_failed_run_needs_bug_draft():
    ex = [{"case_id": "TC-001", "result": "fail", "actual": "500", "evidence": "HTTP 500", "screenshots": ["shots/TC-001.png"]}]
    with pytest.raises(ValidationError, match="bug draft"):
        TestRunResult(task_id="TASK-001", executions=ex, verdict="fail")
    with pytest.raises(ValidationError, match="verdict"):
        TestRunResult(task_id="TASK-001", executions=ex, verdict="pass")


def test_suite_must_cover_task_ac():
    suite = TestSuite(task_id="TASK-001", cases=[{"id": "TC-001", "ac_ids": ["AC-001"], "title": "Biên dưới",
                      "technique": "boundary", "steps": ["gọi API"], "expected": "200", "priority": "p0"}])
    assert testing.suite_covers_task_ac(suite, {"task": task()}) == ["AC-002 chưa có test case"]


def test_dev_agent_cannot_touch_tests():
    tc = TestCodeResult(task_id="TASK-001", branch="task/x", test_files=["tests/test_a.py"],
                        case_map={"TC-001": "tests/test_a.py::t"}, red_before_code=True, commit="abc1234")
    impl = ImplementationResult(task_id="TASK-001", branch="task/x", commits=["abc1234 x"],
                                files_changed=["src/a.py", "tests/test_a.py"], tests_added=["x"], test_command="pytest",
                                test_passed=True, ac_evidence={"AC-001": "t", "AC-002": "t"}, summary="Code xong task",
                                message="Dear @chi,\nMR làm task 1.\nThanks,\nAn")
    assert code.implementation_keeps_tests(impl, {"test_code": tc})


def project(devs=("an", "chi"), lead=("lan",)):
    members = [Member(login=d, role="dev") for d in devs] + [Member(login=l, role="lead") for l in lead]
    members.append(Member(login="binh", role="tester"))
    return ProjectConfig(name="Demo", repo="org/repo", members=members)


def test_assigner_balances_and_keeps_four_eyes():
    plan = TaskPlan(tasks=[task("TASK-001", 8), task("TASK-002", 5), task("TASK-003", 3), task("TASK-004", 2)])
    issues = IssueSet(issues=[PublishedIssue(task_id=t.id, number=i + 1, url="u") for i, t in enumerate(plan.tasks)])
    result = assign.plan(project(), plan, issues)
    assert all(a.reviewer != a.developer for a in result.assignments)
    assert {a.lead for a in result.assignments} == {"lan"}
    two = assign.plan(project(lead=("lan", "minh")), plan, issues)
    by_lead = {}
    for a in two.assignments:
        by_lead[a.lead] = by_lead.get(a.lead, 0) + next(t.estimate_points for t in plan.tasks if t.id == a.task_id)
    assert set(by_lead) == {"lan", "minh"} and abs(by_lead["lan"] - by_lead["minh"]) <= 8
    loads = result.load_points
    assert max(loads.values()) - min(loads.values()) <= 8
    assert sum(loads.values()) == 18


def test_assigner_needs_second_reviewer():
    plan = TaskPlan(tasks=[task()])
    issues = IssueSet(issues=[PublishedIssue(task_id="TASK-001", number=1, url="u")])
    with pytest.raises(ValueError, match="ít nhất 1 lead"):
        assign.plan(project(devs=("an",), lead=()), plan, issues)
    a = assign.plan(project(devs=("an",), lead=("lan",)), plan, issues).assignments[0]
    assert a.reviewer == "lan" and a.lead == "lan"


class FakeGitHub:
    def __init__(self):
        self.closed = []

    def close_issue(self, number, comment):
        self.closed.append(number)


def test_done_only_when_last_run_passes():
    gh = FakeGitHub()
    ctx = WorkerContext(github=gh)
    issue = PublishedIssue(task_id="TASK-001", number=12, url="u")
    failing = TestRunResult(task_id="TASK-001", verdict="fail",
                            executions=[{"case_id": "TC-001", "result": "fail", "actual": "500", "evidence": "HTTP 500", "screenshots": ["shots/TC-001.png"]}],
                            bug_drafts=[{"id": "BUG-001", "parent_issue": 12, "case_id": "TC-001", "title": "Lỗi 500",
                                         "severity": "major", "steps_to_reproduce": ["gọi"], "expected": "400",
                                         "actual": "500", "evidence": "HTTP 500"}])
    with pytest.raises(RuntimeError, match="Không đóng issue"):
        github_ops.close_issue({"issue": issue, "test_run": failing}, ctx)
    passing = TestRunResult(task_id="TASK-001", verdict="pass",
                            executions=[{"case_id": "TC-001", "result": "pass", "actual": "400", "evidence": "HTTP 400", "screenshots": ["shots/TC-001.png"]}])
    bugs = BugIssueSet(bugs=[PublishedBug(bug_id="BUG-001", number=40, url="u", parent_issue=12)])
    result = github_ops.close_issue({"issue": issue, "test_run": passing, "bugs": bugs}, ctx)
    assert result.closed_bugs == [40] and gh.closed == [40, 12]


def test_ingest_worker_reads_samples_and_warns():
    from pathlib import Path

    from src.contracts.artifacts import DocumentSource
    from src.workers import ingest

    root = Path(__file__).resolve().parent.parent / "samples"
    bundle = ingest.run({"source": DocumentSource(paths=[str(root / "yeu_cau_tinh_thue.docx"),
                                                         str(root / "user_stories.xlsx"), "logo.png"])})
    assert len(bundle.documents) == 2
    assert "<!-- source: yeu_cau_tinh_thue.docx -->" in bundle.markdown
    assert bundle.warnings == ["Bỏ qua logo.png: định dạng .png chưa hỗ trợ"]


class RecordingGitHub:
    def __init__(self):
        self.calls = []

    def find_open_pr(self, head_branch):
        return None

    def open_pr(self, head_branch, title, body, base):
        self.calls.append(("open_pr", body, base))
        return 31, "https://example/pull/31"

    def assign(self, number, logins):
        self.calls.append(("assign", number, logins))

    def request_review(self, pr_number, logins):
        self.calls.append(("request_review", pr_number, logins))

    def comment(self, number, body):
        self.calls.append(("comment", number, body))
        return f"https://example/pull/{number}#c1"

    def merge_pr(self, pr_number):
        self.calls.append(("merge", pr_number))
        return "9f8e7d6c"


def test_mr_opens_with_author_and_reviewer_then_tester():
    from src.contracts.artifacts import Assignment, ImplementationResult, PullRequestRef

    gh = RecordingGitHub()
    ctx = WorkerContext(github=gh)
    issue = PublishedIssue(task_id="TASK-001", number=12, url="u")
    assignment = Assignment(task_id="TASK-001", issue_number=12, developer="an", tester="binh", reviewer="chi", lead="lan")
    impl = ImplementationResult.model_construct(task_id="TASK-001", branch="task/TASK-001", summary="Thêm API", message="Dear @chi,\nMR thêm API.\nThanks,\nAn",
                                                test_command="pytest")

    pr = github_ops.open_pull_request({"implementation": impl, "issue": issue, "assignment": assignment}, ctx)
    assert ("assign", 31, ["an"]) in gh.calls and ("request_review", 31, ["chi"]) in gh.calls, "MR mới có dev đã code và reviewer"
    assert "Closes" not in gh.calls[0][1] and "Refs #12" in gh.calls[0][1]
    assert gh.calls[0][2] == "develop", "MR phải vào develop"

    assert pr.created and "Dear @chi" in gh.calls[0][1]

    # lần sửa sau Change request: MR đã có, thư báo đã sửa gì được post thành comment, không đổi reviewer
    gh.find_open_pr = lambda branch: (31, "https://example/pull/31")
    n = len(gh.calls)
    pr2 = github_ops.open_pull_request({"implementation": impl, "issue": issue, "assignment": assignment}, ctx)
    assert not pr2.created and gh.calls[n:] == [("comment", 31, impl.message)]

    # Trước khi test: kéo develop vào branch (client không so được branch thì coi như đã bằng) và assign tester
    pr_ref = PullRequestRef(number=31, url="u", head_branch="b", created=True)
    synced = github_ops.sync_branch({"pull_request": pr_ref, "issue": issue, "assignment": assignment}, ctx)
    assert synced.ok and synced.tester == "binh" and gh.calls[-1] == ("assign", 12, ["binh"])

    # Merge sau H11: không assign lại tester
    n = len(gh.calls)
    merged = github_ops.merge_pull_request({"pull_request": pr_ref, "issue": issue, "assignment": assignment}, ctx)
    assert merged.merged and merged.tester == "binh" and gh.calls[n:] == [("merge", 31)]


def test_issues_and_bugs_carry_type_label():
    created = []

    class GH:
        def create_issue(self, title, body, labels):
            created.append(labels)
            return len(created), "u"

    ctx = WorkerContext(github=GH())
    plan = TaskPlan(tasks=[task()])
    github_ops.publish_issues({"tasks": plan}, ctx)
    run = TestRunResult(task_id="TASK-001", verdict="fail",
                        executions=[{"case_id": "TC-001", "result": "fail", "actual": "500", "evidence": "HTTP 500", "screenshots": ["shots/TC-001.png"]}],
                        bug_drafts=[{"id": "BUG-001", "parent_issue": 1, "case_id": "TC-001", "title": "Lỗi 500",
                                     "severity": "major", "steps_to_reproduce": ["gọi"], "expected": "400",
                                     "actual": "500", "evidence": "HTTP 500"}])
    github_ops.publish_bugs({"test_run": run}, ctx)
    assert "type: task" in created[0] and "type: bug" not in created[0]
    assert "type: bug" in created[1] and "severity: major" in created[1]


def test_gate_review_common_format():
    from datetime import datetime, timezone
    from src.contracts.artifacts import GateDecision, GateReviewDraft, parse_decision, parse_review

    assert parse_review("Kết quả: Approve\nNội dung:\nỔn, đủ AC") == ("approve", "Ổn, đủ AC")
    assert parse_decision("**Kết quả:** Change request\n**Nội dung:** sửa AC-004") == "change_request"
    assert parse_decision("Kết quả: Reject\nNội dung:\nkhách huỷ") == "reject"
    assert parse_decision("Ket qua: yêu cầu sửa\nNoi dung: thiếu case") == "change_request"
    assert parse_review("Approve\n\nNội dung:\nỔn") == ("approve", "Ổn")
    with pytest.raises(ValueError, match="Thiếu"):
        parse_decision("Mình thấy ổn")
    with pytest.raises(ValueError, match="phải là"):
        parse_decision("Kết quả: ổn\nNội dung: x")
    d = GateDecision.from_submission("g3_peer_review", "chi", "Kết quả: Change request\nNội dung:\n- thiếu test biên",
                                     datetime.now(timezone.utc))
    assert d.decision == "change_request" and d.comment == "- thiếu test biên"
    with pytest.raises(ValueError, match="khớp"):
        GateReviewDraft(gate_id="g1", recommendation="approve", text="Kết quả: Change request\nNội dung:\nDear @an,\nthiếu AC\nThanks,\nChi")
    with pytest.raises(ValueError, match="Nội dung"):
        GateReviewDraft(gate_id="g1", recommendation="approve", text="Kết quả: Approve\ntổng thể ổn, đủ AC")
    with pytest.raises(ValueError, match="Dear"):
        GateReviewDraft(gate_id="g1", recommendation="approve", text="Kết quả: Approve\nNội dung:\nTổng thể ổn, đủ AC\nThanks,\nChi")
    with pytest.raises(ValueError, match="Thanks"):
        GateReviewDraft(gate_id="g1", recommendation="approve", text="Kết quả: Approve\nNội dung:\nDear @an,\nTổng thể ổn, đủ AC")
    ok = GateReviewDraft(gate_id="g6", recommendation="approve",
                         text="Kết quả: Approve\nNội dung:\nDear @an,\n\nMình đã review MR #31, code ổn, mình merge nhé.\n\ncc @binh\n\nThanks,\nChi")
    assert ok.recommendation == "approve"
    with pytest.raises(ValueError, match="chặn"):
        GateReviewDraft(gate_id="g1", recommendation="approve", text="Kết quả: Approve\nNội dung:\nDear @an,\nổn\nThanks,\nChi",
                        findings=[{"target": "AC-004", "issue": "sai", "suggestion": "sửa", "blocking": True}])


def test_test_report_xlsx_embeds_boxed_screenshots(tmp_path):
    from openpyxl import load_workbook
    from PIL import Image
    from src.contracts.artifacts import TestExecution, TestRunResult, TestSuite
    from src.workers.context import WorkerContext
    from src.workers.test_report import export_test_report

    with pytest.raises(ValidationError, match="ảnh chụp"):
        TestExecution(case_id="TC-001", result="pass", actual="200", evidence="HTTP 200")
    shot = tmp_path / "TC-001.png"
    Image.new("RGB", (800, 400), "white").save(shot)
    suite = TestSuite(task_id="TASK-001", cases=[
        {"id": "TC-001", "ac_ids": ["AC-001"], "title": "Biên dưới", "technique": "boundary", "steps": ["nhập 0", "bấm Tính"],
         "expected": "thuế 0", "priority": "p0"},
        {"id": "TC-002", "ac_ids": ["AC-002"], "title": "Thu nhập âm", "technique": "negative", "steps": ["nhập -1"],
         "expected": "báo lỗi", "priority": "p1"}])
    run = TestRunResult(task_id="TASK-001", verdict="pass", executions=[
        {"case_id": "TC-001", "result": "pass", "actual": "thuế 0", "evidence": "HTTP 200", "screenshots": [str(shot)]},
        {"case_id": "TC-002", "result": "pass", "actual": "báo lỗi", "evidence": "HTTP 400", "screenshots": ["https://x/TC-002.png"]}])
    rep = export_test_report({"test_suite": suite, "test_run": run}, WorkerContext(evidence_dir=str(tmp_path)))
    assert rep.case_count == 2 and rep.screenshot_count == 1
    ws = load_workbook(rep.report_xlsx)["Test case"]
    assert ws["M1"].value == "Evidence" and ws["A2"].value == "TC-001" and ws["J3"].value == "pass"
    assert len(ws._images) == 1 and ws["M3"].value == "https://x/TC-002.png"


def test_solution_proposal_message_is_a_letter_to_lead():
    from src.contracts.artifacts import SolutionProposal

    base = dict(task_id="TASK-001", approach="Thêm calculator và endpoint mới cho thuế",
                files=[{"path": "src/tax.py", "change": "add", "reason": "logic"}], impact="low", impact_reasons=["ít file"])
    ok = SolutionProposal(**base, message="Dear @lam,\n\nEm định thêm calculator, nhờ anh duyệt hướng làm.\n\nThanks,\nAn")
    assert ok.message.startswith("Dear @lam")
    with pytest.raises(ValidationError, match="Dear"):
        SolutionProposal(**base, message="Em định thêm calculator, nhờ anh duyệt.\nThanks,\nAn")
    with pytest.raises(ValidationError, match="Thanks"):
        SolutionProposal(**base, message="Dear @lam,\nEm định thêm calculator, nhờ anh duyệt.\nThanks,")


def test_node_results_are_posted_to_github_with_summary():
    from datetime import datetime, timezone
    from src.contracts.artifacts import GateDecision, SolutionProposal
    from src.workers.github_comments import post_node_result

    class GH:
        posted = []

        def comment(self, number, body):
            self.posted.append((number, body))
            return f"https://github.com/org/repo/issues/{number}#issuecomment-1"

    ctx = WorkerContext(github=GH())
    sol = SolutionProposal(task_id="TASK-001", approach="Thêm calculator và endpoint mới cho thuế",
                           files=[{"path": "src/tax.py", "change": "add", "reason": "logic tính"}], impact="low",
                           impact_reasons=["ít file"],
                           message="Dear @lan,\n\nEm định thêm calculator, nhờ chị duyệt hướng làm.\n\nThanks,\nAn")
    c = post_node_result("propose_solution", "issue", 12, sol, ctx)
    assert c.comment_url.endswith("issuecomment-1") and "TASK-001" in c.summary
    assert GH.posted[0][1].startswith("Dear @lan") and "`src/tax.py`" in GH.posted[0][1]
    d = GateDecision.from_submission("g3_peer_review", "chi",
                                     "Kết quả: Change request\nNội dung:\nDear @an,\nSửa làm tròn giúp mình.\nThanks,\nChi",
                                     datetime.now(timezone.utc))
    c2 = post_node_result("g3_peer_review", "pull_request", 31, d, ctx)
    assert GH.posted[1][1].startswith("**Kết quả: Change request**") and "Change request bởi @chi" in c2.summary
    assert len(c2.summary.splitlines()) <= 3


def test_diff_documents_by_heading():
    from src.workers.diff_docs import diff

    base = "# Tính thuế\n## Bậc thuế\nBậc 1 đến 5 triệu: 5%\n## Làm tròn\nTới hàng đồng\n"
    new = "# Tính thuế\n## Bậc thuế\nBậc 1 đến 10 triệu: 5%\n## Giảm trừ\nGiảm trừ bản thân 11 triệu\n"
    d = diff(base, new, 1, 2)
    kinds = {(c.heading, c.kind) for c in d.changes}
    assert kinds == {("Tính thuế > Bậc thuế", "modify"), ("Tính thuế > Giảm trừ", "add"), ("Tính thuế > Làm tròn", "remove")}
    assert [c.ref for c in d.changes] == ["D-001", "D-002", "D-003"]
    assert diff(base, base, 1, 2).changes == []


def test_group1_contracts_and_checks():
    from src.checks import change
    from src.contracts.artifacts import ChangeRequest, DataModel, DocumentDiff, IssueSet, ReleasePlan

    with pytest.raises(ValidationError, match="xoá"):
        DataModel(tables=[{"name": "t", "is_new": False, "entity": "T", "columns": [{"name": "a", "type": "int", "nullable": False}]}],
                  migrations=[{"name": "0001_drop_a", "up": "ALTER ...", "down": "ALTER ...", "destructive": True}])
    plan = TaskPlan(tasks=[task("TASK-001", 3), task("TASK-002", 2).model_copy(update={"depends_on": ["TASK-001"]})])
    rp = ReleasePlan(waves=[{"number": 1, "goal": "Đợt một", "task_ids": ["TASK-002"], "story_ids": ["US-001"]},
                            {"number": 2, "goal": "Đợt hai", "task_ids": ["TASK-001"], "story_ids": ["US-001"]}])
    assert change.release_respects_dependencies(rp, {"tasks": plan}) == ["TASK-002 (đợt 1) đứng trước TASK-001 (đợt 2) mà nó phụ thuộc"]
    d = DocumentDiff(base_version=1, new_version=2, changes=[{"ref": "D-001", "kind": "modify", "heading": "A", "before": "x", "after": "y"},
                                                              {"ref": "D-002", "kind": "add", "heading": "B", "after": "z"}])
    cr = ChangeRequest(base_version=1, new_version=2, rework_points=0, summary="Đổi đoạn A, không ảnh hưởng",
                       requirement_changes=[{"req_id": "REQ-001", "kind": "modify", "doc_refs": ["D-001"]}],
                       affected_issues=[{"issue_number": 99, "task_id": "TASK-001", "status": "todo", "action": "update_todo"}])
    errs = change.change_request_maps_every_change(cr, {"diff": d, "issues": IssueSet(issues=[PublishedIssue(task_id="TASK-001", number=1, url="u")])})
    assert any("D-002" in e for e in errs) and any("#99" in e for e in errs)


class SyncGitHub:
    def __init__(self):
        self.calls, self.next = [], 30

    def comment(self, number, body):
        self.calls.append(("comment", number, body))
        return f"https://example/issues/{number}#c"

    def add_labels(self, number, labels):
        self.calls.append(("labels", number, labels))

    def create_issue(self, title, body, labels):
        self.next += 1
        self.calls.append(("create", self.next, title, body, labels))
        return self.next, f"https://example/issues/{self.next}"


def test_flag_affected_issues_by_status_never_reopens_done():
    from src.checks.change import every_affected_issue_synced
    from src.contracts.artifacts import ChangeRequest, DesignUpdate, IssueSet, PublishedIssue, Task

    cr = ChangeRequest(base_version=1, new_version=2, rework_points=5, summary="Đổi bậc thuế và bỏ xuất PDF",
                       requirement_changes=[{"req_id": "REQ-002", "kind": "modify", "before": "5 triệu", "after": "10 triệu", "doc_refs": ["D-001"]}],
                       affected_issues=[{"issue_number": 10, "task_id": "TASK-001", "status": "todo", "action": "update_todo", "story_ids": ["US-001"]},
                                        {"issue_number": 11, "task_id": "TASK-002", "status": "in_progress", "action": "flag_in_progress", "story_ids": ["US-001"]},
                                        {"issue_number": 12, "task_id": "TASK-003", "status": "done", "action": "new_change_request", "story_ids": ["US-002"]}])
    task = lambda i, s: {"id": f"TASK-{i:03d}", "title": "Cập nhật bậc thuế", "description": "Đổi ngưỡng bậc 1 lên 10 triệu",
                         "story_ids": [s], "ac_ids": ["AC-001"], "estimate_points": 2, "definition_of_done": ["Test pass"]}
    du = DesignUpdate.model_construct(spec=None, tasks_add=[], tasks_modify=[Task(**task(1, "US-001"))],
                                      tasks_cancel=["TASK-004"], flag_in_progress=["TASK-002"],
                                      change_request_tasks=[Task(**task(11, "US-002"))])
    issues = IssueSet(issues=[PublishedIssue(task_id=f"TASK-{i:03d}", number=9 + i, url="u") for i in range(1, 5)])
    gh = SyncGitHub()
    inputs = {"change_request": cr, "design_update": du, "issues": issues}
    out = github_ops.flag_affected_issues(inputs, WorkerContext(github=gh))
    assert [s.action for s in out.synced] == ["update_todo", "flag_in_progress", "new_change_request", "cancel"]
    assert ("labels", 11, ["doc-changed"]) in gh.calls
    created = [c for c in gh.calls if c[0] == "create"]
    assert len(created) == 1 and "change-request" in created[0][4] and "#12" in created[0][3]
    assert out.synced[2].new_issue_number == 31 and "Mô tả mới" in gh.calls[0][2]
    assert every_affected_issue_synced(out, inputs) == []


def test_rebalance_moves_only_todo_and_keeps_four_eyes():
    from src.checks.assignment import rebalance_valid
    from src.contracts.artifacts import AssignmentPlan, LoadSnapshot
    from src.workers.assign import rebalance

    proj = project(devs=("an", "binh", "chi"))
    plan = TaskPlan(tasks=[{"id": f"TASK-00{i}", "title": f"Task số {i}", "description": "mô tả đủ dài",
                            "story_ids": ["US-001"], "ac_ids": ["AC-001"], "estimate_points": p, "definition_of_done": ["xong"]}
                           for i, p in [(1, 5), (2, 3), (3, 2), (4, 8)]])
    asg = AssignmentPlan(load_points={}, assignments=[
        {"task_id": "TASK-001", "issue_number": 1, "developer": "an", "tester": "t", "reviewer": "binh", "lead": "lan"},
        {"task_id": "TASK-002", "issue_number": 2, "developer": "an", "tester": "t", "reviewer": "chi", "lead": "lan"},
        {"task_id": "TASK-003", "issue_number": 3, "developer": "an", "tester": "t", "reviewer": "binh", "lead": "lan"},
        {"task_id": "TASK-004", "issue_number": 4, "developer": "binh", "tester": "t", "reviewer": "an", "lead": "lan"}])
    snap = LoadSnapshot(absent=["an"], statuses={"TASK-001": "todo", "TASK-002": "in_progress", "TASK-003": "todo", "TASK-004": "in_progress"})
    out = rebalance(proj, plan, asg, snap)
    assert {m.task_id: m.to_dev for m in out.moves} == {"TASK-001": "chi", "TASK-003": "chi"}
    assert any("TASK-002" in x for x in out.needs_lead)
    assert out.load_before["an"] == 10 and out.load_after["an"] == 3
    assert rebalance_valid(out, {"snapshot": snap, "assignments": asg}) == []


def test_group3_contracts_and_checks():
    from src.checks import code as cc
    from src.checks import testing as tc
    from src.contracts.artifacts import (
        DocumentDiff, MigrationResult, RequirementsUpdate, RootCauseReport, SelfReviewResult, SolutionProposal,
        TestSuite, TestSuiteUpdate, VersionImpact,
    )

    case = lambda i, ac, tech="happy": {"id": f"TC-00{i}", "ac_ids": [ac], "title": "Case kiểm thử", "technique": tech,
                                        "steps": ["làm"], "expected": "đúng", "priority": "p0"}
    old = TestSuite(task_id="TASK-001", cases=[case(1, "AC-001"), case(2, "AC-002")])
    sol = SolutionProposal.model_construct(task_id="TASK-001", impact="high", files=[])
    assert tc.regression_covers_shared_files(TestSuite(task_id="TASK-001", cases=[case(1, "AC-001")]), {"test_suite": old, "solution": sol}) == [
        "TC-002 bị bỏ khỏi bộ test", "Hướng xử lý đụng phần dùng chung (impact high) mà chưa có case regression"]

    with pytest.raises(ValueError, match="vẫn còn"):
        TestSuiteUpdate(suite=old, removed=["TC-002"])
    t = task("TASK-001", 3)
    upd = RequirementsUpdate.model_construct(story_changes=[type("C", (), {"story_id": t.story_ids[0], "kind": "modify", "ac_ids": t.ac_ids})()])
    new = TestSuiteUpdate(suite=TestSuite(task_id="TASK-001", cases=[case(1, "AC-009")]), modified=["TC-001"], removed=["TC-002"])
    assert any("chưa có test case" in e for e in tc.changed_acs_have_cases(new, {"task": t, "requirements_update": upd}))

    with pytest.raises(ValueError, match="trích D-xxx"):
        VersionImpact(task_id="TASK-001", new_version=2, verdict="minor", reason="Đổi ngưỡng bậc thuế")
    diff = DocumentDiff.model_construct(new_version=2, changes=[type("D", (), {"ref": "D-001"})()])
    vi = VersionImpact(task_id="TASK-001", new_version=2, verdict="minor", diff_refs=["D-002"], touched_acs=t.ac_ids, reason="Đổi ngưỡng bậc thuế")
    assert cc.version_impact_matches_task(vi, {"task": t, "diff": diff}) == ["D-002 không có trong diff"]

    rc = RootCauseReport(task_id="TASK-001", causes=[{"bug_id": "BUG-001", "file": "app/tax.py", "line": 42, "function": "rate_for",
                                                      "why": "So sánh < thay vì <= ở biên 10 triệu", "reproduced": False}])
    run = TestRunResult.model_construct(bug_drafts=[type("B", (), {"id": "BUG-001"})(), type("B", (), {"id": "BUG-002"})()])
    assert cc.root_cause_located(rc, {"test_run": run}) == ["BUG-002 chưa có nguyên nhân gốc", "BUG-001 chưa tái hiện được, không được đoán nguyên nhân"]

    with pytest.raises(ValueError, match="mất dữ liệu"):
        MigrationResult(task_id="TASK-001", files=["migrations/001.py"], tables=["t"], up_down_up_passed=True, keeps_existing_data=False)
    sr = SelfReviewResult(task_id="TASK-001", leftovers=["print(income)"], tests_rerun_passed=True, commit="abc1234")
    assert cc.self_review_clean(sr, {}) == ["Còn print(income) trong diff"]


def test_group3_comments_on_github():
    from src.contracts.artifacts import RootCauseReport, VersionImpact
    from src.workers.github_comments import format_comment

    body, summary = format_comment(VersionImpact(task_id="TASK-001", new_version=2, verdict="rework", diff_refs=["D-001"],
                                                 touched_acs=["AC-001"], code_to_change=["app/tax.py"], reason="Đổi cách tính thuế"))
    assert summary == "Tài liệu v2: làm lại" and "`app/tax.py`" in body
    body, summary = format_comment(RootCauseReport(task_id="TASK-001", causes=[{"bug_id": "BUG-001", "file": "app/tax.py", "line": 42,
                                                   "function": "rate_for", "why": "So sánh < thay vì <= ở biên", "reproduced": True}]))
    assert "app/tax.py:42" in body and summary == "Nguyên nhân gốc của 1 bug"


def test_group4_review_subagents_block_pass():
    from src.checks.coach import review_includes_subchecks, security_findings_in_diff
    from src.contracts.artifacts import ImplementationResult, ReviewResult, SecurityReview

    sec = SecurityReview(task_id="TASK-001", findings=[{"category": "A01-access", "severity": "blocker", "file": "app/api.py", "line": 18,
                                                        "problem": "Không kiểm người gọi API", "fix": "Kiểm role"}], summary="1 lỗi phân quyền")
    impl = ImplementationResult.model_construct(files_changed=["app/tax.py"])
    assert security_findings_in_diff(sec, {"implementation": impl}) == ["app/api.py:18 không nằm trong file đã đổi"]
    passed = ReviewResult(status="PASSED", scores=full_scores(), score=100, summary="Đạt tất cả tiêu chí")
    assert review_includes_subchecks(passed, {"security": sec}) == ["Còn lỗi bảo mật blocker app/api.py:18"]


def test_group4_bugs_and_fix_verification():
    from src.checks.coach import bug_reports_match_failures, every_bug_rechecked
    from src.contracts.artifacts import BugFixVerification, BugReportSet

    bug = {"id": "BUG-001", "parent_issue": 12, "case_id": "TC-001", "title": "Lỗi 500 khi nhập 0", "severity": "major",
           "steps_to_reproduce": ["nhập 0"], "expected": "400", "actual": "500", "evidence": "HTTP 500"}
    with pytest.raises(ValueError, match="ảnh"):
        BugReportSet(task_id="TASK-001", bugs=[bug])
    reports = BugReportSet(task_id="TASK-001", bugs=[{**bug, "screenshots": ["s.png"]}])
    run = TestRunResult.model_construct(executions=[type("E", (), {"case_id": "TC-001", "result": "fail"})(),
                                                    type("E", (), {"case_id": "TC-002", "result": "blocked"})()])
    assert bug_reports_match_failures(reports, {"test_run": run, "issue": PublishedIssue(task_id="TASK-001", number=12, url="u")}) == ["TC-002 fail mà chưa có bug"]

    with pytest.raises(ValueError, match="hồi quy"):
        BugFixVerification(task_id="TASK-001", all_fixed=True, checks=[{"bug_number": 40, "case_id": "TC-001", "result": "fixed", "screenshots": ["a.png"], "evidence": "HTTP 400"}])
    v = BugFixVerification(task_id="TASK-001", all_fixed=False, regression_cases=["TC-009"],
                           checks=[{"bug_number": 40, "case_id": "TC-001", "result": "still_failing", "screenshots": ["a.png"], "evidence": "HTTP 500"}])
    bugs = BugIssueSet(bugs=[PublishedBug(bug_id="BUG-001", number=40, url="u", parent_issue=12),
                             PublishedBug(bug_id="BUG-002", number=41, url="u", parent_issue=12)])
    assert every_bug_rechecked(v, {"bugs": bugs}) == ["Bug #41 chưa được kiểm lại"]


def test_group4_skill_coach_patch_and_regression(tmp_path, monkeypatch):
    from src.checks.coach import feedback_has_examples, patch_is_small
    from src.contracts.artifacts import RegressionResult, RunFeedbackLog, SkillFeedback, SkillPatch
    from src.workers import skill_regression

    log = RunFeedbackLog(since="2026-12-12", events=[{"skill_id": "propose-solution", "kind": "change_request", "detail": "Thiếu migration",
                                                      "link": "https://x/1", "at": "2026-12-12T09:00:00+07:00"}])
    fb = SkillFeedback(since="2026-12-12", issues=[{"skill_id": "propose-solution", "pattern": "Không nêu migration khi đổi DB", "count": 2,
                                                    "cause": "skill", "examples": [{"detail": "Thiếu migration", "link": "https://x/1"},
                                                                                   {"detail": "Thiếu migration", "link": "https://x/2"}]}])
    assert feedback_has_examples(fb, {"run_log": log}) == ["propose-solution: ví dụ https://x/2 không có trong log"]
    with pytest.raises(ValueError, match="lớn hơn"):
        SkillPatch(skill_id="propose-solution", from_version="1.2.0", to_version="1.2.0", summary="Thêm bước migration",
                   changes=[{"file": "SKILL.md", "diff": "+ thêm", "reason": "Lead nhắc 3 lần", "example_links": ["https://x/1"]}])
    patch = SkillPatch(skill_id="analyze-scope", from_version="1.0.0", to_version="1.1.0", summary="Sửa skill không có lỗi",
                       changes=[{"file": "SKILL.md", "diff": "+ thêm", "reason": "Không có lý do thật", "example_links": ["https://x/1"]}])
    assert patch_is_small(patch, {"feedback": fb}) == ["analyze-scope không có lỗi lặp lại do skill gây ra trong feedback"]

    with pytest.raises(ValueError, match="liệt kê"):
        RegressionResult(skill_id="s", from_version="1.0.0", to_version="1.1.0", examples=2, better=1, same=0, worse=1)
    with pytest.raises(RuntimeError, match="skill_runner"):
        skill_regression.run({"patch": patch}, WorkerContext())


def test_bug_round_opens_new_mr_linked_to_bug_and_parent_and_parent_closes_last():
    """Bug sau khi task đã merge: MR mới từ branch riêng, link bug và issue gốc; issue gốc chỉ đóng khi mọi bug đã đóng."""
    from src.contracts.artifacts import (Assignment, BugIssueSet, ImplementationResult, MergeResult, PublishedBug,
                                         PublishedIssue, PullRequestRef)
    from src.engine.fake_github import FakeGitHub

    gh = FakeGitHub()
    ctx = WorkerContext(github=gh)
    parent, _ = gh.create_issue("[TASK-001] Tính thuế", "x", [])
    issue = PublishedIssue(task_id="TASK-001", number=parent, url="u", labels=[])
    assignment = Assignment.model_construct(task_id="TASK-001", developer="an", reviewer="chi", tester="dung")
    first_pr, _ = gh.open_pr("task/TASK-001-x", "t", "b")
    old = PullRequestRef(number=first_pr, url="u", head_branch="task/TASK-001-x", created=True)
    merge = MergeResult(pr_number=first_pr, merge_sha="abc1234", tester="dung")
    bug_no, _ = gh.create_issue("[BUG-001] Sai bậc thuế", "Bug của #12", [])
    bugs = BugIssueSet(bugs=[PublishedBug(bug_id="BUG-001", number=bug_no, url="u", parent_issue=parent)])

    def impl(branch):
        return ImplementationResult.model_construct(task_id="TASK-001", branch=branch, summary="Sửa bậc thuế", message="Dear @chi,\nSửa bug.\nThanks,\nAn",
                                                    test_command="pytest", fixed_bugs=[bug_no])
    base = {"issue": issue, "assignment": assignment, "bugs": bugs, "pull_request": old, "merge": merge}
    # đẩy tiếp lên branch đã merge thì không được
    with pytest.raises(RuntimeError, match="MR mới"):
        github_ops.open_pull_request({**base, "implementation": impl("task/TASK-001-x")}, ctx)
    assert code.bug_fix_on_new_branch(impl("task/TASK-001-x"), base)
    assert not code.bug_fix_on_new_branch(impl("bug/BUG-001-fix"), base)

    pr = github_ops.open_pull_request({**base, "implementation": impl("bug/BUG-001-fix")}, ctx)
    assert pr.created and pr.number != first_pr and pr.bug_issues == [bug_no] and pr.parent_issue == parent
    body = gh.prs[pr.number]["body"]
    assert f"#{bug_no}" in body and f"Issue gốc: #{parent}" in body and "Closes" not in body
    assert {n for n, _ in gh.comments} >= {bug_no, parent}  # bug và issue gốc đều có link MR sửa bug

    run = TestRunResult.model_construct(verdict="pass", executions=[])
    out = github_ops.close_issue({"issue": issue, "test_run": run, "bugs": bugs, "pull_request": pr}, ctx)
    assert out.closed_bugs == [bug_no]
    assert gh.issues[bug_no]["state"] == "closed" and gh.issues[parent]["state"] == "closed"
    closing = [c for n, c in gh.comments if n in (bug_no, parent)]
    assert any(f"MR #{pr.number}" in c for c in closing)
