"""GitHub là nguồn sự thật: mọi kết quả cần người đọc (hướng xử lý, review, nhận xét ở cổng, kết quả test)
được post thành comment lên issue hoặc MR. Workspace chỉ hiện tóm tắt và link tới comment.

Engine gọi `post_node_result` sau mỗi node có `post_to` trong workflow.
"""

from __future__ import annotations

from pydantic import BaseModel

from src.contracts.artifacts import (
    GateDecision, PostedComment, ReviewResult, RootCauseReport, SolutionProposal, TestReport, TestRunResult, TestSuite,
    VersionImpact, BugFixVerification,
)
from src.workers.context import WorkerContext

DECISION_LABEL = {"approve": "Approve", "change_request": "Change request", "reject": "Reject"}
RESULT_ICON = {"pass": "✅", "fail": "❌", "blocked": "⛔"}


def _solution(v: SolutionProposal) -> tuple[str, str]:
    files = "\n".join(f"| `{f.path}` | {f.change} | {f.reason} |" for f in v.files)
    body = (f"{v.message}\n\n<details><summary>Chi tiết hướng xử lý</summary>\n\n{v.approach}\n\n"
            f"| File | Thay đổi | Lý do |\n|---|---|---|\n{files}\n\n"
            f"Mức ảnh hưởng: **{v.impact}** ({'; '.join(v.impact_reasons)})\n</details>")
    return body, f"Đề xuất hướng xử lý {v.task_id}, ảnh hưởng {v.impact}, {len(v.files)} file"


def _decision(v: GateDecision) -> tuple[str, str]:
    label = DECISION_LABEL[v.decision]
    body = f"**Kết quả: {label}**\n\n{v.comment}".rstrip()
    first = next((ln.strip() for ln in v.comment.splitlines()[1:] if ln.strip()), "")
    return body, f"{label} bởi @{v.actor}" + (f"\n{first[:120]}" if first else "")


def _review(v: ReviewResult) -> tuple[str, str]:
    rows = "\n".join(f"- **{f.severity}** `{f.file}{':' + str(f.line) if f.line else ''}`: {f.problem} → {f.fix}"
                     for f in v.findings)
    body = f"**Sub-agent review: {v.status}**\n\n{v.summary}" + (f"\n\n{rows}" if rows else "")
    blockers = sum(1 for f in v.findings if f.severity == "blocker")
    return body, f"Sub-agent review {v.status}, {blockers} lỗi chặn"


def _test_run(v: TestRunResult) -> tuple[str, str]:
    rows = "\n".join(
        f"| {e.case_id} | {RESULT_ICON[e.result]} {e.result} | {e.actual} | "
        + " ".join(f"[ảnh {i}]({s})" for i, s in enumerate(e.screenshots, 1)) + " |"
        for e in v.executions)
    body = f"**Kết quả test: {v.verdict}**\n\n| Case | Kết quả | Thực tế | Evidence |\n|---|---|---|---|\n{rows}"
    fails = sum(1 for e in v.executions if e.result != "pass")
    return body, f"Test {v.verdict}: {len(v.executions) - fails}/{len(v.executions)} case pass"


def _report(v: TestReport) -> tuple[str, str]:
    body = f"**File test case:** [{v.task_id}-testcase.xlsx]({v.report_xlsx}) ({v.case_count} case, {v.screenshot_count} ảnh)"
    return body, f"Xuất file xlsx test case, {v.case_count} case"


def _suite(v: TestSuite) -> tuple[str, str]:
    rows = "\n".join(f"| {c.id} | {', '.join(c.ac_ids)} | {c.title} | {c.technique} | {'<br>'.join(c.steps)} | {c.expected} |"
                     for c in v.cases)
    body = (f"**Test case dạng spec cho {v.task_id}** ({len(v.cases)} case)\n\n"
            f"| ID | AC | Tiêu đề | Kỹ thuật | Các bước | Mong đợi |\n|---|---|---|---|---|---|\n{rows}")
    return body, f"Test case dạng spec: {len(v.cases)} case"


def _root_cause(v: RootCauseReport) -> tuple[str, str]:
    rows = "\n".join(f"- **{c.bug_id}** `{c.file}:{c.line}` ({c.function}): {c.why}"
                     + (f" Cùng lỗi: {', '.join(c.same_pattern)}." if c.same_pattern else "") for c in v.causes)
    return f"**Nguyên nhân gốc**\n\n{rows}", f"Nguyên nhân gốc của {len(v.causes)} bug"


VERDICT = {"none": "không ảnh hưởng", "minor": "sửa nhỏ", "rework": "làm lại"}


def _impact(v: VersionImpact) -> tuple[str, str]:
    body = (f"**Ảnh hưởng của tài liệu v{v.new_version}: {VERDICT[v.verdict]}**\n\n{v.reason}"
            + (f"\n\nĐoạn đổi: {', '.join(v.diff_refs)} · AC: {', '.join(v.touched_acs)}" if v.diff_refs else "")
            + (f"\n\nCode phải đổi: {', '.join(f'`{c}`' for c in v.code_to_change)}" if v.code_to_change else ""))
    return body, f"Tài liệu v{v.new_version}: {VERDICT[v.verdict]}"


FIX_ICON = {"fixed": "✅", "still_failing": "❌", "blocked": "⛔"}


def _bug_fix(v: BugFixVerification) -> tuple[str, str]:
    if not v.checks:
        return "**Kiểm lại bug:** lần test đầu, chưa có bug vòng trước.", "Chưa có bug vòng trước"
    rows = "\n".join(f"| #{c.bug_number} | {c.case_id} | {FIX_ICON[c.result]} {c.result} | "
                     + " ".join(f"[ảnh {i}]({u})" for i, u in enumerate(c.screenshots, 1)) + " |" for c in v.checks)
    fixed = sum(1 for c in v.checks if c.result == "fixed")
    body = (f"**Kiểm lại bug: {fixed}/{len(v.checks)} đã sửa**\n\n| Bug | Case | Kết quả | Evidence |\n|---|---|---|---|\n{rows}"
            f"\n\nCase hồi quy đã chạy lại: {', '.join(v.regression_cases)}")
    return body, f"Kiểm lại bug: {fixed}/{len(v.checks)} đã sửa"


FORMATTERS = {BugFixVerification: _bug_fix, RootCauseReport: _root_cause, VersionImpact: _impact, TestSuite: _suite, SolutionProposal: _solution, GateDecision: _decision, ReviewResult: _review,
              TestRunResult: _test_run, TestReport: _report}


def format_comment(value: BaseModel) -> tuple[str, str]:
    """Trả (body markdown, summary ≤ 3 dòng)."""
    fn = FORMATTERS.get(type(value))
    if fn is None:
        return f"```json\n{value.model_dump_json(indent=2)}\n```", type(value).__name__
    return fn(value)


def post_node_result(node_id: str, target: str, number: int, value: BaseModel, ctx: WorkerContext) -> PostedComment:
    if ctx.github is None:
        raise RuntimeError("Cần GitHub client để post comment")
    body, summary = format_comment(value)
    url = ctx.github.comment(number, f"{body}\n\n<sub>AI Delivery Squad · {node_id}</sub>")
    return PostedComment(node_id=node_id, target=target, number=number, comment_url=url, summary=summary)
