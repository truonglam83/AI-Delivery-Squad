"""Dựng đồ thị LangGraph từ một workflow YAML.

Mỗi node YAML thành một node LangGraph. Node tự ghi node kế tiếp vào state["next"],
một cạnh điều kiện chung đọc giá trị đó. Cổng người duyệt dùng `interrupt`: đồ thị
dừng, lưu state vào checkpointer, và chạy tiếp khi có quyết định (Command(resume=...)).
"""

from __future__ import annotations

import importlib
import operator
from datetime import datetime, timezone
from typing import Annotated, Any, TypedDict

from langgraph.graph import END, StateGraph
from langgraph.types import interrupt
from pydantic import BaseModel

from src.contracts.artifacts import (
    DebateContext, DebateRoundRecord, DebateSpeech, DebateVerdict, GateContext, GateDecision,
)
from src.engine import debate as D
from src.engine.runners import SkillRunner
from src.engine.samples import contract
from src.registry.loader import Registry
from src.registry.specs import DEBATE_CRITIQUE_SKILL, DEBATE_JUDGE_SKILL, Node, WorkflowSpec


def _merge(a: dict, b: dict) -> dict:
    return {**(a or {}), **(b or {})}


class RunState(TypedDict, total=False):
    data: Annotated[dict, _merge]       # state key → JSON của contract
    visits: Annotated[dict, _merge]     # node id → số lần đã vào
    trace: Annotated[list, operator.add]
    status: str                         # trạng thái issue (todo, in_progress, ...)
    outcome: str                        # success | blocked khi tới node end
    spawns: str
    next: str
    budget: float                       # trần chi phí USD của run (None = không giới hạn)
    failure: dict | None                # skill lỗi hết lượt, chờ người quyết chạy lại hay dừng
    spent: Annotated[float, operator.add]


class EngineError(RuntimeError):
    pass


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _get(data: dict, path: str):
    key, _, field = path.partition(".")
    val = data.get(key)
    if field and isinstance(val, dict):
        val = val.get(field)
    return val


def _route_key(value: Any) -> str:
    return str(value).lower() if isinstance(value, bool) else str(value)


