"""W4 Test Report: ở bước chốt (sau H8 Approve) xuất file xlsx test case kèm ảnh bằng chứng đã khoanh."""

from __future__ import annotations

from pathlib import Path

from openpyxl import Workbook
from openpyxl.drawing.image import Image as XLImage
from openpyxl.styles import Alignment, Font, PatternFill

from src.contracts.artifacts import TestReport, TestRunResult, TestSuite
from src.workers.context import WorkerContext

COLUMNS = ["ID", "AC", "Tiêu đề", "Kỹ thuật", "Ưu tiên", "Điều kiện", "Các bước", "Mong đợi",
           "Thực tế", "Kết quả", "Bug", "Log", "Evidence"]
RESULT_FILL = {"pass": "C6EFCE", "fail": "FFC7CE", "blocked": "FFEB9C"}
THUMB_W = 320  # px; ảnh trong cột Evidence được thu nhỏ theo bề ngang này


def _numbered(items: list[str]) -> str:
    return "\n".join(f"{i}. {x}" for i, x in enumerate(items, 1))


def export_test_report(inputs: dict, ctx: WorkerContext) -> TestReport:
    suite: TestSuite = inputs["test_suite"]
    run: TestRunResult = inputs["test_run"]
    by_case = {e.case_id: e for e in run.executions}
    bug_of = {b.case_id: b.id for b in run.bug_drafts}

    wb = Workbook()
    summary = wb.active
    summary.title = "Tổng hợp"
    counts = {k: sum(1 for e in run.executions if e.result == k) for k in ("pass", "fail", "blocked")}
    for row in [("Task", run.task_id), ("Kết luận", run.verdict), ("Tổng case", len(suite.cases)),
                ("Pass", counts["pass"]), ("Fail", counts["fail"]), ("Blocked", counts["blocked"])]:
        summary.append(row)
    summary.column_dimensions["A"].width = 14

    ws = wb.create_sheet("Test case")
    ws.append(COLUMNS)
    for c in ws[1]:
        c.font = Font(bold=True)
    widths = [10, 12, 30, 12, 8, 24, 40, 30, 30, 10, 10, 30, THUMB_W / 7]
    for i, w in enumerate(widths):
        ws.column_dimensions[chr(65 + i)].width = w
    evd_col = chr(64 + len(COLUMNS))

    shots = 0
    for r, case in enumerate(suite.cases, start=2):
        ex = by_case.get(case.id)
        ws.append([case.id, ", ".join(case.ac_ids), case.title, case.technique, case.priority,
                   _numbered(case.preconditions), _numbered(case.steps), case.expected,
                   ex.actual if ex else "", ex.result if ex else "chưa chạy", bug_of.get(case.id, ""),
                   ex.evidence if ex else "", ""])
        for c in ws[r]:
            c.alignment = Alignment(wrap_text=True, vertical="top")
        if ex:
            ws[f"J{r}"].fill = PatternFill("solid", fgColor=RESULT_FILL[ex.result])
        height = 0
        missing: list[str] = []
        for path in (ex.screenshots if ex else []):
            p = Path(path)
            if not p.is_file():  # URL hoặc file không có trên máy: ghi link vào ô
                missing.append(path)
                continue
            img = XLImage(str(p))
            scale = THUMB_W / img.width if img.width > THUMB_W else 1
            img.width, img.height = int(img.width * scale), int(img.height * scale)
            img.anchor = f"{evd_col}{r}"
            ws.add_image(img)  # nhiều ảnh cùng ô sẽ chồng nhau; lấy ảnh đầu làm chính, còn lại ghi link
            height = max(height, img.height)
            shots += 1
            break
        rest = [s for s in (ex.screenshots if ex else []) if s not in missing][1:] + missing
        if rest:
            ws[f"{evd_col}{r}"] = "\n".join(rest)
        if height:
            ws.row_dimensions[r].height = height * 0.75  # px → point

    out_dir = Path(ctx.evidence_dir) / run.task_id
    out_dir.mkdir(parents=True, exist_ok=True)
    out = out_dir / f"{run.task_id}-testcase.xlsx"
    wb.save(out)
    return TestReport(task_id=run.task_id, report_xlsx=str(out), case_count=len(suite.cases), screenshot_count=shots)
