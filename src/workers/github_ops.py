"""W2 GitHub Sync: mọi thao tác ghi lên GitHub đi qua đây để dễ log và test."""

from __future__ import annotations

from src.contracts.artifacts import (
    BugIssueSet, CloseResult, IssueSet, MergeResult, PublishedBug, PublishedIssue,
    PullRequestRef, TaskPlan, IssueSyncResult, SyncedIssue,
)
from src.workers.context import WorkerContext


def _gh(ctx: WorkerContext):
    if ctx is None or ctx.github is None:
        raise RuntimeError("Worker GitHub cần ctx.github")
    return ctx.github


def _task_body(t) -> str:
    dod = "\n".join(f"- [ ] {d}" for d in t.definition_of_done)
    deps = ", ".join(t.depends_on) or "không"
    return (f"**{t.id}** · {t.estimate_points} point\n\n{t.description}\n\n"
            f"**Stories:** {', '.join(t.story_ids)}\n**AC:** {', '.join(t.ac_ids)}\n"
            f"**Phụ thuộc:** {deps}\n\n### Definition of done\n{dod}\n")


def publish_issues(inputs: dict, ctx: WorkerContext) -> IssueSet:
    gh, plan = _gh(ctx), inputs["tasks"]
    assert isinstance(plan, TaskPlan)
    todo = ctx.status_labels.get("todo", "status: Todo")
    out = []
    for t in plan.tasks:
        labels = [todo, ctx.type_labels["task"]]  # dev mặc định fullstack nên không gắn label layer
        number, url = gh.create_issue(f"[{t.id}] {t.title}", _task_body(t), labels)
        out.append(PublishedIssue(task_id=t.id, number=number, url=url, labels=labels))
    return IssueSet(issues=out)


def open_bugs(bugs) -> list:
    """Bug chưa đóng (bug vòng trước đã test lại pass thì đã đóng)."""
    return [b for b in (bugs.bugs if bugs else []) if not b.closed]


def merged_branch(inputs: dict) -> str | None:
    """Branch của MR đã merge gần nhất (MR task hoặc MR bug vòng trước); None nếu MR hiện tại chưa merge."""
    pr, merge = inputs.get("pull_request"), inputs.get("merge")
    return pr.head_branch if pr and merge and merge.merged and merge.pr_number == pr.number else None


def open_pull_request(inputs: dict, ctx: WorkerContext) -> PullRequestRef:
    """Mở MR cho task. Vòng sửa bug (task đã merge) thì mở MR MỚI từ branch riêng, link tới bug và issue gốc."""
    gh, impl, issue, assignment = _gh(ctx), inputs["implementation"], inputs["issue"], inputs["assignment"]
    bugs = open_bugs(inputs.get("bugs")) if merged_branch(inputs) else []
    if bugs and impl.branch == merged_branch(inputs):
        raise RuntimeError(f"Sửa bug phải mở MR mới: branch {impl.branch} đã merge, dùng branch bug/<BUG-ID>-<mô tả> tách từ {ctx.base_branch}")
    existing = gh.find_open_pr(impl.branch)
    if existing:
        number, url = existing
        created = False
        gh.comment(number, impl.message)  # lần sửa sau Change request: báo reviewer đã sửa gì, ngay trên MR
    else:
        if bugs:
            ids = ", ".join(b.bug_id for b in bugs)
            title = f"[{ids}] Sửa bug của #{issue.number}"
            head = "Sửa bug: " + ", ".join(f"#{b.number}" for b in bugs) + f"\nIssue gốc: #{issue.number}"
        else:
            title, head = f"[{impl.task_id}] {impl.summary[:80]}", f"Refs #{issue.number}"
        body = f"{head}\n\n{impl.message}\n\n---\n{impl.summary}\n\nTest: `{impl.test_command}`"
        number, url = gh.open_pr(impl.branch, title, body, ctx.base_branch)
        created = True
        for b in bugs:  # bug và issue gốc đều thấy link MR sửa bug
            gh.comment(b.number, f"MR sửa bug: {url}")
        if bugs:
            gh.comment(issue.number, f"MR sửa bug {', '.join(f'#{b.number}' for b in bugs)}: {url}")
    if created:
        gh.assign(number, [assignment.developer])  # dev đã code, được ping khi reviewer Change request
        gh.request_review(number, [assignment.reviewer])  # dev khác người code review ở H6
    return PullRequestRef(number=number, url=url, head_branch=impl.branch, created=created,
                          bug_issues=[b.number for b in bugs], parent_issue=issue.number)


