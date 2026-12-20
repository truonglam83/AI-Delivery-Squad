"""Kiểm tra chéo toàn bộ registry: skill ↔ agent ↔ workflow ↔ contract ↔ tool ↔ trạng thái.

Mỗi lỗi có một mã ngắn để dễ tra (xem docs/SKILL_SYSTEM.md).
"""

from __future__ import annotations

import importlib
import re
import typing
from collections import defaultdict
from pathlib import Path

from src.contracts.artifacts import CONTRACTS, ProjectConfig
from src.registry.loader import Issue, Registry, load_registry
from src.registry.specs import WorkflowSpec

SKILL_DOC_SECTIONS = ("## Mục tiêu", "## Cách làm", "## Đầu ra mẫu", "## Không được làm")


def resolve_callable(ref: str):
    """'src.checks.tests:ac_coverage' → function. Ném ValueError nếu không tìm thấy."""
    if ":" not in ref:
        raise ValueError(f"'{ref}' phải có dạng module:function")
    mod_name, fn_name = ref.split(":", 1)
    try:
        mod = importlib.import_module(mod_name)
    except ImportError as e:
        raise ValueError(f"không import được {mod_name}: {e}") from e
    fn = getattr(mod, fn_name, None)
    if not callable(fn):
        raise ValueError(f"{ref} không phải hàm")
    return fn


def route_values(contract: str, field: str) -> set[str] | None:
    """Tập giá trị hợp lệ để route trên một field (bool hoặc Literal). None nếu không route được."""
    cls = CONTRACTS.get(contract)
    if cls is None:
        return None
    if field in cls.model_fields:
        ann = cls.model_fields[field].annotation
    else:
        prop = getattr(cls, field, None)
        if not isinstance(prop, property):
            return None
        ann = prop.fget.__annotations__.get("return")
    if ann in (bool, "bool"):
        return {"true", "false"}
    if typing.get_origin(ann) is typing.Literal:
        return {str(v) for v in typing.get_args(ann)}
    return None


