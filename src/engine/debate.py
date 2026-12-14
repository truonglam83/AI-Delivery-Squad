"""Hội đồng debate tự động: ai được mời, vòng thứ mấy, và luật cứng quyết khi nào gọi người.

Graph gọi các hàm ở đây cho node `type: debate` và cổng `mode: escalation`.
Luật (AutonomyPolicy) do engine áp, không do LLM tự quyết: trọng tài có thể nói
"đồng thuận" nhưng độ tin cậy thấp, rủi ro cao hay còn người phản đối thì vẫn gọi người.
"""

from __future__ import annotations

from src.contracts.artifacts import (
    AutonomyPolicy, DebateJudgement, DebateRoundRecord, DebateSpeech, DebateVerdict, ProjectConfig,
)
from src.registry.specs import Node


def policy_of(data: dict) -> tuple[AutonomyPolicy, int]:
    """(chính sách tự quyết, số vòng tối đa mỗi lượt debate) của dự án."""
    raw = data.get("project")
    if not raw:
        return AutonomyPolicy(), 3
    p = ProjectConfig.model_validate(raw)
    return p.autonomy, p.debate_max_rounds


def _cond(data: dict, state: str, field: str, values: list[str]) -> bool:
    val = (data.get(state) or {}).get(field) if isinstance(data.get(state), dict) else None
    key = str(val).lower() if isinstance(val, bool) else str(val)
    return key in values


def panel_for(node: Node, data: dict, previous: DebateVerdict | None) -> tuple[list, list[str]]:
    """Trả (thành viên vào vòng này theo thứ tự khai báo, agent dự bị còn có thể mời).

    Hội đồng thay đổi theo dữ liệu: thành viên có `when` chỉ vào khi điều kiện đúng,
    thành viên dự bị chỉ vào khi trọng tài vòng trước mời.
    """
    invited = set()
    if previous and previous.rounds and previous.rounds[-1].judgement:
        invited = set(previous.rounds[-1].judgement.invite)
    active, reserve = [], []
    for p in node.panel:
        if p.reserve:
            if p.agent in invited:
                active.append(p)
            else:
                reserve.append(p.agent)
            continue
        if p.when and not _cond(data, p.when.state, p.when.field, p.when.values):
            continue
        active.append(p)
    return active, reserve


def round_info(previous: DebateVerdict | None, feedback_at: str) -> tuple[int, int, int]:
    """(số vòng, lượt (cycle), vòng thứ mấy trong lượt). Lượt mới khi người vừa góp ý ở cổng."""
    if not previous:
        return 1, 1, 1
    last = previous.rounds[-1]
    # Lượt mới khi: người vừa góp ý ở cổng, hoặc lượt trước đã kết thúc (đồng thuận/gọi người) mà flow quay lại
    # debate lần nữa (ví dụ vòng bug). Chỉ "revise" mới là đang giữa lượt.
    new_feedback = bool(feedback_at) and feedback_at != last.feedback_at
    cycle = last.cycle + (1 if new_feedback or previous.outcome != "revise" else 0)
    in_cycle = sum(1 for r in previous.rounds if r.cycle == cycle) + 1
    return last.round + 1, cycle, in_cycle


def apply_policy(j: DebateJudgement, speeches: list[DebateSpeech], in_cycle: int, max_rounds: int,
                 policy: AutonomyPolicy) -> tuple[str, list[str]]:
    """Luật cứng của dự án đặt lên kết luận của trọng tài. Trả (outcome, lý do cần người)."""
    reasons: list[str] = []
    outcome = j.outcome
    if outcome == "escalate":
        reasons.append(f"Trọng tài đề nghị người chốt: {j.escalation_reason}")
    elif outcome == "revise" and in_cycle >= max_rounds:
        blockers = sum(1 for p in j.unresolved if p.severity == "blocker")
        reasons.append(f"Đã {in_cycle} vòng (tối đa {max_rounds}) vẫn còn {blockers} điểm chặn")
        outcome = "escalate"
    elif outcome == "consensus":
        if j.confidence < policy.min_confidence:
            reasons.append(f"Độ tin cậy {j.confidence:.2f} dưới ngưỡng {policy.min_confidence:.2f}")
        if j.risk in policy.escalate_risk:
            reasons.append(f"Rủi ro {j.risk}: dự án yêu cầu người chốt")
        dissent = [s.agent for s in speeches if s.turn.stance == "object"]
        if policy.escalate_on_dissent and dissent:
            reasons.append(f"Vẫn còn phản đối ở vòng cuối: {', '.join(dissent)}")
        if reasons:
            outcome = "escalate"
    return outcome, reasons


def verdict(node: Node, previous: DebateVerdict | None, record: DebateRoundRecord, j: DebateJudgement,
            outcome: str, reasons: list[str]) -> DebateVerdict:
    rounds = (list(previous.rounds) if previous else []) + [record]
    return DebateVerdict(
        debate_id=node.id, question=node.question or "", outcome=outcome, judge_outcome=j.outcome,
        recommendation=j.recommendation, confidence=j.confidence, risk=j.risk, summary=j.summary,
        unresolved=j.unresolved, participants=[s.agent for s in record.speeches], rounds=rounds,
        escalation_reasons=reasons)


def gate_auto(node: Node, data: dict) -> tuple[str, str] | None:
    """Cổng escalation: debate đồng thuận và dự án không bắt người duyệt cổng này → (quyết định, ghi chú)."""
    raw = data.get(node.debate or "")
    if not raw:
        return None
    v = DebateVerdict.model_validate(raw)
    policy, _ = policy_of(data)
    if v.outcome != "consensus" or node.id in policy.always_human:
        return None
    decision = v.recommendation if v.recommendation in node.options else node.options[0]
    note = (f"Hội đồng {v.debate_id} đồng thuận sau {len(v.rounds)} vòng "
            f"(tin cậy {v.confidence:.2f}, rủi ro {v.risk}): {v.summary}")
    return decision, note


def escalation_reasons(node: Node, data: dict) -> list[str]:
    raw = data.get(node.debate or "")
    if not raw:
        return []
    v = DebateVerdict.model_validate(raw)
    policy, _ = policy_of(data)
    out = list(v.escalation_reasons)
    if v.outcome == "consensus" and node.id in policy.always_human:
        out.append(f"Dự án đặt cổng {node.id} luôn cần người duyệt")
    if v.outcome == "revise":
        out.append(f"Hội đồng {v.debate_id} chạm trần số vòng mà chưa đồng thuận")
    return out
