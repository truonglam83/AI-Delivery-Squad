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
    if ev == "gate":
        who = f" bởi {t['actor']}" if t.get("actor") else ""
        note = f": {t['comment']}" if t.get("comment") else ""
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
    if ev == "end":
        sp = f", mở workflow {t['spawns']} cho từng issue" if t.get("spawns") else ""
        return f"● {t['node']:<20} kết thúc: {t['outcome']}{sp}"
    return None
