"""Đổi state của engine sang kiểu dữ liệu UI dùng (web/src/api/types.ts)."""

from __future__ import annotations

from src.engine.core import RunView
from src.engine.format import describe
from src.registry.specs import WorkflowSpec

STATUS_LABEL = {"todo": "Todo", "in_progress": "In progress", "in_review": "In review",
                "need_test": "Need test", "testing": "Testing", "done": "Done"}
ARTIFACT_KIND = {"design_tests": "test_cases", "design_regression": "test_cases", "update_tests": "test_cases",
                 "propose_solution": "spec", "review_ai": "review", "open_pr": "pr", "run_tests": "test_result",
                 "verify_fixes": "test_result", "log_bugs": "bug", "analyze_root_cause": "bug", "implement": "code",
                 "debate_solution": "review", "debate_code": "review", "debate_test": "review",
                 "build_evidence": "test_result"}
GATE_NOTE = {"dev_run": "Chờ dev bấm Bắt đầu task (H3)", "g_solution_review": "Hội đồng chưa tự chốt được hướng xử lý: chờ Lead (H4)",
             "g3_peer_review": "Hội đồng chưa tự chốt được MR: chờ reviewer (H6)", "tester_run": "Chờ tester bấm Bắt đầu test (H7)",
             "g4_test_signoff": "Hội đồng chưa tự chốt được kết quả test: chờ tester (H8)",
             "g_evidence": "Evidence đã đẩy lên git: chờ Lead review và approve để Done",
             "escalate": "Vượt số vòng, issue gắn label blocked: chờ Lead cho chạy tiếp (H9)"}


def _first(trace: list, event: str) -> str:
    return next((t.get("at") for t in trace if t.get("event") == event and t.get("at")), "") or ""


def _tokens(t: dict) -> dict:
    """Token và chi phí của bước (để UI đo chi phí debate, chi phí mỗi task)."""
    u = t.get("usage") or {}
    n = (u.get("input_tokens") or 0) + (u.get("output_tokens") or 0)
    return {**({"tokens": n} if n else {}), **({"costUsd": round(u["cost_usd"], 4)} if u.get("cost_usd") else {})}


def run_state(view: RunView, wf: WorkflowSpec, issue_number: int) -> dict:
    nodes = {n.id: n for n in wf.nodes}
    states = {nid: "pending" for nid in nodes}
    steps, artifacts, logs = [], [], []
    last_at = ""
    for i, t in enumerate(view.trace):
        at = t.get("at") or last_at
        last_at = at
        nid = t.get("node")
        text = describe(t)
        if text:
            logs.append({"ts": at, "nodeId": nid or "", "text": text})
        if t["event"] in ("skill", "gate", "end") and nid in states:
            states[nid] = "done"
        if t["event"] == "skill":
            problems = t.get("problems") or []
            steps.append({"id": f"{nid}-{i}", "nodeId": nid, "label": f"{t['agent']} · {t['skill']}", "agent": nodes[nid].agent,
                          "startedAt": at, "endedAt": at, "status": "done",
                          "summary": f"{len(problems)} lỗi check" if problems else "Đạt contract và check", **_tokens(t)})
        elif t["event"] == "debate":
            states[nid] = "done"
            label = {"consensus": "đồng thuận", "revise": "cần sửa", "escalate": "cần người chốt"}[t["outcome"]]
            steps.append({"id": f"{nid}-{i}", "nodeId": nid, "label": f"Hội đồng debate · vòng {t['round']}",
                          "agent": "moderator", "startedAt": at, "endedAt": at, "status": "done",
                          "summary": f"{label}, tin cậy {t['confidence']:.2f}, rủi ro {t['risk']}"
                                     + (f" · {'; '.join(t['reasons'])}" if t.get("reasons") else ""),
                          **_tokens(t)})
        elif t["event"] == "gate":
            steps.append({"id": f"{nid}-{i}", "nodeId": nid, "label": nid, "startedAt": at, "endedAt": at, "status": "done",
                          "summary": (f"Tự qua: {t.get('comment') or t.get('decision')}" if t.get("auto")
                                      else f"{t.get('actor') or ''}: {t.get('decision')}" + (f" · {t['comment']}" if t.get("comment") else ""))})
        elif t["event"] == "comment":
            artifacts.append({"kind": ARTIFACT_KIND.get(nid, "spec"), "title": t.get("title") or nid,
                              "body": t.get("body"), "createdAt": at})
    status = {"waiting": "waiting", "done": "done", "blocked": "failed", "failed": "failed"}.get(view.state, "running")
    out = {"issueNumber": issue_number, "workflowId": view.workflow, "status": status, "nodeStates": states,
           "steps": steps, "artifacts": artifacts, "logs": logs}
    if view.waiting:
        gate = view.waiting["gate"]
        states[gate] = "waiting"
        note = GATE_NOTE.get(gate, f"Chờ duyệt {gate}")
        if view.waiting.get("escalation"):
            note += ". Lý do: " + "; ".join(view.waiting["escalation"])
        out.update(currentNode=gate, waitingFor=view.waiting.get("actor"), waitingNote=note)
        if view.waiting.get("draft", {}) and view.waiting["draft"].get("text"):
            artifacts.append({"kind": "review", "title": f"Bản review A8 soạn sẵn cho {gate}",
                              "body": view.waiting["draft"]["text"], "createdAt": last_at})
    return out


