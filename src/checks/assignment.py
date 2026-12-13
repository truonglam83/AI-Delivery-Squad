"""Check cho Assigner: chia đều và đúng role."""

from __future__ import annotations

from src.contracts.artifacts import AssignmentPlan


def assignment_valid(output: AssignmentPlan, inputs: dict) -> list[str]:
    project = inputs.get("project")
    issues = inputs.get("issues")
    errors: list[str] = []
    if project is not None:
        devs, testers = set(project.logins("dev")), set(project.logins("tester"))
        reviewers = devs | set(project.logins("lead"))
        for a in output.assignments:
            if a.developer not in devs:
                errors.append(f"{a.task_id}: {a.developer} không phải dev")
            if a.tester not in testers:
                errors.append(f"{a.task_id}: {a.tester} không phải tester")
            if a.reviewer not in reviewers:
                errors.append(f"{a.task_id}: {a.reviewer} không phải dev hoặc lead")
    if issues is not None:
        want = {i.task_id for i in issues.issues}
        got = {a.task_id for a in output.assignments}
        errors += [f"{t} chưa được giao" for t in sorted(want - got)]
    return errors


def assignment_balanced(output: AssignmentPlan, inputs: dict) -> list[str]:
    """Chênh lệch tải giữa các dev không vượt quá task lớn nhất (8 point)."""
    project = inputs.get("project")
    if project is None:
        return []
    loads = [output.load_points.get(d, 0) for d in project.logins("dev")]
    if loads and max(loads) - min(loads) > 8:
        return [f"tải dev lệch quá 8 point: {dict(zip(project.logins('dev'), loads))}"]
    return []


def rebalance_valid(output, inputs) -> list[str]:
    """W3: chỉ chuyển task Todo, người nhận không nghỉ và khác reviewer."""
    snap = inputs["snapshot"]
    reviewer = {a.task_id: a.reviewer for a in inputs["assignments"].assignments}
    errors = []
    for m in output.moves:
        if snap.statuses.get(m.task_id, "todo") != "todo":
            errors.append(f"{m.task_id} đang {snap.statuses[m.task_id]}, chỉ được chuyển task Todo")
        if m.to_dev in snap.absent:
            errors.append(f"{m.task_id} chuyển cho {m.to_dev} đang nghỉ")
        if reviewer.get(m.task_id) == m.to_dev:
            errors.append(f"{m.task_id} chuyển cho chính reviewer {m.to_dev}")
    return errors
