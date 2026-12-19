"""Engine: tạo run, chạy tới cổng tiếp theo, nhận quyết định, sinh run con.

Mỗi run là một thread LangGraph (thread_id = run id), state lưu trong SQLite nên
dừng ở cổng nhiều ngày rồi chạy tiếp vẫn được. Bảng `runs` ghi thông tin run.
"""

from __future__ import annotations

import sqlite3

import yaml
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.types import Command
from pydantic import BaseModel

from src.engine.graph import GraphBuilder
from src.engine.runners import HAPPY_PATH, FakeSkillRunner, SkillRunner
from src.engine.samples import contract
from src.kg.sync import KnowledgeSync
from src.registry.loader import load_registry

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_DB = ROOT / ".runs" / "engine.sqlite"


def knowledge_db_for(engine_db: Path | str) -> Path:
    """.runs/engine.sqlite -> .runs/knowledge.sqlite; project-<id>.sqlite -> project-<id>-knowledge.sqlite (mỗi repo một graph)."""
    p = Path(engine_db)
    return p.parent / ("knowledge.sqlite" if p.name == "engine.sqlite" else f"{p.stem}-knowledge.sqlite")


@dataclass
class RunView:
    run_id: str
    workflow: str
    parent: str | None
    label: str
    state: str            # waiting | done | blocked | failed
    waiting: dict | None  # payload của cổng đang chờ
    status: str | None    # trạng thái issue
    trace: list
    data_keys: list[str]
    spawns: str | None
    spent: float = 0.0
    budget: float | None = None


