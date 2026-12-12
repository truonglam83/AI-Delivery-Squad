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
    missing = {b.number for b in bugs.bugs} - set(output.fixed_bugs)
    return [f"bug #{n} chưa được sửa" for n in sorted(missing)]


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
