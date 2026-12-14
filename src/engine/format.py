"""Diễn giải một dòng lịch sử run thành câu dễ đọc (dùng chung cho CLI và server)."""

from __future__ import annotations


ICON = {"skill": "▸", "gate": "■", "end": "●", "max_visits": "↺", "comment": "  ✉", "status": "  ◆", "start": "○"}


def describe(t: dict) -> str | None:
    ev = t.get("event")
    if ev == "start":
        return f"○ bắt đầu workflow {t['workflow']} (runner: {t['runner']})"
    if ev == "skill":
        s = f"▸ {t['node']:<20} {t['agent']} · {t['skill']} → {t['writes']}"
        if t.get("visit", 1) > 1:
            s += f"  (lần {t['visit']})"
        u = t.get("usage") or {}
        if u.get("calls"):
            s += f"  [{u['model']}: {u['input_tokens'] + u['cache_read']}→{u['output_tokens']} token, {u['cost_usd']:.3f} USD"
            s += f", {t['attempts']} lượt]" if t.get("attempts", 1) > 1 else "]"
        for p in t.get("problems") or []:
            s += f"\n      ⚠ {p}"
        return s
    if ev == "debate_start":
        extra = f" · dự bị: {', '.join(t['reserve'])}" if t.get("reserve") else ""
        return f"⚖ {t['node']:<20} vòng {t['round']}: hội đồng {', '.join(t['panel'])}{extra}"
    if ev == "debate_turn":
        icon = "✓" if t["stance"] == "agree" else "✗"
        s = f"    {icon} {t['agent']}: {'đồng ý' if t['stance'] == 'agree' else 'phản đối'}"
        bits = [f"{t['points']} điểm ({t['blockers']} chặn)" if t.get("points") else "",
                f"{t['resolved']} điểm đã xử lý" if t.get("resolved") else "",
                f"bác {t['rebuttals']} điểm" if t.get("rebuttals") else ""]
        bits = [b for b in bits if b]
        if bits:
            s += " · " + ", ".join(bits)
        if t.get("note"):
            s += f" · {t['note']}"
        return s
    if ev == "debate":
        label = {"consensus": "đồng thuận, tự đi tiếp", "revise": "cần sửa, quay lại người đề xuất",
                 "escalate": "cần người chốt"}[t["outcome"]]
        s = f"⚖ {t['node']:<20} {t['judge']} kết luận: {label} (tin cậy {t['confidence']:.2f}, rủi ro {t['risk']})"
        if t["judge_outcome"] != t["outcome"]:
            s += f" · trọng tài đề xuất {t['judge_outcome']}, luật dự án đổi thành {t['outcome']}"
        for r in t.get("reasons") or []:
            s += f"\n      ⚑ {r}"
        return s
    if ev == "gate":
        who = f" bởi {t['actor']}" if t.get("actor") else ""
        note = f": {t['comment']}" if t.get("comment") else ""
        if t.get("auto"):
            return f"■ {t['node']:<20} tự qua{note}"
        return f"■ {t['node']:<20} {t['decision']}{who}{note}"
    if ev == "max_visits":
        return f"↺ {t['node']:<20} vượt số vòng, chuyển tới {t['to']}"
    if ev == "comment":
        return f"    ✉ post lên {t['target']} #{t.get('number')}: {t['title']}"
    if ev == "status":
        return f"    ◆ issue → {t['status']}"
    if ev == "failed":
        return f"✗ {t['node']:<20} lỗi: {t['error']}"
    if ev == "escalate":
        return f"    ⚑ {t['reason']}, chuyển H9"
    if ev == "label":
        return f"    ⚑ {'gỡ' if not t.get('on') else 'gắn'} label {t['label']}" + (f" (lỗi: {t['error']})" if t.get("error") else "")
    if ev == "end":
        sp = f", mở workflow {t['spawns']} cho từng issue" if t.get("spawns") else ""
        return f"● {t['node']:<20} kết thúc: {t['outcome']}{sp}"
    return None