class Validator:
    def __init__(self, reg: Registry):
        self.reg = reg
        self.issues: list[Issue] = []

    def err(self, code: str, where: str, msg: str) -> None:
        self.issues.append(Issue("error", code, where, msg))

    def warn(self, code: str, where: str, msg: str) -> None:
        self.issues.append(Issue("warning", code, where, msg))

    # ------------------------------------------------------------ run

    def run(self) -> list[Issue]:
        self.check_skills()
        self.check_agents()
        for wf in self.reg.workflows.values():
            self.check_workflow(wf)
        return self.issues

    @property
    def tool_ids(self) -> set[str]:
        return {t.id for t in self.reg.tools.tools} if self.reg.tools else set()

    # ------------------------------------------------------------ skills

    def check_skills(self) -> None:
        root = self.reg.root
        check_owner: dict[str, str] = {}
        used = {s for a in self.reg.agents.values() for s in a.skills}
        for sid, sk in self.reg.skills.items():
            w = f"skills/{self.reg.skill_dirs[sid]}"
            if self.reg.skill_dirs[sid] != sid:
                self.err("SKILL-ID", w, f"tên thư mục phải trùng id '{sid}'")
            for inp in sk.inputs:
                if inp.contract not in CONTRACTS:
                    self.err("REF-CONTRACT", w, f"input {inp.name}: contract '{inp.contract}' không tồn tại")
            if sk.output.contract not in CONTRACTS:
                self.err("REF-CONTRACT", w, f"output: contract '{sk.output.contract}' không tồn tại")
            for r in sk.rules:
                if not (root / "rules" / f"{r}.md").exists():
                    self.err("REF-RULE", w, f"không có rules/{r}.md")
            for k in sk.knowledge:
                if not (root / "knowledge" / f"{k}.md").exists():
                    self.err("REF-KNOW", w, f"không có knowledge/{k}.md")
            for t in sk.tools:
                if t not in self.tool_ids:
                    self.err("REF-TOOL", w, f"tool '{t}' chưa đăng ký trong config/tools.yaml")
            for c in sk.checks:
                if c.id in check_owner:
                    self.err("CHECK-DUP", w, f"check {c.id} đã dùng ở skill {check_owner[c.id]}")
                check_owner[c.id] = sid
                if c.script:
                    try:
                        resolve_callable(c.script)
                    except ValueError as e:
                        self.err("CHECK-SCRIPT", w, f"{c.id}: {e}")
            if sk.implementation:
                try:
                    resolve_callable(sk.implementation)
                except ValueError as e:
                    self.err("IMPL", w, str(e))
            self._check_skill_doc(sid, w)
            if sid not in used:
                self.warn("SKILL-ORPHAN", w, "không agent nào dùng skill này")

    def _check_skill_doc(self, sid: str, where: str) -> None:
        doc = self.reg.skill_docs.get(sid, "")
        sk = self.reg.skills[sid]
        if not doc.strip():
            self.err("SKILL-DOC", where, "thiếu SKILL.md")
            return
        for sec in SKILL_DOC_SECTIONS:
            if sec not in doc:
                self.err("SKILL-DOC", where, f"SKILL.md thiếu mục '{sec}'")
        for st in sk.steps:
            if not re.search(rf"\bBước {st.id}\b", doc):
                self.err("SKILL-DOC", where, f"SKILL.md không hướng dẫn 'Bước {st.id}' (khai báo trong steps)")
        extra = {int(n) for n in re.findall(r"\bBước (\d+)\b", doc)} - {s.id for s in sk.steps}
        if extra:
            self.err("SKILL-DOC", where, f"SKILL.md có bước không khai báo trong steps: {sorted(extra)}")

    # ------------------------------------------------------------ agents

    def check_agents(self) -> None:
        for aid, ag in self.reg.agents.items():
            w = f"agents/{aid}"
            effects = {t.id: t.effect for t in self.reg.tools.tools} if self.reg.tools else {}
            for t in ag.tools_allowed:
                if t not in self.tool_ids:
                    self.err("REF-TOOL", w, f"tool '{t}' chưa đăng ký")
                elif ag.access == "read" and effects[t] == "write":
                    self.err("AGENT-ACCESS", w, f"agent chỉ đọc nhưng được cấp tool ghi '{t}'")
            for sid in ag.skills:
                sk = self.reg.skills.get(sid)
                if sk is None:
                    self.err("AGENT-SKILL", w, f"skill '{sid}' không tồn tại")
                    continue
                want = "llm" if ag.kind == "ai" else "deterministic"
                if sk.kind != want:
                    self.err("AGENT-KIND", w, f"agent {ag.kind} không dùng được skill {sk.kind} '{sid}'")
                missing = set(sk.tools) - set(ag.tools_allowed)
                if missing:
                    self.err("AGENT-TOOL", w, f"skill '{sid}' cần tool chưa cấp cho agent: {sorted(missing)}")

    # ------------------------------------------------------------ workflows

    def check_workflow(self, wf: WorkflowSpec) -> None:
        w = f"workflows/{wf.id}"
        ids = {n.id for n in wf.nodes}
        statuses = set(self.reg.statuses.statuses) if self.reg.statuses else set()

        for key, contract in wf.state.items():
            if contract not in CONTRACTS:
                self.err("WF-STATE", w, f"state '{key}': contract '{contract}' không tồn tại")
        for key in wf.inputs:
            if key not in wf.state:
                self.err("WF-STATE", w, f"input '{key}' không có trong state")
        if wf.start not in ids:
            self.err("WF-REF", w, f"start '{wf.start}' không tồn tại")
            return
        if wf.initial_status and wf.initial_status not in statuses:
            self.err("WF-STATUS", w, f"initial_status '{wf.initial_status}' không hợp lệ")

        bool_flags = {k for k, f in ProjectConfig.model_fields.items() if f.annotation is bool}
        for n in wf.nodes:
            nw = f"{w}#{n.id}"
            for t in n.targets():
                if t not in ids:
                    self.err("WF-REF", nw, f"trỏ tới node không tồn tại '{t}'")
            if n.sets_status and n.sets_status not in statuses:
                self.err("WF-STATUS", nw, f"trạng thái '{n.sets_status}' không có trong statuses.yaml")
            if n.writes and n.writes not in wf.state:
                self.err("WF-STATE", nw, f"writes '{n.writes}' không có trong state")
            for s in n.shows:
                if s not in wf.state:
                    self.err("WF-STATE", nw, f"shows '{s}' không có trong state")
            if n.post_to and n.post_to not in wf.state:
                self.err("WF-POST", nw, f"post_to '{n.post_to}' không có trong state")
            if (n.type == "gate" and n.mode in ("approval", "checkpoint", "escalation") and "issue" in wf.state
                    and not n.post_to):
                self.err("WF-POST", nw, "cổng duyệt của task phải post nhận xét lên GitHub (post_to)")
            if n.type == "skill":
                self._check_skill_node(wf, n, nw)
            elif n.type == "debate":
                self._check_debate_node(wf, n, nw)
            elif n.type == "gate" and n.mode in ("approval", "checkpoint", "escalation"):
                if n.debate and wf.state.get(n.debate) != "DebateVerdict":
                    self.err("WF-DEBATE", nw, f"debate '{n.debate}' phải là state kiểu DebateVerdict")
                if n.auto_when:
                    a = n.auto_when
                    if a.state not in wf.state:
                        self.err("WF-AUTO", nw, f"auto_when.state '{a.state}' không có trong state")
                    else:
                        vals = route_values(wf.state[a.state], a.field)
                        if vals is None or not set(a.values) <= vals:
                            self.err("WF-AUTO", nw, f"auto_when: {wf.state[a.state]}.{a.field} không có giá trị {a.values}")
                self._check_assist(n, nw)
                if n.writes in wf.state and wf.state[n.writes] != "GateDecision":
                    self.err("WF-TYPE", nw, "cổng duyệt phải ghi vào state kiểu GateDecision")
                if n.route.field != "decision":
                    self.err("WF-ROUTE", nw, "cổng duyệt phải route theo 'decision'")
                if set(n.route.cases) != set(n.options):
                    self.err("WF-ROUTE", nw, f"route.cases {sorted(n.route.cases)} phải khớp options {sorted(n.options)}")
                if n.optional_flag and n.optional_flag not in bool_flags:
                    self.err("WF-GATE-FLAG", nw, f"optional_flag '{n.optional_flag}' không phải field bool của ProjectConfig")
            elif n.type == "gate" and n.optional_flag and n.optional_flag not in bool_flags:
                self.err("WF-GATE-FLAG", nw, f"optional_flag '{n.optional_flag}' không phải field bool của ProjectConfig")
            elif n.type == "end" and n.spawns:
                child = self.reg.workflows.get(n.spawns)
                if child is None:
                    self.err("WF-SPAWN", nw, f"workflow con '{n.spawns}' không tồn tại")
                elif child.scope != "issue":
                    self.err("WF-SPAWN", nw, f"workflow con '{n.spawns}' phải có scope=issue")

        if any(i.code in ("WF-REF",) and i.where.startswith(w) for i in self.issues):
            return  # graph hỏng thì bỏ qua các phân tích đồ thị
        self._check_graph(wf, w)
        self._check_dataflow(wf, w)
        self._check_status_flow(wf, w)

    def _check_debate_node(self, wf: WorkflowSpec, n, nw: str) -> None:
        from src.registry.specs import DEBATE_CRITIQUE_SKILL, DEBATE_JUDGE_SKILL

        if n.writes in wf.state and wf.state[n.writes] != "DebateVerdict":
            self.err("WF-TYPE", nw, "debate phải ghi vào state kiểu DebateVerdict")
        for key in n.subject:
            if key not in wf.state:
                self.err("WF-STATE", nw, f"subject '{key}' không có trong state")
        for fb in ([n.feedback] if isinstance(n.feedback, str) else n.feedback or []):
            if wf.state.get(fb) != "GateDecision":
                self.err("WF-DEBATE", nw, f"feedback '{fb}' phải là state kiểu GateDecision")
        vals = route_values("DebateVerdict", "outcome")
        if set(n.route.cases) != vals:
            self.err("WF-ROUTE", nw, f"route.cases phải phủ đúng {sorted(vals)}, đang có {sorted(n.route.cases)}")
        seen = set()
        seats = [p for p in n.panel if not p.reserve]
        if len(seats) > 3:
            self.err("WF-DEBATE", nw, f"hội đồng tối đa 3 agent chính (đang {len(seats)}); agent thêm để reserve, trọng tài mời khi cần")
        for p in n.panel:
            if p.agent in seen:
                self.err("WF-DEBATE", nw, f"agent '{p.agent}' ngồi hai ghế trong panel")
            seen.add(p.agent)
            ag = self.reg.agents.get(p.agent)
            if ag is None:
                self.err("WF-DEBATE", nw, f"panel: agent '{p.agent}' không tồn tại")
            elif DEBATE_CRITIQUE_SKILL not in ag.skills:
                self.err("WF-DEBATE", nw, f"panel: agent '{p.agent}' chưa có skill {DEBATE_CRITIQUE_SKILL}")
            if p.when:
                if p.when.state not in wf.state:
                    self.err("WF-DEBATE", nw, f"panel {p.agent}: when.state '{p.when.state}' không có trong state")
                else:
                    ok = route_values(wf.state[p.when.state], p.when.field)
                    if ok is None or not set(p.when.values) <= ok:
                        self.err("WF-DEBATE", nw, f"panel {p.agent}: {wf.state[p.when.state]}.{p.when.field} không có giá trị {p.when.values}")
        judge = self.reg.agents.get(n.judge)
        if judge is None:
            self.err("WF-DEBATE", nw, f"trọng tài '{n.judge}' không tồn tại")
        else:
            if DEBATE_JUDGE_SKILL not in judge.skills:
                self.err("WF-DEBATE", nw, f"trọng tài '{n.judge}' chưa có skill {DEBATE_JUDGE_SKILL}")
            if judge.access != "read":
                self.err("WF-DEBATE", nw, "trọng tài phải access=read")

    def _check_assist(self, n, nw: str) -> None:
        a = n.assist
        ag, sk = self.reg.agents.get(a.agent), self.reg.skills.get(a.skill)
        if ag is None or sk is None:
            self.err("WF-ASSIST", nw, f"assist: agent '{a.agent}' hoặc skill '{a.skill}' không tồn tại")
            return
        if a.skill not in ag.skills:
            self.err("WF-ASSIST", nw, f"assist: agent '{a.agent}' không có skill '{a.skill}'")
        if ag.access != "read":
            self.err("WF-ASSIST", nw, "assist: agent soạn review phải access=read")
        if sk.output.contract != "GateReviewDraft":
            self.err("WF-ASSIST", nw, "assist: skill phải trả GateReviewDraft")

    def _check_skill_node(self, wf: WorkflowSpec, n, nw: str) -> None:
        ag = self.reg.agents.get(n.agent)
        sk = self.reg.skills.get(n.skill)
        if ag is None:
            self.err("WF-AGENT", nw, f"agent '{n.agent}' không tồn tại")
        if sk is None:
            self.err("WF-SKILL", nw, f"skill '{n.skill}' không tồn tại")
            return
        if ag is not None and n.skill not in ag.skills:
            self.err("WF-AGENT", nw, f"agent '{n.agent}' không có skill '{n.skill}'")
        inputs = {i.name: i for i in sk.inputs}
        for name, key in n.bind.items():
            if name not in inputs:
                self.err("WF-BIND", nw, f"skill '{sk.id}' không có input '{name}'")
                continue
            base, _, field = key.partition(".")  # cho phép đọc một field của state, ví dụ suite_update.suite
            if base not in wf.state:
                self.err("WF-STATE", nw, f"bind {name} → '{key}' không có trong state")
                continue
            got = _field_contract(wf.state[base], field) if field else wf.state[base]
            if got is None:
                self.err("WF-STATE", nw, f"bind {name} → '{key}': {wf.state[base]} không có field contract '{field}'")
            elif got != inputs[name].contract:
                self.err("WF-TYPE", nw, f"input {name} cần {inputs[name].contract}, state '{key}' là {got}")
        for name, inp in inputs.items():
            if inp.required and name not in n.bind:
                self.err("WF-BIND", nw, f"input bắt buộc '{name}' chưa được bind")
        for other in n.independent_of:
            if other not in {x.id for x in wf.nodes}:
                self.err("WF-INDEP", nw, f"independent_of trỏ tới node không tồn tại '{other}'")
                continue
            o = wf.node(other)
            oa = self.reg.agents.get(o.agent) if o.type == "skill" else None
            if ag is None or oa is None:
                self.err("WF-INDEP", nw, f"'{other}' phải là node skill có agent")
                continue
            if ag.access != "read":
                self.err("WF-INDEP", nw, "agent kiểm tra độc lập phải access=read")
            mine, theirs = (sk.model or ag.model), (self.reg.skills[o.skill].model if o.skill in self.reg.skills else None) or oa.model
            if mine == theirs:
                self.err("WF-INDEP", nw, f"agent kiểm tra dùng cùng model '{mine}' với node '{other}'")
            if ag.id == oa.id:
                self.err("WF-INDEP", nw, f"không được tự kiểm tra chính mình ('{other}' cùng agent)")
        if n.writes in wf.state and wf.state[n.writes] != sk.output.contract:
            self.err("WF-TYPE", nw, f"skill trả {sk.output.contract} nhưng writes '{n.writes}' là {wf.state[n.writes]}")
        if n.route:
            vals = route_values(sk.output.contract, n.route.field)
            if vals is None:
                self.err("WF-ROUTE", nw, f"không route được theo '{n.route.field}' của {sk.output.contract} (cần bool hoặc Literal)")
            elif set(n.route.cases) != vals:
                self.err("WF-ROUTE", nw, f"route.cases phải phủ đúng {sorted(vals)}, đang có {sorted(n.route.cases)}")

    # ------------------------------------------------------------ graph analysis

    def _edges(self, wf: WorkflowSpec) -> dict[str, list[str]]:
        return {n.id: n.targets() for n in wf.nodes}

    def _check_graph(self, wf: WorkflowSpec, w: str) -> None:
        edges = self._edges(wf)
        seen, stack = set(), [wf.start]
        while stack:
            x = stack.pop()
            if x in seen:
                continue
            seen.add(x)
            stack.extend(edges[x])
        for n in wf.nodes:
            if n.id not in seen:
                self.err("WF-REACH", f"{w}#{n.id}", "không đi tới được từ start")

        ends = {n.id for n in wf.nodes if n.type == "end"}
        if not ends:
            self.err("WF-TERM", w, "workflow không có node end")
        rev = defaultdict(list)
        for a, ts in edges.items():
            for b in ts:
                rev[b].append(a)
        can_end, stack = set(), list(ends)
        while stack:
            x = stack.pop()
            if x in can_end:
                continue
            can_end.add(x)
            stack.extend(rev[x])
        for n in wf.nodes:
            if n.id in seen and n.id not in can_end:
                self.err("WF-TERM", f"{w}#{n.id}", "không có đường tới node end (kẹt vĩnh viễn)")

        # vòng lặp phải có chốt chặn max_visits
        for scc in _sccs(edges):
            loop = len(scc) > 1 or (scc and scc[0] in edges[scc[0]])
            if not loop:
                continue
            guarded = [x for x in scc if wf.node(x).max_visits]
            if not guarded:
                self.err("WF-LOOP", w, f"vòng lặp {sorted(scc)} không có node nào đặt max_visits")
        for n in wf.nodes:
            if n.on_max_visits == n.id:
                self.err("WF-LOOP", f"{w}#{n.id}", "on_max_visits không được trỏ về chính nó")

    def _check_dataflow(self, wf: WorkflowSpec, w: str) -> None:
        """State key bắt buộc phải chắc chắn có giá trị trên MỌI đường đi tới node."""
        preds = defaultdict(list)  # (pred, pred đã chạy chưa)
        for n in wf.nodes:
            for t in _normal_targets(n):
                preds[t].append((n.id, True))
            if n.on_max_visits:
                # node bị chặn ở lần thăm thứ max+1 nghĩa là nó đã chạy ít nhất max lần → writes đã có
                preds[n.on_max_visits].append((n.id, True))
        everything = set(wf.state)
        avail_in = {n.id: set(everything) for n in wf.nodes}
        avail_in[wf.start] = set(wf.inputs)
        changed = True
        while changed:
            changed = False
            for n in wf.nodes:
                if n.id == wf.start:
                    new = set(wf.inputs)
                else:
                    ps = preds[n.id]
                    new = set(everything)
                    for p, ran in ps:
                        w_p = wf.node(p).writes
                        new &= avail_in[p] | ({w_p} if (ran and w_p) else set())
                if new != avail_in[n.id]:
                    avail_in[n.id] = new
                    changed = True
        for n in wf.nodes:
            for key in n.shows + ([n.auto_when.state] if n.auto_when else []) + ([n.debate] if n.debate else []):
                if key not in avail_in[n.id]:
                    self.err("WF-DATAFLOW", f"{w}#{n.id}", f"'{key}' có thể chưa có giá trị khi tới cổng này")
            for key in n.subject:
                if key not in avail_in[n.id]:
                    self.err("WF-DATAFLOW", f"{w}#{n.id}", f"subject '{key}' có thể chưa có giá trị khi bắt đầu debate")
            if n.type != "skill" or n.skill not in self.reg.skills:
                continue
            required = {i.name for i in self.reg.skills[n.skill].inputs if i.required}
            for name, key in n.bind.items():
                key = key.partition(".")[0]
                if name in required and key not in avail_in[n.id]:
                    self.err("WF-DATAFLOW", f"{w}#{n.id}",
                             f"input bắt buộc '{name}' đọc state '{key}' nhưng có đường đi tới đây mà '{key}' chưa được ghi")

    def _check_status_flow(self, wf: WorkflowSpec, w: str) -> None:
        if not self.reg.statuses or not wf.initial_status:
            return
        allowed = {tuple(t) for t in self.reg.statuses.transitions}
        st_in: dict[str, set[str]] = {n.id: set() for n in wf.nodes}
        st_in[wf.start] = {wf.initial_status}
        changed = True
        while changed:
            changed = False
            for n in wf.nodes:
                out = {n.sets_status} if n.sets_status else st_in[n.id]
                hops = [(t, out) for t in _normal_targets(n)]
                if n.sets_status and n.route and n.route.field in ("merged", "ok"):
                    # merge CI đỏ (merged=false) hay kéo develop xung đột (ok=false): engine giữ trạng thái cũ, không đặt sets_status
                    hops = [(t, st_in[n.id] if k == "false" else out) for k, t in n.route.cases.items()]
                if n.on_max_visits:
                    hops.append((n.on_max_visits, st_in[n.id]))
                for t, carried in hops:
                    if not carried <= st_in[t]:
                        st_in[t] |= carried
                        changed = True
        for n in wf.nodes:
            if not n.sets_status:
                continue
            for s in sorted(st_in[n.id]):
                if s != n.sets_status and (s, n.sets_status) not in allowed:
                    self.err("WF-STATUS", f"{w}#{n.id}", f"chuyển trạng thái {s} → {n.sets_status} không được phép")


