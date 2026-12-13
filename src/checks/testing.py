"""Check cho QA: test case phủ AC, kết quả test nhất quán."""

from __future__ import annotations

from src.contracts.artifacts import TestRunResult, TestSuite


def suite_covers_task_ac(output: TestSuite, inputs: dict) -> list[str]:
    task = inputs.get("task")
    if task is None:
        return []
    errors = []
    if output.task_id != task.id:
        errors.append(f"task_id {output.task_id} không khớp task {task.id}")
    covered = {a for c in output.cases for a in c.ac_ids}
    errors += [f"{ac} chưa có test case" for ac in sorted(set(task.ac_ids) - covered)]
    errors += [f"test case tham chiếu AC ngoài task: {ac}" for ac in sorted(covered - set(task.ac_ids))]
    return errors


def suite_has_boundary_and_negative(output: TestSuite, inputs: dict) -> list[str]:
    kinds = {c.technique for c in output.cases}
    missing = {"boundary", "negative"} - kinds
    return [f"bộ test thiếu loại {k}" for k in sorted(missing)]


def run_covers_suite(output: TestRunResult, inputs: dict) -> list[str]:
    suite = inputs.get("test_suite")
    if suite is None:
        return []
    ran = {e.case_id for e in output.executions}
    expected = {c.id for c in suite.cases}
    errors = [f"{c} chưa được chạy" for c in sorted(expected - ran)]
    errors += [f"{c} không có trong bộ test" for c in sorted(ran - expected)]
    issue = inputs.get("issue")
    if issue is not None:
        errors += [f"{b.id} phải link tới issue gốc #{issue.number}" for b in output.bug_drafts if b.parent_issue != issue.number]
    return errors


def test_code_covers_suite(output, inputs: dict) -> list[str]:
    """Mọi test case (và mọi bug nếu có) phải có hàm test tự động; test phải đỏ trước khi code."""
    errors = []
    suite = inputs.get("test_suite")
    if suite is not None:
        errors += [f"{c.id} chưa có test tự động" for c in suite.cases if c.id not in output.case_map]
    bugs = inputs.get("bugs")
    if bugs is not None:
        errors += [f"{b.bug_id} chưa có test tái hiện" for b in bugs.bugs if b.bug_id not in output.case_map]
    if not output.red_before_code:
        errors.append("Test mới không đỏ trước khi code: test chưa kiểm được hành vi cần làm")
    return errors


def done_verified(output, inputs: dict) -> list[str]:
    """Chỉ DONE khi lần chạy test gần nhất pass hết (do tool kiểm, không dựa vào lời agent)."""
    run = inputs.get("test_run")
    if run is None:
        return ["Thiếu kết quả test, không được đóng issue"]
    if run.verdict != "pass":
        failed = [e.case_id for e in run.executions if e.result != "pass"]
        return [f"Lần test gần nhất còn case chưa pass: {failed}"]
    return []


def regression_covers_shared_files(output, inputs: dict) -> list[str]:
    """A4: giữ nguyên case cũ; hướng xử lý ảnh hưởng lớn thì phải có ít nhất một case hồi quy."""
    old, solution = inputs.get("test_suite"), inputs.get("solution")
    errors = []
    if old is not None:
        kept = {c.id for c in output.cases}
        errors += [f"{c.id} bị bỏ khỏi bộ test" for c in old.cases if c.id not in kept]
    if solution is not None and solution.impact == "high" and not any(c.technique == "regression" for c in output.cases):
        errors.append("Hướng xử lý đụng phần dùng chung (impact high) mà chưa có case regression")
    return errors


def changed_acs_have_cases(output, inputs: dict) -> list[str]:
    """A4 update-test-cases: AC mới hoặc sửa của task đều có case; case của AC không đổi giữ nguyên."""
    task, upd, old = inputs.get("task"), inputs.get("requirements_update"), inputs.get("test_suite")
    if task is None or upd is None:
        return []
    changed = {a for c in upd.story_changes if c.kind != "remove" and c.story_id in task.story_ids for a in c.ac_ids}
    covered = {a for c in output.suite.cases for a in c.ac_ids}
    errors = [f"{a} đổi mà chưa có test case" for a in sorted(changed & set(task.ac_ids) - covered)]
    if old is not None:
        before = {c.id: c for c in old.cases}
        for cid in output.modified:
            if cid in before and not set(before[cid].ac_ids) & changed:
                errors.append(f"{cid} thuộc AC không đổi, không được sửa")
    return errors


def repro_tests_cover_bugs(output, inputs: dict) -> list[str]:
    """A6 write-bug-repro-test: mỗi bug có một test tái hiện, đỏ trước khi sửa."""
    errors = []
    causes = inputs.get("root_causes")
    if causes is not None:
        errors += [f"{c.bug_id} chưa có test tái hiện" for c in causes.causes if c.bug_id not in output.case_map]
    if not output.red_before_code:
        errors.append("Test tái hiện không đỏ trước khi sửa: chưa tái hiện được bug")
    return errors


def e2e_covers_p0(output, inputs: dict) -> list[str]:
    suite = inputs.get("test_suite")
    errors = [f"{c.id} (p0) chưa có e2e" for c in (suite.cases if suite else []) if c.priority == "p0" and c.id not in output.case_map]
    if output.uses_fixed_sleep:
        errors.append("Còn sleep cố định, phải chờ phần tử")
    return errors
