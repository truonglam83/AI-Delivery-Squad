"""W2 GitHub Sync: mọi thao tác ghi lên GitHub đi qua đây để dễ log và test."""

from __future__ import annotations

from src.contracts.artifacts import (
    BugIssueSet, CloseResult, IssueSet, MergeResult, PublishedBug, PublishedIssue, ReviewRequest,
    PullRequestRef, TaskPlan,
)
from src.workers.context import WorkerContext


def _gh(ctx: WorkerContext):
    if ctx is None or ctx.github is None:
        raise RuntimeError("Worker GitHub cần ctx.github")
    return ctx.github


def _task_body(t) -> str:
    dod = "\n".join(f"- [ ] {d}" for d in t.definition_of_done)
    deps = ", ".join(t.depends_on) or "không"
    return (f"**{t.id}** · layer `{t.layer}` · {t.estimate_points} point\n\n{t.description}\n\n"
            f"**Stories:** {', '.join(t.story_ids)}\n**AC:** {', '.join(t.ac_ids)}\n"
            f"**Phụ thuộc:** {deps}\n\n### Definition of done\n{dod}\n")


def publish_issues(inputs: dict, ctx: WorkerContext) -> IssueSet:
    gh, plan = _gh(ctx), inputs["tasks"]
    assert isinstance(plan, TaskPlan)
    todo = ctx.status_labels.get("todo", "status: Todo")
    out = []
    for t in plan.tasks:
        labels = [todo, ctx.type_labels["task"], f"layer: {t.layer}"]
        number, url = gh.create_issue(f"[{t.id}] {t.title}", _task_body(t), labels)
        out.append(PublishedIssue(task_id=t.id, number=number, url=url, labels=labels))
    return IssueSet(issues=out)


def open_pull_request(inputs: dict, ctx: WorkerContext) -> PullRequestRef:
    gh, impl, issue, assignment = _gh(ctx), inputs["implementation"], inputs["issue"], inputs["assignment"]
    existing = gh.find_open_pr(impl.branch)
    if existing:
        number, url = existing
        created = False
    else:
        body = f"Refs #{issue.number}\n\n{impl.summary}\n\nTest: `{impl.test_command}`"
        number, url = gh.open_pr(impl.branch, f"[{impl.task_id}] {impl.summary[:80]}", body, ctx.base_branch)
        created = True
    gh.assign(number, [assignment.developer])  # dev của task duyệt code ngay trên MR (H5)
    return PullRequestRef(number=number, url=url, head_branch=impl.branch, created=created)


def request_review(inputs: dict, ctx: WorkerContext) -> ReviewRequest:
    """Chỉ chạy sau khi AI review đạt: add reviewer (đã chia sẵn, khác người code) vào MR."""
    pr, assignment = inputs["pull_request"], inputs["assignment"]
    _gh(ctx).request_review(pr.number, [assignment.reviewer])
    return ReviewRequest(pr_number=pr.number, reviewer=assignment.reviewer, author=assignment.developer)


def merge_pull_request(inputs: dict, ctx: WorkerContext) -> MergeResult:
    """Merge MR sau H6, rồi assign tester vào issue (engine đổi label sang Need test)."""
    gh, pr, issue, assignment = _gh(ctx), inputs["pull_request"], inputs["issue"], inputs["assignment"]
    sha = gh.merge_pr(pr.number)
    gh.assign(issue.number, [assignment.tester])
    return MergeResult(pr_number=pr.number, merge_sha=sha, tester=assignment.tester)


def publish_bugs(inputs: dict, ctx: WorkerContext) -> BugIssueSet:
    gh, run = _gh(ctx), inputs["test_run"]
    out = []
    for b in run.bug_drafts:
        # Repo cá nhân không có GitHub issue type, nên loại và mức độ phân biệt bằng label
        labels = [ctx.status_labels.get("todo", "status: Todo"), ctx.type_labels["bug"], f"severity: {b.severity}"]
        steps = "\n".join(f"{i}. {s}" for i, s in enumerate(b.steps_to_reproduce, 1))
        body = (f"Bug của #{b.parent_issue} · test case {b.case_id} · mức {b.severity}\n\n"
                f"### Các bước\n{steps}\n\n**Mong đợi:** {b.expected}\n**Thực tế:** {b.actual}\n\n"
                f"### Bằng chứng\n```\n{b.evidence}\n```\n")
        number, url = gh.create_issue(f"[{b.id}] {b.title}", body, labels)
        out.append(PublishedBug(bug_id=b.id, number=number, url=url, parent_issue=b.parent_issue))
    return BugIssueSet(bugs=out)


def close_issue(inputs: dict, ctx: WorkerContext) -> CloseResult:
    from src.checks.testing import done_verified

    errors = done_verified(None, inputs)
    if errors:
        raise RuntimeError("Không đóng issue: " + "; ".join(errors))
    gh, issue, bugs = _gh(ctx), inputs["issue"], inputs.get("bugs")
    closed = []
    for b in (bugs.bugs if bugs else []):
        gh.close_issue(b.number, f"Đã sửa và test lại pass trong #{issue.number}")
        closed.append(b.number)
    gh.close_issue(issue.number, "Tester xác nhận pass toàn bộ test case")
    return CloseResult(issue_number=issue.number, closed_bugs=closed)
