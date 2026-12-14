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
    impl, pr, merge = inputs.get("implementation"), inputs.get("pull_request"), inputs.get("merge")
    run, report = inputs["test_run"], inputs.get("test_report")
    missing: list[str] = []
    if not pr:
        missing.append("Chưa có MR chứa source code")
    if not merge:
        missing.append("MR chưa được merge vào nhánh gốc")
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

    return EvidencePack(
        task_id=task.id, issue_number=issue.number,
        pr_url=pr.url if pr else "", branch=impl.branch if impl else "", merge_sha=merge.merge_sha if merge else "",
        commits=list(impl.commits) if impl else [], files_changed=list(impl.files_changed) if impl else [],
        test_command=impl.test_command if impl else "", automated_tests_passed=bool(impl and impl.test_passed),
        tests_added=list(impl.tests_added) if impl else [], ac_evidence=ac_evidence,
        report_xlsx=report.report_xlsx if report else "", cases_total=len(run.executions),
        cases_passed=sum(1 for e in run.executions if e.result == "pass"), screenshots=shots,
        debates=debates, bundle_json=bundle_path, missing=missing, complete=not missing)