def _normal_targets(n) -> list[str]:
    out = [n.next] if n.next else []
    if n.route:
        out.extend(n.route.cases.values())
    return out


def _sccs(edges: dict[str, list[str]]) -> list[list[str]]:
    index, low, on, stack, out = {}, {}, set(), [], []
    counter = [0]

    def visit(v: str) -> None:
        index[v] = low[v] = counter[0]
        counter[0] += 1
        stack.append(v)
        on.add(v)
        for x in edges.get(v, []):
            if x not in index:
                visit(x)
                low[v] = min(low[v], low[x])
            elif x in on:
                low[v] = min(low[v], index[x])
        if low[v] == index[v]:
            comp = []
            while True:
                x = stack.pop()
                on.discard(x)
                comp.append(x)
                if x == v:
                    break
            out.append(comp)

    for v in edges:
        if v not in index:
            visit(v)
    return out


def validate(root: Path | None = None) -> tuple[Registry, list[Issue]]:
    reg, issues = load_registry(root)
    return reg, issues + Validator(reg).run()


def _field_contract(contract: str, field: str) -> str | None:
    """Tên contract của một field trong contract khác, None nếu field không phải contract."""
    from src.contracts.artifacts import CONTRACTS
    cls = CONTRACTS.get(contract)
    f = cls.model_fields.get(field) if cls else None
    ann = getattr(f, "annotation", None)
    return ann.__name__ if isinstance(ann, type) else None