def confirm(view: RunView, data: dict) -> dict | None:
    """Khối "Agent cần bạn chốt" cho UI: chỉ có khi task dừng ở cổng người (label need: confirm).

    Gồm lý do dừng, câu hỏi, các điểm hội đồng chưa tự chốt (kèm đề xuất của agent) và bản nhận xét soạn sẵn để người sửa.
    """
    w = view.waiting
    if not w or w.get("mode") == "trigger":
        return None
    verdict = data.get(w["debate"]) if w.get("debate") else None
    points = [{"id": p["id"], "target": p["target"], "claim": p["claim"], "severity": p["severity"],
               "suggestion": p["suggestion"]} for p in (verdict or {}).get("unresolved", [])]
    reasons = list(w.get("escalation") or [])
    ev = data.get("evidence") or {}
    if w["gate"] == "g_evidence":
        reasons = ["Đầu ra cuối là người: Lead review evidence rồi approve thì task mới Done"]
        reasons += [f"Thiếu bằng chứng: {m}" for m in ev.get("missing", [])]
    draft = (w.get("draft") or {}).get("text") or ""
    if not draft and verdict:
        draft = verdict.get("summary", "")
    return {"gate": w["gate"], "question": (verdict or {}).get("question") or GATE_NOTE.get(w["gate"], ""),
            "reasons": reasons, "points": points, "summary": (verdict or {}).get("summary", ""),
            "recommendation": (verdict or {}).get("recommendation"), "draft": draft,
            **({"evidenceUrl": ev.get("evidence_url") or ev.get("bundle_json") or ""} if w["gate"] == "g_evidence" else {})}


DEBATE_KEYS = {"debate_solution": "solution_debate", "debate_code": "code_debate", "debate_test": "test_debate",
               "debate_requirements": "requirements_debate", "debate_plan": "plan_debate"}


def debates(data: dict) -> list[dict]:
    """Biên bản các hội đồng debate cho UI: từng vòng, từng agent nói gì, trọng tài kết luận ra sao."""
    out = []
    for node, key in DEBATE_KEYS.items():
        v = data.get(key)
        if not v or v.get("debate_id") != node:
            continue
        rounds = []
        for r in v.get("rounds", []):
            j = r.get("judgement") or {}
            rounds.append({"round": r["round"], "cycle": r.get("cycle", 1), "speeches": [
                {"agent": s["agent"], "lens": s.get("lens", ""), "stance": s["turn"]["stance"], "note": s["turn"].get("note", ""),
                 "points": [{"id": p["id"], "severity": p["severity"], "target": p["target"], "claim": p["claim"],
                             "suggestion": p["suggestion"]} for p in s["turn"].get("points", [])],
                 "resolved": s["turn"].get("resolved", []),
                 "rebuttals": [{"ref": b.get("objection_ref"), "reason": b.get("reason", "")} for b in s["turn"].get("rebuttals", [])]}
                for s in r.get("speeches", [])],
                "judgement": {"outcome": j.get("outcome"), "confidence": j.get("confidence"), "risk": j.get("risk"),
                              "summary": j.get("summary", "")} if j else None})
        out.append({"nodeId": node, "question": v.get("question", ""), "outcome": v["outcome"],
                    "confidence": v.get("confidence"), "risk": v.get("risk"), "summary": v.get("summary", ""),
                    "escalation": v.get("escalation_reasons", []), "rounds": rounds,
                    "unresolved": [{"id": p["id"], "severity": p["severity"], "target": p["target"], "claim": p["claim"],
                                    "suggestion": p["suggestion"]} for p in v.get("unresolved", [])]})
    return out