class GraphBuilder:
    def __init__(self, reg: Registry, wf: WorkflowSpec, runner: SkillRunner, ctx=None):
        self.reg, self.wf, self.runner = reg, wf, runner
        self.ctx = ctx  # WorkerContext: có thì post comment và đổi label trên GitHub thật
        self.nodes = {n.id: n for n in wf.nodes}

    # ------------------------------------------------------------ helpers
    def _model(self, state_key: str, value) -> BaseModel | None:
        if value is None:
            return None
        if "." in state_key:
            return value  # field lẻ: truyền nguyên giá trị
        return contract(self.wf.state[state_key]).model_validate(value)

    def _inputs(self, node: Node, data: dict) -> dict:
        skill = self.reg.skills[node.skill]
        required = {i.name for i in skill.inputs if i.required}
        out = {}
        for name, path in node.bind.items():
            val = _get(data, path)
            if val is None:
                if name in required:
                    raise EngineError(f"{node.id}: thiếu input bắt buộc '{name}' (state {path} chưa có)")
                continue
            out[name] = self._model(path, val)
        return out

    def _checks(self, skill_id: str, output: BaseModel, inputs: dict) -> list[str]:
        problems = []
        for chk in self.reg.skills[skill_id].checks:
            if chk.method != "script" or not chk.script:
                continue
            mod, fn = chk.script.split(":")
            try:
                found = getattr(importlib.import_module(mod), fn)(output, inputs)
            except Exception as e:  # check lỗi thì ghi lại, không làm sập run
                found = [f"check lỗi: {type(e).__name__}: {e}"]
            problems += [f"{chk.id} ({chk.severity}): {p}" for p in found]
        return problems

    def _route(self, node: Node, value: Any) -> str:
        key = _route_key(value)
        if key not in node.route.cases:
            raise EngineError(f"{node.id}: route {node.route.field}={key!r} không có trong {list(node.route.cases)}")
        return node.route.cases[key]

    def _visit(self, node: Node, state: RunState) -> tuple[int, str | None]:
        """Trả (lần vào, node chuyển hướng nếu vượt max_visits)."""
        n = (state.get("visits") or {}).get(node.id, 0) + 1
        if node.max_visits and n > node.max_visits:
            return n, node.on_max_visits
        return n, None

    def _actor(self, node: Node, data: dict) -> str | None:
        a = data.get("assignment") or {}
        return {"assignee": a.get("developer"), "reviewer": a.get("reviewer"),
                "tester": a.get("tester"), "lead": a.get("lead")}.get(node.actor or "")

    def _post(self, node: Node, value: BaseModel, data: dict) -> dict | None:
        if not node.post_to:
            return None
        from src.workers.github_comments import format_comment

        ref = data.get("pull_request") if node.post_to == "pull_request" else data.get("issue")
        number = (ref or {}).get("number")
        try:
            body, summary = format_comment(value)
        except Exception as e:
            body, summary = f"(không định dạng được: {e})", type(value).__name__
        if not body:  # formatter báo không có gì cần người đọc (vd branch đã bằng develop)
            return None
        ev = {"event": "comment", "node": node.id, "target": node.post_to, "number": number,
              "title": summary.splitlines()[0][:100] if summary else type(value).__name__, "body": body}
        if self.ctx is not None and number:
            from src.workers.github_comments import post_node_result

            try:
                ev["url"] = post_node_result(node.id, node.post_to, number, value, self.ctx).comment_url
            except Exception as e:  # không làm hỏng run vì một comment
                ev["error"] = f"post lỗi: {e}"
        return ev

    def _set_status(self, status: str, data: dict) -> dict:
        ev = {"event": "status", "status": status}
        number = (data.get("issue") or {}).get("number")
        if self.ctx is not None and number:
            labels = [self.ctx.status_labels.get(status, f"status: {status}"), self.ctx.type_labels["task"]]
            try:
                self.ctx.github.set_labels(number, labels)
            except Exception as e:
                ev["error"] = f"đổi label lỗi: {e}"
        return ev

    def _confirm_label(self, data: dict, status: str | None, on: bool, extra: list[str] | None = None) -> dict | None:
        """Gắn label need: confirm khi task dừng chờ người, gỡ khi người đã chốt. Không có label này thì task tự chạy."""
        number = (data.get("issue") or {}).get("number")
        if self.ctx is None or self.ctx.github is None or not number:
            return None
        ev = {"event": "label", "label": self.ctx.confirm_label, "on": on, "at": _now()}
        try:
            if on:
                self.ctx.github.add_labels(number, [self.ctx.confirm_label, *(extra or [])])
            else:  # gỡ bằng cách đặt lại label trạng thái
                self.ctx.github.set_labels(number, [self.ctx.status_labels.get(status or "", f"status: {status}"),
                                                    self.ctx.type_labels["task"]])
        except Exception as e:
            ev["error"] = f"đổi label lỗi: {e}"
        return ev

    def _mention(self, node: Node, data: dict, payload: dict, visit: int) -> None:
        """Mention trên GitHub người cần chốt khi task dừng ở cổng người (need: confirm), để họ được GitHub báo.

        Một lần cho mỗi lần dừng (issue, cổng, lượt): node chạy lại khi resume nên nhớ trong ctx để không mention lặp."""
        number = (data.get("issue") or {}).get("number")
        if self.ctx is None or self.ctx.github is None or not number:
            return
        key = (number, node.id, visit)
        if key in self.ctx.mentioned:
            return
        self.ctx.mentioned.add(key)
        who = payload.get("actor")
        verdict = data.get(node.debate) if node.debate else None
        question = (verdict or {}).get("question") or (node.assist.question if node.assist else "") or node.id
        lines = [f"{'@' + who if who else 'Cần người'} cần bạn chốt ở cổng `{node.id}` (label `{self.ctx.confirm_label}`).",
                 "", f"**Câu hỏi:** {question}"]
        reasons = list(payload.get("escalation") or [])
        ev = data.get("evidence") or {}
        if node.id == "g_evidence" and ev.get("evidence_url"):
            lines.append(f"**Evidence:** {ev['evidence_url']}")
        if reasons:
            lines += ["**Vì sao agent không tự chạy tiếp:**", *[f"- {r}" for r in reasons]]
        lines += ["", "Mở web của dự án để xem biên bản debate, sửa nhận xét agent soạn sẵn rồi chốt."]
        body = "\n".join(lines)
        try:
            self.ctx.github.comment(number, body)
            pr = (data.get("pull_request") or {}).get("number")
            if node.id == "g3_peer_review" and pr:  # reviewer làm việc trên MR: báo cả ở MR
                self.ctx.github.comment(pr, body)
        except Exception:  # noqa: BLE001 - mention lỗi không được làm dừng run
            self.ctx.mentioned.discard(key)

    # ------------------------------------------------------------ nodes
    def _skill_node(self, node: Node):
        def run(state: RunState) -> dict:
            n, jump = self._visit(node, state)
            if jump:
                return {"visits": {node.id: n}, "next": jump,
                        "trace": [{"event": "max_visits", "node": node.id, "to": jump, "at": _now()}]}
            data = state.get("data") or {}
            agent, skill = self.reg.agents[node.agent], self.reg.skills[node.skill]
            guard = self._failure_guard(node, state) or self._budget_guard(node, state)
            if guard is not None:
                return guard
            inputs = self._inputs(node, data)
            attempts = skill.failure.max_attempts if getattr(self.runner, "retries_help", False) else 1
            usage = {"input_tokens": 0, "output_tokens": 0, "cache_read": 0, "cost_usd": 0.0, "calls": 0, "model": ""}
            feedback, output, problems = None, None, []
            for attempt in range(1, attempts + 1):
                try:
                    output = self.runner.run(agent, skill, inputs, feedback)
                except Exception as e:
                    self._add_usage(usage)
                    return self._failed(node, skill, n, str(e), usage)
                self._add_usage(usage)
                problems = self._checks(skill.id, output, inputs)
                blockers = [p for p in problems if "(blocker)" in p]
                if not blockers or attempt == attempts:
                    break
                feedback = blockers
            exhausted = any("(blocker)" in p for p in problems) and attempts > 1
            trace = [{"event": "skill", "node": node.id, "agent": agent.name, "skill": skill.id,
                      "runner": self.runner.name, "writes": node.writes, "visit": n, "attempts": attempt,
                      "problems": problems, "exhausted": exhausted, "usage": usage, "at": _now()}]
            posted = self._post(node, output, data)
            if posted:
                trace.append(posted)
            nxt = self._route(node, getattr(output, node.route.field)) if node.route else node.next
            if exhausted and skill.failure.on_exhausted == "escalate" and "escalate" in self.nodes:
                nxt = "escalate"
                trace.append({"event": "escalate", "node": node.id, "reason": "hết lượt chạy lại, check vẫn chặn"})
            upd: dict = {"data": {node.writes: output.model_dump(mode="json")}, "visits": {node.id: n},
                         "trace": trace, "next": nxt, "spent": usage["cost_usd"]}
            # MR chưa merge vì CI đỏ (merged=false) thì giữ trạng thái cũ, không chuyển Need test
            # Branch xung đột khi kéo develop (ok=false) cũng vậy
            if node.sets_status and getattr(output, "merged", True) is not False and getattr(output, "ok", True) is not False:
                upd["status"] = node.sets_status
                trace.append({**self._set_status(node.sets_status, {**data, node.writes: upd["data"][node.writes]}), "node": node.id})
            return upd
        return run

    def _add_usage(self, usage: dict) -> None:
        u = getattr(self.runner, "last_usage", None)
        if not u:
            return
        for k in ("input_tokens", "output_tokens", "cache_read", "cost_usd", "calls"):
            usage[k] += getattr(u, k, 0)
        usage["model"] = getattr(u, "model", "") or usage["model"]

    def _failed(self, node: Node, skill, n: int, error: str, usage: dict) -> dict:
        trace = [{"event": "failed", "node": node.id, "skill": skill.id, "error": error[:500], "usage": usage, "at": _now()}]
        if skill.failure.on_exhausted == "escalate" and "escalate" in self.nodes:
            return {"visits": {node.id: n}, "trace": trace, "next": "escalate", "spent": usage["cost_usd"]}
        # Không có H9 trong workflow: quay lại chính node này, lần vào sau sẽ dừng hỏi người trước khi gọi LLM
        return {"trace": trace, "failure": {"node": node.id, "error": error[:1000]}, "next": node.id, "spent": usage["cost_usd"]}

    def _failure_guard(self, node: Node, state: RunState) -> dict | None:
        f = state.get("failure")
        if not f or f.get("node") != node.id:
            return None
        resp = interrupt({"gate": "skill_failed", "mode": "approval", "role": "lead", "actor": None,
                          "options": ["approve", "reject"], "shows": [],
                          "draft": {"text": f"Bước {node.id} lỗi: {f['error']}\nApprove để chạy lại, Reject để dừng run."}}) or {}
        ev = {"event": "gate", "node": "skill_failed", "mode": "approval", "decision": resp.get("decision"),
              "actor": resp.get("actor"), "comment": resp.get("comment", ""), "at": _now()}
        if resp.get("decision") != "approve":
            return {"trace": [ev], "outcome": "blocked", "next": END, "failure": None}
        return {"trace": [ev], "failure": None, "next": node.id}

    def _budget_guard(self, node: Node, state: RunState) -> dict | None:
        """Chạm trần chi phí: dừng chờ người quyết cho chạy tiếp (nâng trần) hay dừng run."""
        budget, spent = state.get("budget"), state.get("spent") or 0.0
        if not budget or spent < budget:
            return None
        resp = interrupt({"gate": "budget_limit", "mode": "approval", "role": "lead", "actor": None,
                          "options": ["approve", "reject"], "shows": [],
                          "draft": {"text": f"Run đã tiêu {spent:.2f} USD, chạm trần {budget:.2f} USD trước bước {node.id}."}})
        resp = resp or {}
        ev = {"event": "gate", "node": "budget_limit", "mode": "approval", "decision": resp.get("decision"),
              "actor": resp.get("actor"), "comment": f"đã tiêu {spent:.2f}/{budget:.2f} USD", "at": _now()}
        if resp.get("decision") != "approve":
            return {"trace": [ev], "outcome": "blocked", "next": END}
        # Cho chạy tiếp: nâng trần thêm đúng mức ban đầu; node này chạy lại từ đầu
        return {"trace": [ev], "budget": spent + budget, "next": node.id}

    def _gate_node(self, node: Node):
        def run(state: RunState) -> dict:
            n, jump = self._visit(node, state)
            if jump:
                return {"visits": {node.id: n}, "next": jump,
                        "trace": [{"event": "max_visits", "node": node.id, "to": jump, "at": _now()}]}
            data = state.get("data") or {}
            auto = None
            if node.optional_flag and not (data.get("project") or {}).get(node.optional_flag, True):
                auto = f"cổng tắt ({node.optional_flag}=false)"
            if (node.auto_when and _route_key(_get(data, f"{node.auto_when.state}.{node.auto_when.field}")) in node.auto_when.values
                    and node.id not in D.policy_of(data)[0].always_human):
                auto = f"tự duyệt ({node.auto_when.state}.{node.auto_when.field})"
            auto_decision = "approve"
            if node.mode == "escalation" and not auto:
                hit = D.gate_auto(node, data)
                if hit:
                    auto_decision, auto = hit

            if auto:
                resp = {"decision": auto_decision, "actor": "engine", "comment": auto}
            else:
                draft = None
                if node.assist:
                    a = node.assist
                    ctx = GateContext(
                        gate_id=node.id, question=a.question, options=node.options,
                        artifacts={k: data[k] for k in node.shows if k in data},
                        reviewer_name=self._actor(node, data) or node.role or "reviewer",
                        addressee=(data.get("assignment") or {}).get("developer") or "team")
                    try:
                        draft = self.runner.run(self.reg.agents[a.agent], self.reg.skills[a.skill],
                                                {"context": ctx}).model_dump(mode="json")
                    except Exception as e:
                        draft = {"error": str(e)}
                payload = {
                    "gate": node.id, "mode": node.mode, "role": node.role,
                    "actor": self._actor(node, data), "options": node.options,
                    "shows": [k for k in node.shows if k in data], "draft": draft,
                }
                if node.mode == "escalation":
                    # Vì sao debate không tự chốt được: người đọc dòng này trước khi đọc chi tiết
                    payload["escalation"] = D.escalation_reasons(node, data)
                    payload["debate"] = node.debate
                if node.mode != "trigger":
                    self._confirm_label(data, state.get("status"), True, node.labels)  # chạy lại khi resume: add là idempotent
                    self._mention(node, data, payload, n)
                resp = interrupt(payload)
            resp = resp or {}
            trace = [{"event": "gate", "node": node.id, "mode": node.mode, "visit": n,
                      "decision": resp.get("decision", "run"), "actor": resp.get("actor"),
                      "comment": resp.get("comment", ""), "auto": bool(auto), "at": _now()}]
            if not auto and node.mode != "trigger":
                off = self._confirm_label(data, state.get("status"), False)
                if off:
                    trace.append(off)
            upd: dict = {"visits": {node.id: n}, "trace": trace}
            # Cổng xử lý vượt giới hạn (H9) quyết tiếp tục: đếm lại vòng của các node dẫn tới nó
            reset = {o.id: 0 for o in self.wf.nodes if o.on_max_visits == node.id}
            if reset and resp.get("decision") == "approve":
                upd["visits"] = {**reset, node.id: n}
            if node.mode == "trigger":
                upd["next"] = node.next
                return upd
            decision = resp.get("decision")
            if decision not in node.options:
                raise EngineError(f"{node.id}: quyết định {decision!r} không hợp lệ, chọn một trong {node.options}")
            gd = GateDecision(gate_id=node.id, decision=decision, actor=resp.get("actor") or "unknown",
                              comment=resp.get("comment", ""), decided_at=datetime.now(timezone.utc))
            if node.writes:
                upd["data"] = {node.writes: gd.model_dump(mode="json")}
            posted = self._post(node, gd, data)
            if posted:
                trace.append(posted)
            upd["next"] = self._route(node, decision) if node.route else node.next
            return upd
        return run

    def _call(self, agent, skill, inputs: dict, usage: dict):
        """Gọi một skill có check: blocker thì cho chạy lại với feedback (runner thật). Trả (output, problems)."""
        attempts = skill.failure.max_attempts if getattr(self.runner, "retries_help", False) else 1
        feedback, output, problems = None, None, []
        for attempt in range(1, attempts + 1):
            output = self.runner.run(agent, skill, inputs, feedback)
            self._add_usage(usage)
            problems = self._checks(skill.id, output, inputs)
            blockers = [p for p in problems if "(blocker)" in p]
            if not blockers or attempt == attempts:
                break
            feedback = blockers
        return output, problems

    def _debate_node(self, node: Node):
        """Hội đồng agent tranh luận một vòng: từng thành viên nói lần lượt, trọng tài chấm, engine áp luật."""

        def run(state: RunState) -> dict:
            n, jump = self._visit(node, state)
            if jump:
                return {"visits": {node.id: n}, "next": jump,
                        "trace": [{"event": "max_visits", "node": node.id, "to": jump, "at": _now()}]}
            guard = self._failure_guard(node, state) or self._budget_guard(node, state)
            if guard is not None:
                return guard
            data = state.get("data") or {}
            raw_prev = data.get(node.writes)
            previous = DebateVerdict.model_validate(raw_prev) if raw_prev else None
            if previous and previous.debate_id != node.id:
                previous = None
            # Góp ý mới nhất của người trong các cổng feedback (vd. tester ở H8 hoặc Lead ở H11)
            fbs = [data.get(k) for k in ([node.feedback] if isinstance(node.feedback, str) else node.feedback or [])]
            fb = max((f for f in fbs if f), key=lambda f: str(f.get("decided_at") or ""), default=None)
            fb_at = str((fb or {}).get("decided_at") or "")
            rnd, cycle, in_cycle = D.round_info(previous, fb_at)
            policy, max_rounds = D.policy_of(data)
            max_rounds = min(max_rounds, node.max_visits or max_rounds)
            subject = {k: data[k] for k in node.subject if k in data}
            history = list(previous.rounds) if previous else []
            active, reserve = D.panel_for(node, data, previous)
            usage = {"input_tokens": 0, "output_tokens": 0, "cache_read": 0, "cost_usd": 0.0, "calls": 0, "model": ""}
            critique, judge_skill = self.reg.skills[DEBATE_CRITIQUE_SKILL], self.reg.skills[DEBATE_JUDGE_SKILL]

            def ctx(speaker: str, lens: str, current: list) -> DebateContext:
                return DebateContext(
                    debate_id=node.id, question=node.question or "", round=rnd, max_rounds=max_rounds,
                    speaker=speaker, lens=lens, subject=subject, history=history, current=current,
                    human_feedback=(fb or {}).get("comment", "") if fb_at else "", reserve=reserve)

            trace: list[dict] = [{"event": "debate_start", "node": node.id, "round": rnd, "cycle": cycle,
                                  "panel": [p.agent for p in active], "reserve": reserve, "at": _now()}]
            speeches: list[DebateSpeech] = []
            try:
                for p in active:
                    turn, problems = self._call(self.reg.agents[p.agent], critique, {"context": ctx(p.agent, p.lens, speeches)}, usage)
                    speeches.append(DebateSpeech(agent=p.agent, lens=p.lens, turn=turn))
                    trace.append({"event": "debate_turn", "node": node.id, "round": rnd, "agent": self.reg.agents[p.agent].name,
                                  "agent_id": p.agent, "stance": turn.stance, "points": len(turn.points),
                                  "blockers": sum(1 for x in turn.points if x.severity == "blocker"),
                                  "resolved": len(turn.resolved), "rebuttals": len(turn.rebuttals),
                                  "note": turn.note, "problems": problems, "at": _now()})
                judgement, problems = self._call(self.reg.agents[node.judge], judge_skill, {"context": ctx("judge", "", speeches)}, usage)
            except Exception as e:
                trace.append({"event": "failed", "node": node.id, "skill": "debate", "error": str(e)[:500], "usage": usage, "at": _now()})
                return {"trace": trace, "failure": {"node": node.id, "error": str(e)[:1000]}, "next": node.id,
                        "spent": usage["cost_usd"]}
            record = DebateRoundRecord(round=rnd, cycle=cycle, feedback_at=fb_at, speeches=speeches, judgement=judgement)
            outcome, reasons = D.apply_policy(judgement, speeches, in_cycle, max_rounds, policy)
            v = D.verdict(node, previous, record, judgement, outcome, reasons)
            trace.append({"event": "debate", "node": node.id, "round": rnd, "cycle": cycle, "judge": self.reg.agents[node.judge].name,
                          "judge_outcome": judgement.outcome, "outcome": outcome, "confidence": judgement.confidence,
                          "risk": judgement.risk, "unresolved": len(judgement.unresolved), "invite": judgement.invite,
                          "reasons": reasons, "summary": judgement.summary, "problems": problems, "usage": usage,
                          "writes": node.writes, "visit": n, "at": _now()})
            posted = self._post(node, v, data)
            if posted:
                trace.append(posted)
            upd: dict = {"data": {node.writes: v.model_dump(mode="json")}, "visits": {node.id: n}, "trace": trace,
                         "next": self._route(node, outcome), "spent": usage["cost_usd"]}
            if node.sets_status:
                upd["status"] = node.sets_status
                trace.append({**self._set_status(node.sets_status, data), "node": node.id})
            return upd
        return run

    def _end_node(self, node: Node):
        def run(state: RunState) -> dict:
            upd: dict = {"outcome": node.outcome or "success", "next": END,
                         "trace": [{"event": "end", "node": node.id, "outcome": node.outcome, "spawns": node.spawns, "at": _now()}]}
            if node.spawns:
                upd["spawns"] = node.spawns
            if node.sets_status:
                upd["status"] = node.sets_status
            return upd
        return run

    # ------------------------------------------------------------ build
    def build(self, checkpointer=None):
        g = StateGraph(RunState)
        for node in self.wf.nodes:
            make = {"skill": self._skill_node, "gate": self._gate_node, "end": self._end_node,
                    "debate": self._debate_node}[node.type]
            g.add_node(node.id, make(node))
        g.set_entry_point(self.wf.start)
        targets = {nid: nid for nid in self.nodes} | {END: END}
        for node in self.wf.nodes:
            if node.type == "end":
                g.add_edge(node.id, END)
            else:
                g.add_conditional_edges(node.id, lambda s: s.get("next") or END, targets)
        return g.compile(checkpointer=checkpointer)