class Engine:
    def __init__(self, db: Path | str = DEFAULT_DB, runners: dict[str, SkillRunner] | None = None,
                 default_budget: float | None = None, llm_client=None, github=None, base_branch: str = "develop",
                 repo_dir: Path | str | None = None, sdk_query=None, sdk_options_fn=None, sdk_options_cls=None,
                 docs_dir: Path | str | None = None, test_command: str | None = None,
                 github_env: dict[str, str] | None = None, knowledge: bool | KnowledgeSync = True):
        self.reg, issues = load_registry(ROOT)
        errors = [i for i in issues if i.level == "error"]
        if errors:
            raise RuntimeError("Registry lỗi, chạy `python -m src.registry validate`: " + errors[0].message)
        # Tên runner → người chạy skill. Bước 2 sẽ thêm "llm".
        self.runners = runners or {"fake": FakeSkillRunner(), "fake-happy": FakeSkillRunner(HAPPY_PATH)}
        self.default_budget = default_budget
        self.llm_client = llm_client  # client giả cho test; None = anthropic.Anthropic() khi cần
        # GitHub cho worker và comment post_to. None = GitHub giả trong bộ nhớ (không đụng repo thật)
        from src.engine.fake_github import FakeGitHub
        from src.workers.context import WorkerContext

        statuses = yaml.safe_load((ROOT / "workflows" / "statuses.yaml").read_text(encoding="utf-8"))
        self.github = github or FakeGitHub()
        self.repo_dir, self.base_branch = repo_dir, base_branch
        self._sdk = {k: v for k, v in (("query_fn", sdk_query), ("options_fn", sdk_options_fn), ("options_cls", sdk_options_cls),
                                       ("docs_dir", Path(docs_dir) if docs_dir else None), ("test_command", test_command),
                                       ("github_env", github_env)) if v}
        self.ctx = WorkerContext(github=self.github, status_labels=statuses["labels"], base_branch=base_branch)
        if str(db) != ":memory:":
            Path(db).parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(str(db), check_same_thread=False)
        self.conn.execute("""CREATE TABLE IF NOT EXISTS runs (
            run_id TEXT PRIMARY KEY, workflow TEXT, parent TEXT, label TEXT, state TEXT, created TEXT, runner TEXT)""")
        self.saver = SqliteSaver(self.conn)
        # Knowledge graph dự án (src/kg): mọi run của dự án được index tuần tự sau từng bước,
        # lưu cạnh DB của engine (.runs/knowledge.sqlite). knowledge=False để tắt.
        if knowledge is True:
            kg_db = ":memory:" if str(db) == ":memory:" else knowledge_db_for(db)
            knowledge = KnowledgeSync(kg_db, repo_dir)
        self.knowledge: KnowledgeSync | None = knowledge or None
        self._graphs: dict[tuple[str, str], object] = {}

    # ------------------------------------------------------------ internals
    def _graph(self, wf_id: str, runner: str):
        key = (wf_id, runner)
        if key not in self._graphs:
            self._ensure_runner(runner)
            wf = self.reg.workflows[wf_id]
            self._graphs[key] = GraphBuilder(self.reg, wf, self.runners[runner], self.ctx if runner in ("claude", "fake-worker") else None).build(self.saver)
        return self._graphs[key]

    def _ensure_runner(self, runner: str) -> None:
        if runner in self.runners:
            return
        from src.engine.runners import MixedRunner, WorkerRunner

        if runner == "claude":
            # Claude thật cho skill llm, worker thật (GitHub theo self.github) cho skill deterministic
            from src.engine.agent_sdk import AgentSdkRunner, RoutedLLM, Worktrees
            from src.engine.llm import ClaudeSkillRunner

            wt = Worktrees(self.repo_dir, base=self.base_branch) if self.repo_dir else None
            llm = RoutedLLM(ClaudeSkillRunner(self.reg, client=self.llm_client), AgentSdkRunner(self.reg, wt, **self._sdk))
            self.runners["claude"] = MixedRunner(llm, WorkerRunner(self.ctx), "claude")
            return
        if runner == "fake-worker":
            # Agent giả (mẫu, đường suôn sẻ) + worker thật: kiểm phần GitHub mà không tốn token
            self.runners["fake-worker"] = MixedRunner(FakeSkillRunner(HAPPY_PATH), WorkerRunner(self.ctx), "fake-worker")
            return
        raise KeyError(f"Không có runner {runner}; có: {sorted(set(self.runners) | {'claude', 'fake-worker'})}")

    def _graph_of(self, run_id: str):
        row = self.conn.execute("SELECT workflow, runner FROM runs WHERE run_id=?", (run_id,)).fetchone()
        if not row:
            raise KeyError(f"Không có run {run_id}")
        return self._graph(*row)

    def _row(self, run_id: str):
        row = self.conn.execute("SELECT run_id, workflow, parent, label, state FROM runs WHERE run_id=?", (run_id,)).fetchone()
        if not row:
            raise KeyError(f"Không có run {run_id}")
        return row

    def _cfg(self, run_id: str) -> dict:
        return {"configurable": {"thread_id": run_id}, "recursion_limit": 200}

    def _kg_step(self, run_id: str) -> None:
        if not self.knowledge:
            return
        data = self.data(run_id)
        project = self.knowledge.on_step(run_id, data)
        sdk = getattr(getattr(self.runners.get("claude"), "llm", None), "sdk", None)
        if sdk is not None:  # agent viết code hỏi đúng graph của dự án đang chạy
            sdk.kg_env = self.knowledge.env(project)

    def _advance(self, run_id: str, payload) -> RunView:
        graph = self._graph_of(run_id)
        try:
            self._kg_step(run_id)  # chạy tiếp sau cổng: agent cần env graph đúng dự án ngay bước đầu
            # stream thay vì invoke: chạy y hệt, nhưng sau mỗi bước cập nhật knowledge graph của dự án
            for _ in graph.stream(payload, self._cfg(run_id), stream_mode="updates"):
                self._kg_step(run_id)
        except Exception:
            self.conn.execute("UPDATE runs SET state='failed' WHERE run_id=?", (run_id,))
            self.conn.commit()
            raise
        view = self.view(run_id)
        self.conn.execute("UPDATE runs SET state=? WHERE run_id=?", (view.state, run_id))
        self.conn.commit()
        return view

    # ------------------------------------------------------------ public
    def start(self, wf_id: str, inputs: dict[str, BaseModel | dict], label: str = "", parent: str | None = None,
              runner: str = "fake", budget_usd: float | None = None, run_id: str | None = None) -> RunView:
        wf = self.reg.workflows[wf_id]
        missing = set(wf.inputs) - set(inputs)
        if missing:
            raise ValueError(f"Workflow {wf_id} thiếu input: {sorted(missing)}")
        data = {}
        for k, v in inputs.items():
            model = contract(wf.state[k])
            data[k] = (v if isinstance(v, BaseModel) else model.model_validate(v)).model_dump(mode="json")
        run_id = run_id or f"{wf_id}-{uuid.uuid4().hex[:6]}"
        self._ensure_runner(runner)
        self.conn.execute("INSERT INTO runs VALUES (?,?,?,?,?,?,?)",
                          (run_id, wf_id, parent, label or wf_id, "running", datetime.now(timezone.utc).isoformat(), runner))
        self.conn.commit()
        init = {"data": data, "visits": {}, "trace": [{"event": "start", "workflow": wf_id, "runner": runner}]}
        if wf.initial_status:
            init["status"] = wf.initial_status
        if budget_usd or self.default_budget:
            init["budget"] = budget_usd or self.default_budget
        return self._advance(run_id, init)

    def decide(self, run_id: str, decision: str | None = None, actor: str = "human", comment: str = "") -> RunView:
        view = self.view(run_id)
        if not view.waiting:
            raise ValueError(f"Run {run_id} không chờ cổng nào (trạng thái: {view.state})")
        resp = {"actor": actor, "comment": comment}
        if decision:
            resp["decision"] = decision
        return self._advance(run_id, Command(resume=resp))

    def view(self, run_id: str) -> RunView:
        rid, wf_id, parent, label, _ = self._row(run_id)
        snap = self._graph_of(rid).get_state(self._cfg(rid))
        v = snap.values or {}
        waiting = None
        for t in snap.tasks or ():
            for itr in getattr(t, "interrupts", ()) or ():
                waiting = itr.value
        if waiting:
            state = "waiting"
        elif v.get("outcome"):
            state = "done" if v["outcome"] == "success" else "blocked"
        else:
            state = "running"
        return RunView(rid, wf_id, parent, label, state, waiting, v.get("status"),
                       v.get("trace") or [], sorted((v.get("data") or {}).keys()), v.get("spawns"),
                       v.get("spent") or 0.0, v.get("budget"))

    def data(self, run_id: str) -> dict:
        return (self._graph_of(run_id).get_state(self._cfg(run_id)).values or {}).get("data") or {}

    def runs(self) -> list[tuple]:
        return self.conn.execute("SELECT run_id, workflow, parent, label, state, created, runner FROM runs ORDER BY created").fetchall()

    def spawn_children(self, run_id: str) -> list[RunView]:
        """Run project xong: mở một run task cho mỗi issue đã tạo."""
        view = self.view(run_id)
        if view.state != "done" or not view.spawns:
            return []
        if self.conn.execute("SELECT 1 FROM runs WHERE parent=?", (run_id,)).fetchone():
            return []  # đã sinh rồi
        child_wf = self.reg.workflows[view.spawns]
        runner = self.conn.execute("SELECT runner FROM runs WHERE run_id=?", (run_id,)).fetchone()[0]
        d = self.data(run_id)
        tasks = {t["id"]: t for t in (d.get("tasks") or {}).get("tasks", [])}
        assigns = {a["task_id"]: a for a in (d.get("assignments") or {}).get("assignments", [])}
        out = []
        for issue in (d.get("issues") or {}).get("issues", []):
            tid = issue["task_id"]
            task = tasks.get(tid) or next(iter(tasks.values()))
            assignment = assigns.get(tid) or {**next(iter(assigns.values())), "task_id": tid, "issue_number": issue["number"]}
            inputs = {"task": task, "issue": issue, "assignment": assignment}
            for k in child_wf.inputs:
                if k not in inputs and k in d:
                    inputs[k] = d[k]
            out.append(self.start(view.spawns, inputs, label=f"#{issue['number']} {tid}", parent=run_id, runner=runner))
        return out