def wait_for_ci(gh, pr_number: int, ctx: WorkerContext) -> tuple[str, list[str]]:
    """Chờ CI trên commit cuối của MR chạy xong. Trả (success | failure | none, check đỏ).

    Client không đọc được CI (chạy local) thì coi như không có CI. Quá ci_wait_seconds vẫn đang chạy thì dừng báo lỗi
    để người xem (engine đưa về cổng skill_failed), không merge khi chưa biết CI xanh hay đỏ."""
    import time

    if not hasattr(gh, "ci_status"):
        return "none", []
    waited = 0.0
    while True:
        state, failures = gh.ci_status(pr_number)
        if state != "pending":
            return state, failures
        if waited >= ctx.ci_wait_seconds:
            raise RuntimeError(f"CI của MR #{pr_number} chạy quá {int(ctx.ci_wait_seconds)} giây chưa xong, chưa merge")
        time.sleep(ctx.ci_poll_seconds)
        waited += ctx.ci_poll_seconds


def merge_pull_request(inputs: dict, ctx: WorkerContext) -> MergeResult:
    """Merge MR sau cổng G3 (debate đồng thuận hoặc H6), chỉ khi CI xanh; rồi assign tester (engine đổi label sang Need test).

    CI đỏ thì không merge: comment check đỏ lên MR, trả merged=false để workflow đưa về Dev Agent sửa trên cùng MR."""
    gh, pr, issue, assignment = _gh(ctx), inputs["pull_request"], inputs["issue"], inputs["assignment"]
    state, failures = wait_for_ci(gh, pr.number, ctx)
    if state == "failure":
        gh.comment(pr.number, "CI đỏ, chưa merge. Dev Agent sửa rồi push lên MR này:\n" + "\n".join(f"- {f}" for f in failures))
        return MergeResult(pr_number=pr.number, merged=False, tester=assignment.tester, ci_state="failure", ci_failures=failures)
    sha = gh.merge_pr(pr.number)
    gh.assign(issue.number, [assignment.tester])
    return MergeResult(pr_number=pr.number, merge_sha=sha, tester=assignment.tester, ci_state=state)


def publish_bugs(inputs: dict, ctx: WorkerContext) -> BugIssueSet:
    """Log bug mới thành issue riêng. Giữ bug các vòng trước: bug tester test lại thấy đã sửa thì đóng luôn."""
    gh, run, refined = _gh(ctx), inputs["test_run"], inputs.get("bug_reports")
    fixed = {c.bug_number for c in (inputs["bug_fix"].checks if inputs.get("bug_fix") else []) if c.result == "fixed"}
    pr = inputs.get("pull_request")
    out = []
    for b in (inputs["bugs"].bugs if inputs.get("bugs") else []):
        if not b.closed and b.number in fixed:
            fix = pr.number if pr and b.number in pr.bug_issues else b.fix_pr
            gh.close_issue(b.number, f"Đã sửa trong MR #{fix}, test lại pass" if fix else "Đã sửa, test lại pass")
            b = b.model_copy(update={"closed": True, "fix_pr": fix})
        out.append(b)
    for b in (refined.bugs if refined else run.bug_drafts):  # ưu tiên bug A9 đã viết lại
        # Repo cá nhân không có GitHub issue type, nên loại và mức độ phân biệt bằng label
        labels = [ctx.status_labels.get("todo", "status: Todo"), ctx.type_labels["bug"], f"severity: {b.severity}"]
        steps = "\n".join(f"{i}. {s}" for i, s in enumerate(b.steps_to_reproduce, 1))
        body = (f"Bug của #{b.parent_issue} · test case {b.case_id} · mức {b.severity}\n\n"
                f"### Các bước\n{steps}\n\n**Mong đợi:** {b.expected}\n**Thực tế:** {b.actual}\n\n"
                f"### Bằng chứng\n```\n{b.evidence}\n```\n"
                + "".join(f"\n![{b.case_id} ảnh {i}]({u})" for i, u in enumerate(b.screenshots, 1)))
        number, url = gh.create_issue(f"[{b.id}] {b.title}", body, labels)
        out.append(PublishedBug(bug_id=b.id, number=number, url=url, parent_issue=b.parent_issue))
    return BugIssueSet(bugs=out)


def close_issue(inputs: dict, ctx: WorkerContext) -> CloseResult:
    from src.checks.testing import done_verified

    errors = done_verified(None, inputs)
    if errors:
        raise RuntimeError("Không đóng issue: " + "; ".join(errors))
    gh, issue, bugs = _gh(ctx), inputs["issue"], inputs.get("bugs")
    # Issue gốc chỉ đóng khi mọi bug đã đóng: bug còn mở (vòng cuối) đóng trước, kèm MR đã sửa nó
    closed = []
    pr = inputs.get("pull_request")
    for b in open_bugs(bugs):
        fix = pr.number if pr and b.number in pr.bug_issues else b.fix_pr
        gh.close_issue(b.number, f"Đã sửa trong MR #{fix}, test lại pass" if fix else f"Đã sửa, test lại pass trong #{issue.number}")
        closed.append(b.number)
    all_bugs = [b.number for b in (bugs.bugs if bugs else [])]
    note = f" · bug đã đóng: {', '.join(f'#{n}' for n in all_bugs)}" if all_bugs else ""
    gh.close_issue(issue.number, "Tester xác nhận pass toàn bộ test case" + note)
    return CloseResult(issue_number=issue.number, closed_bugs=closed)


