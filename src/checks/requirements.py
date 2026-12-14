"""Check cho nhóm skill yêu cầu (PM, BA)."""

from __future__ import annotations

from src.contracts.artifacts import RequirementsPackage, ScopeAnalysis, StoryBacklog


def _scope_from(inputs: dict) -> ScopeAnalysis | None:
    return inputs.get("scope")


def stories_cover_scope(output: StoryBacklog, inputs: dict) -> list[str]:
    """Mỗi REQ in-scope mức must/should phải có ít nhất một user story."""
    scope = _scope_from(inputs)
    if scope is None:
        return []
    covered = {r for s in output.stories for r in s.requirement_ids}
    return [
        f"{item.id} ({item.priority}) chưa có user story nào"
        for item in scope.in_scope
        if item.priority in ("must", "should") and item.id not in covered
    ]


def stories_reference_known_requirements(output: StoryBacklog, inputs: dict) -> list[str]:
    scope = _scope_from(inputs)
    if scope is None:
        return []
    known = {i.id for i in scope.in_scope}
    return [
        f"{s.id} tham chiếu yêu cầu không tồn tại: {sorted(set(s.requirement_ids) - known)}"
        for s in output.stories
        if set(s.requirement_ids) - known
    ]


def stories_have_negative_case(output: StoryBacklog, inputs: dict) -> list[str]:
    """Story mức must cần ít nhất một AC không phải happy path."""
    return [
        f"{s.id} (must) chỉ có AC happy path"
        for s in output.stories
        if s.priority == "must" and all(a.kind == "happy" for a in s.acceptance_criteria)
    ]


def package_consistent(output: RequirementsPackage, inputs: dict) -> list[str]:
    errors = stories_cover_scope(output.backlog, {"scope": output.scope})
    errors += stories_reference_known_requirements(output.backlog, {"scope": output.scope})
    debate = inputs.get("debate")
    if debate is not None and debate.outcome != "consensus" and not output.unresolved:
        errors.append("Debate chưa đồng thuận nhưng unresolved đang rỗng: phải liệt kê điểm còn bất đồng cho người duyệt")
    return errors
