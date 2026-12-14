"""Xuất workflow thành JSON để Workspace vẽ sơ đồ (node, cạnh, loại node, agent, cổng)."""

from __future__ import annotations

from src.registry.loader import Registry


def export_workflow(reg: Registry, workflow_id: str) -> dict:
    wf = reg.workflows[workflow_id]
    nodes, edges = [], []
    for n in wf.nodes:
        item = {"id": n.id, "type": n.type, "sets_status": n.sets_status}
        if n.type == "skill":
            ag, sk = reg.agents[n.agent], reg.skills[n.skill]
            item.update(kind="agent" if ag.kind == "ai" else "worker", agent=ag.name, skill=sk.name,
                        model=ag.model, access=ag.access, independent_of=n.independent_of)
        elif n.type == "gate":
            item.update(kind=n.mode, role=n.role, actor=n.actor,
                        auto_when=n.auto_when.model_dump() if n.auto_when else None, debate=n.debate)
        elif n.type == "debate":
            item.update(kind="debate", question=n.question, judge=reg.agents[n.judge].name,
                        panel=[{"agent": reg.agents[p.agent].name, "lens": p.lens, "reserve": p.reserve,
                                "when": p.when.model_dump() if p.when else None} for p in n.panel])
        else:
            item.update(kind="end", outcome=n.outcome, spawns=n.spawns)
        if n.max_visits:
            item["max_visits"] = n.max_visits
        nodes.append(item)
        if n.next:
            edges.append({"from": n.id, "to": n.next, "label": ""})
        if n.route:
            for val, tgt in n.route.cases.items():
                edges.append({"from": n.id, "to": tgt, "label": f"{n.route.field}={val}"})
        if n.on_max_visits:
            edges.append({"from": n.id, "to": n.on_max_visits, "label": f"quá {n.max_visits} lần"})
    return {"id": wf.id, "version": wf.version, "scope": wf.scope, "start": wf.start,
            "initial_status": wf.initial_status, "nodes": nodes, "edges": edges}


def to_mermaid(reg: Registry, workflow_id: str) -> str:
    data = export_workflow(reg, workflow_id)
    shape = {"agent": ("[", "]"), "worker": ("[/", "/]"), "trigger": ("([", "])"),
             "approval": ("{{", "}}"), "checkpoint": ("{{", "}}"), "escalation": ("{{", "}}"),
             "debate": ("[[", "]]"), "end": ("((", "))")}
    lines = ["flowchart TD"]
    for n in data["nodes"]:
        a, b = shape[n["kind"]]
        if n["type"] == "debate":
            label = "debate: " + ", ".join(p["agent"] for p in n["panel"]) + f" · trọng tài {n['judge']}"
        else:
            label = n.get("agent") or (f"{n['kind']}: {n.get('role')}" if n["type"] == "gate" else n.get("outcome"))
        lines.append(f'  {n["id"]}{a}"{n["id"]}<br/>{label}"{b}')
    for e in data["edges"]:
        lines.append(f'  {e["from"]} -->|{e["label"]}| {e["to"]}' if e["label"] else f'  {e["from"]} --> {e["to"]}')
    return "\n".join(lines)
