"""Check cho skill debate-critique và debate-judge."""

from __future__ import annotations

from src.contracts.artifacts import DebateJudgement, DebateTurn


def _known_points(ctx) -> set[str]:
    ids = set()
    for r in ctx.history:
        for sp in r.speeches:
            ids |= {p.id for p in sp.turn.points}
        if r.judgement:
            ids |= {p.id for p in r.judgement.unresolved}
    for sp in ctx.current:
        ids |= {p.id for p in sp.turn.points}
    return ids


def turn_grounded(output: DebateTurn, inputs: dict) -> list[str]:
    ctx = inputs.get("context")
    if ctx is None:
        return []
    errors = []
    prefix = f"P{ctx.round}-"
    known = _known_points(ctx)
    for p in output.points:
        if not p.id.startswith(prefix):
            errors.append(f"{p.id}: điểm vòng {ctx.round} phải có id bắt đầu bằng {prefix}")
        if p.id in known:
            errors.append(f"{p.id}: trùng id điểm đã có, đánh số tiếp")
    ids = [p.id for p in output.points]
    if len(ids) != len(set(ids)):
        errors.append("points bị trùng id")
    for ref in output.resolved:
        if ref not in known:
            errors.append(f"resolved {ref}: không có điểm này")
    for rb in output.rebuttals:
        if rb.objection_ref not in known:
            errors.append(f"rebuttal {rb.objection_ref}: không có điểm này")
    return errors


def judgement_grounded(output: DebateJudgement, inputs: dict) -> list[str]:
    ctx = inputs.get("context")
    if ctx is None:
        return []
    errors = []
    known = _known_points(ctx)
    for p in output.unresolved:
        if p.id not in known:
            errors.append(f"unresolved {p.id}: trọng tài không được tự thêm điểm không ai nêu")
    for a in output.invite:
        if a not in ctx.reserve:
            errors.append(f"invite {a}: chỉ được mời agent dự bị {ctx.reserve}")
    return errors
