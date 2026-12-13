"""Đổi state của engine sang kiểu dữ liệu UI dùng (web/src/api/types.ts)."""

from __future__ import annotations

from src.engine.core import RunView
from src.engine.format import describe
from src.registry.specs import WorkflowSpec

STATUS_LABEL = {"todo": "Todo", "in_progress": "In progress", "in_review": "In review",
                "need_test": "Need test", "testing": "Testing", "done": "Done"}
ARTIFACT_KIND = {"design_tests": "test_cases", "design_regression": "test_cases", "update_tests": "test_cases",
                 "propose_solution": "spec", "review_ai": "review", "open_pr": "pr", "run_tests": "test_result",
                 "verify_fixes": "test_result", "log_bugs": "bug", "analyze_root_cause": "bug", "implement": "code"}
GATE_NOTE = {"dev_run": "Chờ dev bấm Run Dev Agent", "g_solution_review": "Chờ Lead duyệt hướng xử lý (H4)",
             "g3_peer_review": "Chờ reviewer duyệt MR (H6)", "tester_run": "Chờ tester bấm Run QA Runner",
             "g4_test_signoff": "Chờ tester xác nhận kết quả test (H8)", "escalate": "Chờ Lead quyết tiếp tục hay dừng (H9)"}


def _first(trace: list, event: str) -> str:
    return next((t.get("at") for t in trace if t.get("event") == event and t.get("at")), "") or ""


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
                          "summary": f"{len(problems)} lỗi check" if problems else "Đạt contract và check"})
        elif t["event"] == "gate":
            steps.append({"id": f"{nid}-{i}", "nodeId": nid, "label": nid, "startedAt": at, "endedAt": at, "status": "done",
                          "summary": f"{t.get('actor') or ''}: {t.get('decision')}" + (f" · {t['comment']}" if t.get("comment") else "")})
        elif t["event"] == "comment":
            artifacts.append({"kind": ARTIFACT_KIND.get(nid, "spec"), "title": t.get("title") or nid,
                              "body": t.get("body"), "createdAt": at})
    status = {"waiting": "waiting", "done": "done", "blocked": "failed", "failed": "failed"}.get(view.state, "running")
    out = {"issueNumber": issue_number, "workflowId": view.workflow, "status": status, "nodeStates": states,
           "steps": steps, "artifacts": artifacts, "logs": logs}
    if view.waiting:
        gate = view.waiting["gate"]
        states[gate] = "waiting"
        out.update(currentNode=gate, waitingFor=view.waiting.get("actor"), waitingNote=GATE_NOTE.get(gate, f"Chờ duyệt {gate}"))
        if view.waiting.get("draft", {}) and view.waiting["draft"].get("text"):
            artifacts.append({"kind": "review", "title": f"Bản review A8 soạn sẵn cho {gate}",
                              "body": view.waiting["draft"]["text"], "createdAt": last_at})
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
        "description": task.get("description"),
    }
    if (data.get("pull_request") or {}).get("number"):
        out["prNumber"] = data["pull_request"]["number"]
    if (data.get("implementation") or {}).get("branch"):
        out["branch"] = data["implementation"]["branch"]
    if status == "Done":
        out["doneAt"] = status_at
    return out
