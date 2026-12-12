"""W3 Assigner: chia task đều theo tải, reviewer luôn khác người code, mỗi task một lead phụ trách."""

from __future__ import annotations

from src.contracts.artifacts import Assignment, AssignmentPlan, IssueSet, ProjectConfig, TaskPlan


def _pick(candidates: list[str], load: dict[str, int], exclude: set[str] = frozenset()) -> str:
    pool = [c for c in candidates if c not in exclude]
    if not pool:
        raise ValueError(f"Không còn người phù hợp (đã loại {sorted(exclude)})")
    # tải thấp nhất, hoà thì theo thứ tự khai báo trong project
    return min(pool, key=lambda c: (load[c], candidates.index(c)))


def plan(project: ProjectConfig, tasks: TaskPlan, issues: IssueSet,
         current_load: dict[str, int] | None = None) -> AssignmentPlan:
    devs, testers, leads = project.logins("dev"), project.logins("tester"), project.logins("lead")
    reviewers = devs + [l for l in project.logins("lead") if l not in devs]
    if not devs or not testers:
        raise ValueError("Project cần ít nhất 1 dev và 1 tester")
    if not leads:
        raise ValueError("Project cần ít nhất 1 lead để duyệt hướng xử lý")
    if len(reviewers) < 2:
        raise ValueError("Cần ít nhất 2 người trong dev + lead để reviewer khác người code")

    load = {m.login: 0 for m in project.members}
    load.update(current_load or {})
    review_load = {r: 0 for r in reviewers}
    test_load = {t: 0 for t in testers}
    lead_load = {l: 0 for l in leads}  # chia lead đều theo point đang phụ trách
    number = {i.task_id: i.number for i in issues.issues}
    owner: dict[str, str] = {}
    out = []
    # task lớn trước để cân tải tốt hơn; task phụ thuộc ưu tiên cùng dev với task cha
    for t in sorted(tasks.tasks, key=lambda t: (-t.estimate_points, t.id)):
        if t.id not in number:
            continue
        parent_dev = next((owner[d] for d in t.depends_on if d in owner), None)
        dev = parent_dev if parent_dev and load[parent_dev] - min(load[d] for d in devs) < 8 else _pick(devs, load)
        load[dev] += t.estimate_points
        owner[t.id] = dev
        reviewer = _pick(reviewers, review_load, exclude={dev})
        review_load[reviewer] += 1
        tester = _pick(testers, test_load)
        test_load[tester] += 1
        lead = _pick(leads, lead_load)
        lead_load[lead] += t.estimate_points
        out.append(Assignment(task_id=t.id, issue_number=number[t.id],
                              developer=dev, tester=tester, reviewer=reviewer, lead=lead))
    out.sort(key=lambda a: a.task_id)
    return AssignmentPlan(assignments=out, load_points={d: load[d] for d in devs})


def run(inputs: dict, ctx=None) -> AssignmentPlan:
    result = plan(inputs["project"], inputs["tasks"], inputs["issues"])
    if ctx is not None and ctx.github is not None:
        for a in result.assignments:
            ctx.github.assign(a.issue_number, [a.developer])
    return result