def issue(view: RunView, data: dict) -> dict:
    iss, task, a = data.get("issue") or {}, data.get("task") or {}, data.get("assignment") or {}
    status = STATUS_LABEL.get(view.status or "todo", "Todo")
    status_at = next((t.get("at") for t in reversed(view.trace) if t.get("event") == "status"), None)
    visits = {}
    for t in view.trace:
        if t.get("event") == "skill":
            visits[t["node"]] = visits.get(t["node"], 0) + 1
    created = _first(view.trace, "skill")
    out = {
        "number": iss.get("number"), "title": f"[{task.get('id')}] {task.get('title', '')}", "type": "task",
        "status": status, "labels": [f"status: {status}", "type: task"],
        "assignee": a.get("developer"), "reviewer": a.get("reviewer"), "tester": a.get("tester"),
        "testerAssigned": status in ("Need test", "Testing", "Done"),
        "points": task.get("estimate_points", 0), "createdAt": created, "statusChangedAt": status_at or created,
        "reviewRound": max(0, visits.get("implement", 0) - 1), "bugRound": visits.get("log_bugs", 0),
        "needsLead": bool(view.waiting and view.waiting.get("gate") == "escalate"),
        # Dừng chờ người (không tính cổng bấm Run): UI chỉ hiện chỗ agent hỏi khi có label này
        "needsConfirm": bool(view.waiting and view.waiting.get("mode") != "trigger"),
        "description": task.get("description"),
    }
    if out["needsConfirm"]:
        out["labels"].append("need: confirm")
    if (data.get("pull_request") or {}).get("number"):
        out["prNumber"] = data["pull_request"]["number"]
    if (data.get("implementation") or {}).get("branch"):
        out["branch"] = data["implementation"]["branch"]
    if status == "Done":
        out["doneAt"] = status_at
    return out


def bug_issues(view: RunView, data: dict) -> list[dict]:
    """Bug issue tester log trong run của task, hiện như issue riêng trên UI: trạng thái, MR sửa bug, link issue gốc.

    Trạng thái suy từ run gốc: đã đóng → Done; nằm trong MR sửa bug đã merge → Need test/Testing; MR chưa merge → In review;
    chưa có MR → In progress (Dev Agent đang sửa)."""
    bugs = (data.get("bugs") or {}).get("bugs") or []
    if not bugs:
        return []
    parent = issue(view, data)
    pr, merge, a = data.get("pull_request") or {}, data.get("merge") or {}, data.get("assignment") or {}
    reports = {b["id"]: b for b in ((data.get("bug_reports") or {}).get("bugs") or [])}
    reports.update({b["id"]: b for b in ((data.get("test_run") or {}).get("bug_drafts") or []) if b["id"] not in reports})
    out = []
    for b in bugs:
        rep = reports.get(b["bug_id"], {})
        in_pr = b["number"] in (pr.get("bug_issues") or [])
        merged = in_pr and merge.get("merged", True) and merge.get("pr_number") == pr.get("number")
        if b.get("closed"):
            status = "Done"
        elif merged or (in_pr and parent["status"] in ("Need test", "Testing")):
            # bug sửa trên cùng MR (merge sau H11): đang test lại cùng task gốc
            status = "Testing" if parent["status"] == "Testing" else "Need test"
        elif in_pr:
            status = "In review"
        else:
            status = "In progress"
        sev = rep.get("severity")
        item = {
            "number": b["number"], "title": f"[{b['bug_id']}] {rep.get('title') or 'Bug'}", "type": "bug",
            "status": status, "labels": [f"status: {status}", "type: bug", *([f"severity: {sev}"] if sev else [])],
            "assignee": a.get("developer"), "reviewer": a.get("reviewer"), "tester": a.get("tester"),
            "testerAssigned": True, "points": 1, "parent": b["parent_issue"],
            "createdAt": parent.get("createdAt"), "statusChangedAt": parent.get("statusChangedAt"),
            "reviewRound": 0, "bugRound": 0, "needsLead": False, "needsConfirm": False,
            "description": f"Bug của #{b['parent_issue']} · test case {rep.get('case_id', '')}\n\n"
                           f"Mong đợi: {rep.get('expected', '')}\nThực tế: {rep.get('actual', '')}",
            "url": b.get("url"),
        }
        fix = pr.get("number") if in_pr else b.get("fix_pr")
        if fix:
            item["prNumber"] = fix
        if in_pr and pr.get("head_branch"):
            item["branch"] = pr["head_branch"]
        if status == "Done":
            item["doneAt"] = parent.get("statusChangedAt")
        out.append(item)
    return out
