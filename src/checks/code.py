"""Check cho Dev Agent: test xanh, đủ bằng chứng cho từng AC."""

from __future__ import annotations

from src.contracts.artifacts import ImplementationResult


def implementation_complete(output: ImplementationResult, inputs: dict) -> list[str]:
    errors = []
    if not output.test_passed:
        errors.append("test chưa pass: không được chuyển sang dev duyệt")
    task = inputs.get("task")
    if task is not None:
        if output.task_id != task.id:
            errors.append(f"task_id {output.task_id} không khớp {task.id}")
        missing = set(task.ac_ids) - set(output.ac_evidence)
        errors += [f"{ac} chưa có bằng chứng triển khai" for ac in sorted(missing)]
    return errors


def bugs_addressed(output: ImplementationResult, inputs: dict) -> list[str]:
    bugs = inputs.get("bugs")
    if bugs is None:
        return []
    missing = {b.number for b in bugs.bugs if not b.closed} - set(output.fixed_bugs)
    return [f"bug #{n} chưa được sửa" for n in sorted(missing)]


def bug_fix_on_new_branch(output: ImplementationResult, inputs: dict) -> list[str]:
    """Task đã merge mà còn bug mở: sửa bug ở branch mới để mở MR mới, không đẩy tiếp lên branch đã merge."""
    from src.workers.github_ops import merged_branch, open_bugs

    done = merged_branch(inputs)
    if done and open_bugs(inputs.get("bugs")) and output.branch == done:
        return [f"branch {done} đã merge: sửa bug ở branch mới bug/<BUG-ID>-<mô tả> để mở MR mới"]
    return []


def review_feedback_addressed(output: ImplementationResult, inputs: dict) -> list[str]:
    """Vòng sửa sau review: summary phải nhắc tới từng blocker."""
    review = inputs.get("review")
    if review is None or review.status == "PASSED":
        return []
    return [
        f"chưa giải trình blocker {f.criterion_id} tại {f.file}"
        for f in review.findings
        if f.severity == "blocker" and f.file not in output.files_changed and f.criterion_id not in output.summary
    ]


def implementation_keeps_tests(output: ImplementationResult, inputs: dict) -> list[str]:
    """Dev Agent không được sửa test do agent viết test tạo ra (chống sửa test để né lỗi)."""
    test_code = inputs.get("test_code")
    if test_code is None:
        return []
    touched = set(output.files_changed) & set(test_code.test_files)
    return [f"Dev Agent đã sửa file test {f}: phải trả về agent viết test nếu test sai" for f in sorted(touched)]


def solution_matches_task(output, inputs: dict) -> list[str]:
    task = inputs.get("task")
    if task is not None and output.task_id != task.id:
        return [f"task_id {output.task_id} không khớp {task.id}"]
    return []


def root_cause_located(output, inputs: dict) -> list[str]:
    """A5: mỗi bug có nguyên nhân gốc chỉ tới file, dòng và đã tái hiện."""
    run = inputs.get("test_run")
    bug_ids = {b.id for b in run.bug_drafts} if run is not None else set()
    found = {c.bug_id for c in output.causes}
    errors = [f"{b} chưa có nguyên nhân gốc" for b in sorted(bug_ids - found)]
    errors += [f"{c.bug_id} chưa tái hiện được, không được đoán nguyên nhân" for c in output.causes if not c.reproduced]
    return errors


def version_impact_matches_task(output, inputs: dict) -> list[str]:
    """A5: D-xxx trích ra có trong diff, AC bị chạm thuộc task."""
    task, diff = inputs.get("task"), inputs.get("diff")
    errors = []
    if task is not None:
        errors += [f"{a} không thuộc {task.id}" for a in output.touched_acs if a not in task.ac_ids]
    if diff is not None:
        refs = {c.ref for c in diff.changes}
        errors += [f"{r} không có trong diff" for r in output.diff_refs if r not in refs]
        if output.new_version != diff.new_version:
            errors.append(f"new_version {output.new_version} khác diff v{diff.new_version}")
    return errors


def migration_in_place(output, inputs: dict) -> list[str]:
    """A7: file migration nằm trong thư mục migrations và là file mới (không sửa migration đã merge)."""
    solution = inputs.get("solution")
    added = {f.path for f in solution.files if f.change == "add"} if solution is not None else None
    errors = [f"{f} không nằm trong thư mục migrations" for f in output.files if "migration" not in f.lower()]
    if added is not None:
        errors += [f"{f} không phải file mới trong hướng xử lý: không sửa migration cũ" for f in output.files if f not in added]
    return errors


def self_review_clean(output, inputs: dict) -> list[str]:
    errors = [f"Còn {x} trong diff" for x in output.leftovers]
    if not output.tests_rerun_passed:
        errors.append("Chạy lại test sau khi tự soát chưa pass")
    return errors


def implementation_follows_new_version(output, inputs: dict) -> list[str]:
    """A7 update-implementation: test theo AC mới pass, mọi AC bị chạm có bằng chứng."""
    impact = inputs.get("version_impact")
    errors = [] if output.test_passed else ["Test theo AC mới chưa pass"]
    if impact is not None:
        errors += [f"{a} đổi theo v{impact.new_version} mà chưa có bằng chứng" for a in impact.touched_acs if a not in output.ac_evidence]
    return errors
