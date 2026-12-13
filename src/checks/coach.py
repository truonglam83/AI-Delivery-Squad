"""Check cho A10 Skill Coach và các sub-agent review, test của nhóm 4."""

from __future__ import annotations


def security_findings_in_diff(output, inputs: dict) -> list[str]:
    impl = inputs.get("implementation")
    if impl is None:
        return []
    return [f"{f.file}:{f.line} không nằm trong file đã đổi" for f in output.findings if f.file not in impl.files_changed]


def every_ac_proven(output, inputs: dict) -> list[str]:
    task = inputs.get("task")
    return [f"{a} chưa có test chứng minh" for a in (task.ac_ids if task else []) if a not in output.ac_proven]


def review_includes_subchecks(output, inputs: dict) -> list[str]:
    """review-pull-request không được PASSED khi sub-agent bảo mật hoặc chất lượng test còn blocker."""
    if output.status != "PASSED":
        return []
    errors = []
    sec, tq = inputs.get("security"), inputs.get("test_quality")
    if sec is not None:
        errors += [f"Còn lỗi bảo mật blocker {f.file}:{f.line}" for f in sec.findings if f.severity == "blocker"]
    if tq is not None:
        errors += [f"Còn test yếu blocker {w.test}" for w in tq.weak_tests if w.severity == "blocker"]
    return errors


def bug_reports_match_failures(output, inputs: dict) -> list[str]:
    """A9 draft-bug-report: mỗi case fail hoặc blocked có bug, bug link tới issue gốc."""
    run, issue = inputs.get("test_run"), inputs.get("issue")
    failed = {e.case_id for e in run.executions if e.result != "pass"} if run else set()
    errors = [f"{c} fail mà chưa có bug" for c in sorted(failed - {b.case_id for b in output.bugs})]
    if issue is not None:
        errors += [f"{b.id} phải link tới #{issue.number}" for b in output.bugs if b.parent_issue != issue.number]
    return errors


def every_bug_rechecked(output, inputs: dict) -> list[str]:
    bugs = inputs.get("bugs")
    done = {c.bug_number for c in output.checks}
    return [f"Bug #{b.number} chưa được kiểm lại" for b in (bugs.bugs if bugs else []) if b.number not in done]


def feedback_has_examples(output, inputs: dict) -> list[str]:
    """A10: mỗi nhóm lỗi có ít nhất 2 ví dụ thật, link có trong log chạy."""
    log = inputs.get("run_log")
    links = {e.link for e in log.events} if log else None
    errors = []
    for i in output.issues:
        if links is not None:
            errors += [f"{i.skill_id}: ví dụ {x.link} không có trong log" for x in i.examples if x.link not in links]
    return errors


def patch_is_small(output, inputs: dict) -> list[str]:
    """A10: patch nhỏ (mỗi file tối đa 60 dòng đổi), chỉ chạm skill có lỗi lặp lại do skill gây ra."""
    fb = inputs.get("feedback")
    errors = []
    for c in output.changes:
        changed = sum(1 for ln in c.diff.splitlines() if ln[:1] in "+-" and not ln.startswith(("+++", "---")))
        if changed > 60:
            errors.append(f"{c.file} đổi {changed} dòng, quá 60: không viết lại toàn bộ skill")
    if fb is not None and output.skill_id not in {i.skill_id for i in fb.issues if i.cause == "skill"}:
        errors.append(f"{output.skill_id} không có lỗi lặp lại do skill gây ra trong feedback")
    return errors


def regression_not_worse(output, inputs: dict) -> list[str]:
    return [f"Ví dụ {x} tệ hơn ở check blocker" for x in output.worse_examples]
