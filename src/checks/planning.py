"""Check cho Tech Lead: task phải truy vết đủ về AC."""

from __future__ import annotations

from src.contracts.artifacts import TaskPlan


def tasks_cover_all_ac(output: TaskPlan, inputs: dict) -> list[str]:
    req = inputs.get("requirements")
    if req is None:
        return []
    all_ac = req.backlog.ac_ids()
    covered = {a for t in output.tasks for a in t.ac_ids}
    errors = [f"{ac} chưa được task nào đảm nhận" for ac in sorted(all_ac - covered)]
    errors += [f"tham chiếu AC không tồn tại: {ac}" for ac in sorted(covered - all_ac)]
    stories = {s.id for s in req.backlog.stories}
    for t in output.tasks:
        bad = set(t.story_ids) - stories
        if bad:
            errors.append(f"{t.id} tham chiếu story không tồn tại: {sorted(bad)}")
    return errors
