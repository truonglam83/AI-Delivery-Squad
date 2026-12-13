"""Check cho nhóm skill mới: câu hỏi khách, kế hoạch đợt, change request, dữ liệu, API, cập nhật thiết kế."""

from __future__ import annotations

from src.contracts.artifacts import (
    ApiContract, ChangeRequest, ClientQuestionList, DataDictionary, DataModel, DesignUpdate, ReleasePlan,
    RequirementsUpdate,
)


def questions_cover_open_items(output: ClientQuestionList, inputs: dict) -> list[str]:
    """Mọi câu hỏi mở của phạm vi và điểm còn bất đồng đều có câu hỏi gửi khách."""
    scope = inputs.get("scope")
    wanted = list(scope.open_questions) if scope else []
    log = inputs.get("debate_log")
    if log is not None and not log.consensus:
        wanted += [f"{o.target_id}: {o.issue}" for o in log.rounds[-1].objections if o.severity == "blocker"]
    have = {q.source_question.strip() for q in output.questions}
    return [f"chưa có câu hỏi cho: {w}" for w in wanted if w.strip() not in have]


def release_respects_dependencies(output: ReleasePlan, inputs: dict) -> list[str]:
    tasks = inputs.get("tasks")
    if tasks is None:
        return []
    wave_of = {t: w.number for w in output.waves for t in w.task_ids}
    errs = [f"{t.id} chưa được xếp vào đợt nào" for t in tasks.tasks if t.id not in wave_of]
    for t in tasks.tasks:
        for d in t.depends_on:
            if t.id in wave_of and d in wave_of and wave_of[d] > wave_of[t.id]:
                errs.append(f"{t.id} (đợt {wave_of[t.id]}) đứng trước {d} (đợt {wave_of[d]}) mà nó phụ thuộc")
    return errs


def change_request_maps_every_change(output: ChangeRequest, inputs: dict) -> list[str]:
    diff = inputs.get("diff")
    if diff is None:
        return []
    mapped = {r for c in output.requirement_changes for r in c.doc_refs} | {u.doc_ref for u in output.unaffected}
    errs = [f"{c.ref} ({c.heading}) chưa map vào REQ hoặc ghi không ảnh hưởng" for c in diff.changes if c.ref not in mapped]
    issues = inputs.get("issues")
    if issues is not None:
        known = {i.number for i in issues.issues}
        errs += [f"issue #{a.issue_number} không tồn tại" for a in output.affected_issues if a.issue_number not in known]
    return errs


def requirements_version_bumped(output: RequirementsUpdate, inputs: dict) -> list[str]:
    base = inputs.get("requirements")
    if base is not None and output.package.version != base.version + 1:
        return [f"version phải là {base.version + 1}, đang là {output.package.version}"]
    return []


def data_model_covers_dictionary(output: DataModel, inputs: dict) -> list[str]:
    dd: DataDictionary | None = inputs.get("data_dictionary")
    if dd is None:
        return []
    cols = {(t.entity, c.name) for t in output.tables for c in t.columns}
    return [f"{e.name}.{f.name} chưa có cột lưu" for e in dd.entities for f in e.fields if (e.name, f.name) not in cols]


def api_covers_acceptance_criteria(output: ApiContract, inputs: dict) -> list[str]:
    reqs = inputs.get("requirements")
    if reqs is None:
        return []
    served = {a for e in output.endpoints for a in e.ac_ids}
    unknown = served - reqs.backlog.ac_ids()
    return [f"endpoint trỏ tới AC không tồn tại: {sorted(unknown)}"] if unknown else []


def api_not_breaking(output: ApiContract, inputs: dict) -> list[str]:
    return [f"{e.method} {e.path} là breaking change, cần ghi rõ và Lead duyệt" for e in output.endpoints
            if e.breaking and not e.is_new]


def design_update_handles_every_story(output: DesignUpdate, inputs: dict) -> list[str]:
    upd: RequirementsUpdate | None = inputs.get("requirements_update")
    if upd is None:
        return []
    touched = {s for t in output.tasks_add + output.tasks_modify + output.change_request_tasks for s in t.story_ids}
    plan = inputs.get("tasks")
    by_story = {}
    if plan is not None:
        for t in plan.tasks:
            for s in t.story_ids:
                by_story.setdefault(s, set()).add(t.id)
    handled_ids = set(output.tasks_cancel) | set(output.flag_in_progress)
    errs = []
    for c in upd.story_changes:
        if c.story_id in touched or by_story.get(c.story_id, set()) & handled_ids:
            continue
        errs.append(f"{c.story_id} ({c.kind}) chưa có hành động với task")
    return errs


def every_affected_issue_synced(output, inputs) -> list[str]:
    """W2: mỗi issue trong change request được xử lý đúng hành động đã duyệt."""
    done = {(s.issue_number, s.action) for s in output.synced}
    return [f"#{a.issue_number} ({a.task_id}) chưa được {a.action}"
            for a in inputs["change_request"].affected_issues if (a.issue_number, a.action) not in done]