def _changes_text(cr) -> str:
    def row(c):
        name = c.req_id or "REQ mới"
        if c.kind == "add":
            return f"- Thêm {name}: {c.after}"
        if c.kind == "remove":
            return f"- Bỏ {name}: {c.before}"
        return f"- Sửa {name}: {c.before} → {c.after}"
    return "\n".join(row(c) for c in cr.requirement_changes) or "- Xem change request"


def flag_affected_issues(inputs: dict, ctx: WorkerContext) -> IssueSyncResult:
    """Sau khi H1 duyệt change request: báo từng issue bị ảnh hưởng theo trạng thái của nó.

    Todo: comment mô tả mới. Đang làm: thêm label doc-changed và comment, chờ A5 đề xuất lại.
    Done: không mở lại, tạo issue change request mới link tới issue cũ. Task bị bỏ: comment để Lead đóng.
    """
    gh, cr, du = _gh(ctx), inputs["change_request"], inputs["design_update"]
    v = cr.new_version
    modified = {t.id: t for t in du.tasks_modify}
    todo, kind = ctx.status_labels.get("todo", "status: Todo"), ctx.type_labels["task"]
    synced, created = [], []
    used_cr_tasks: set[str] = set()
    for a in cr.affected_issues:
        changes = _changes_text(cr)
        if a.action == "update_todo":
            t = modified.get(a.task_id)
            extra = f"\n\n### Mô tả mới\n{_task_body(t)}" if t else ""
            url = gh.comment(a.issue_number, f"Tài liệu đã lên v{v}, task chưa bắt đầu nên cập nhật theo bản mới.\n\n### Thay đổi\n{changes}{extra}")
        elif a.action == "flag_in_progress":
            gh.add_labels(a.issue_number, [ctx.doc_changed_label])
            url = gh.comment(a.issue_number, f"Tài liệu đã lên v{v} trong lúc task đang làm. Tạm dừng merge theo bản cũ, "
                                             f"A5 sẽ đề xuất lại hướng xử lý; hội đồng debate phản biện, Lead chỉ chốt khi leo thang.\n\n### Thay đổi\n{changes}")
        else:  # new_change_request: task đã Done, không mở lại
            match = next((t for t in du.change_request_tasks if t.id not in used_cr_tasks and set(t.story_ids) & set(a.story_ids)), None)
            if match:
                used_cr_tasks.add(match.id)
                title, task_id, body = f"[{match.id}] {match.title}", match.id, _task_body(match)
            else:
                title, task_id, body = f"[CR] Cập nhật {a.task_id} theo tài liệu v{v}", a.task_id, f"### Thay đổi\n{changes}\n"
            number, new_url = gh.create_issue(title, f"Change request cho #{a.issue_number} (đã Done) theo tài liệu v{v}.\n\n{body}",
                                              [todo, kind, "change-request"])
            created.append(PublishedIssue(task_id=task_id, number=number, url=new_url, labels=[todo, kind, "change-request"]))
            url = gh.comment(a.issue_number, f"Tài liệu đã lên v{v}. Task này đã Done nên không mở lại; phần đổi được làm ở #{number}.")
            synced.append(SyncedIssue(issue_number=a.issue_number, task_id=a.task_id, action=a.action, comment_url=url, new_issue_number=number))
            continue
        synced.append(SyncedIssue(issue_number=a.issue_number, task_id=a.task_id, action=a.action, comment_url=url))
    number_of = {i.task_id: i.number for i in inputs["issues"].issues} if inputs.get("issues") else {}
    for tid in du.tasks_cancel:
        if tid in number_of:
            url = gh.comment(number_of[tid], f"Tài liệu v{v} bỏ phần này. Đề xuất huỷ task, Lead xác nhận rồi đóng issue.")
            synced.append(SyncedIssue(issue_number=number_of[tid], task_id=tid, action="cancel", comment_url=url))
    for t in du.tasks_add:  # story mới đi như task bình thường: issue Todo, W3 chia việc sau
        number, url = gh.create_issue(f"[{t.id}] {t.title}", _task_body(t), [todo, kind])
        created.append(PublishedIssue(task_id=t.id, number=number, url=url, labels=[todo, kind]))
    return IssueSyncResult(new_version=v, synced=synced, created=created)
