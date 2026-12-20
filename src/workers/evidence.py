"""W4: gói bằng chứng cuối task để người verify (src, test tự động, test case kèm ảnh, xlsx, JSON).

Mục tiêu của dynamic workflow: agent làm và tự chốt, người chỉ verify bằng chứng. Gói này
được post lên issue và lưu file JSON; thiếu bằng chứng nào thì ghi vào `missing` để cổng
verify gọi người.
"""

from __future__ import annotations

import json
from pathlib import Path

from src.contracts.artifacts import DebateEvidence, EvidencePack
from src.workers.context import WorkerContext

DEBATE_KEYS = ("solution_debate", "code_debate", "test_debate")


def build_evidence_pack(inputs: dict, ctx: WorkerContext) -> EvidencePack:
    task, issue = inputs["task"], inputs["issue"]
    impl, pr, fresh = inputs.get("implementation"), inputs.get("pull_request"), inputs.get("freshness")
    run, report = inputs["test_run"], inputs.get("test_report")
    missing: list[str] = []
    if not pr:
        missing.append("Chưa có MR chứa source code")
    # MR chỉ merge sau khi Lead duyệt gói này (H11); điều kiện là đã test trên branch bằng develop mới nhất
    if fresh is not None and not fresh.up_to_date:
        missing.append(f"Branch tụt {fresh.behind_by} commit so với {fresh.base}: phải cập nhật MR và test lại")
    if impl is None or not impl.test_passed:
        missing.append("Test tự động chưa pass ở lần chạy cuối của Dev Agent")
    ac_evidence = dict(impl.ac_evidence) if impl else {}
    no_ac = [a for a in task.ac_ids if a not in ac_evidence]
    if no_ac:
        missing.append(f"AC chưa có bằng chứng trong code/test: {', '.join(no_ac)}")
    if run.verdict != "pass":
        failed = [e.case_id for e in run.executions if e.result != "pass"]
        missing.append(f"Test case chưa pass: {', '.join(failed)}")
    shots = [s for e in run.executions for s in e.screenshots]
    no_shot = [e.case_id for e in run.executions if not e.screenshots]
    if no_shot:
        missing.append(f"Case chưa có ảnh chụp: {', '.join(no_shot)}")
    if report is None:
        missing.append("Chưa xuất file xlsx test case")
    debates = []
    for key in DEBATE_KEYS:
        v = inputs.get(key)
        if v is not None:
            debates.append(DebateEvidence(debate_id=v.debate_id, outcome=v.outcome, rounds=len(v.rounds),
                                          confidence=v.confidence, risk=v.risk, summary=v.summary))

    folder = Path(ctx.evidence_dir) / task.id
    bundle = folder / "evidence.json"
    try:
        folder.mkdir(parents=True, exist_ok=True)
        raw = {k: v.model_dump(mode="json") for k, v in inputs.items() if hasattr(v, "model_dump")}
        bundle.write_text(json.dumps(raw, ensure_ascii=False, indent=2), encoding="utf-8")
        bundle_path = str(bundle)
    except OSError as e:
        bundle_path = ""
        missing.append(f"Không ghi được file JSON bằng chứng: {e}")

    branch, url = _push_to_git(task.id, folder, [report.report_xlsx] if report else [], shots, ctx, missing)

    return EvidencePack(
        task_id=task.id, issue_number=issue.number,
        pr_url=pr.url if pr else "", branch=impl.branch if impl else "", merge_sha="",
        commits=list(impl.commits) if impl else [], files_changed=list(impl.files_changed) if impl else [],
        test_command=impl.test_command if impl else "", automated_tests_passed=bool(impl and impl.test_passed),
        tests_added=list(impl.tests_added) if impl else [], ac_evidence=ac_evidence,
        report_xlsx=report.report_xlsx if report else "", cases_total=len(run.executions),
        cases_passed=sum(1 for e in run.executions if e.result == "pass"), screenshots=shots,
        debates=debates, bundle_json=bundle_path, evidence_branch=branch, evidence_url=url,
        missing=missing, complete=not missing)


def _push_to_git(task_id: str, folder: Path, files: list[str], shots: list[str], ctx: WorkerContext,
                 missing: list[str]) -> tuple[str, str]:
    """Đẩy evidence (JSON, xlsx, ảnh có trên máy) lên branch evidence/<TASK-ID> để người duyệt mở link xem.

    Client GitHub không hỗ trợ ghi file (chạy local) thì bỏ qua: evidence chỉ nằm trong thư mục evidence_dir."""
    gh = ctx.github if ctx else None
    if gh is None or not hasattr(gh, "put_file"):
        return "", ""
    branch = f"evidence/{task_id}"
    try:
        if hasattr(gh, "create_branch"):
            gh.create_branch(branch, ctx.base_branch)
        url = ""
        local = [folder / "evidence.json", *map(Path, files), *map(Path, shots)]
        for f in local:
            if not f.is_file():
                continue
            link = gh.put_file(branch, f"evidence/{task_id}/{f.name}", f.read_bytes(), f"evidence({task_id}): {f.name}")
            url = url or link  # link đầu tiên là evidence.json
        if not url:
            missing.append("Không có file evidence nào để đẩy lên git")
        return branch, url
    except Exception as e:  # noqa: BLE001 - lỗi mạng hay quyền: báo thiếu để người duyệt biết, không làm hỏng run
        missing.append(f"Chưa đẩy được evidence lên git: {str(e)[:200]}")
        return branch, ""
