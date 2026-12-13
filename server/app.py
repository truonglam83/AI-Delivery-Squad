"""FastAPI cho Workspace, nối với engine (src/engine).

Chạy:  uvicorn server.app:app --port 8080
Web:   cd web && VITE_API_MODE=http npm run dev

Bản này chạy engine với agent giả (fake-happy), một workspace demo lấy từ
config/project.demo.yaml. Lần đầu khởi động server tự chạy flow dự án (tự duyệt
H1, H2 thay PM và Lead) để có sẵn issue; từ đó mọi cổng của task do người bấm trên UI.
Chưa có: GitHub thật, kết nối git, preview, đổi reviewer.
"""

from __future__ import annotations

import asyncio
import json
import os
import threading
from datetime import datetime, timezone
from pathlib import Path

import yaml
from fastapi import FastAPI, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from server import mapping
from src.engine.core import ROOT, Engine
from src.registry.export import export_workflow

WS_ID = "demo"
# Cấu hình bằng biến môi trường (mặc định: demo với agent giả, tự duyệt H1/H2)
PROJECT_FILE = Path(os.environ.get("ADS_PROJECT_FILE", ROOT / "config" / "project.demo.yaml"))
RUNNER = os.environ.get("ADS_RUNNER", "fake-happy")            # fake-happy | fake-worker | claude
AUTO_APPROVE_PROJECT = os.environ.get("ADS_AUTO_APPROVE_PROJECT", "1" if RUNNER.startswith("fake") else "0") == "1"
DOCS = [p for p in os.environ.get("ADS_DOCS", "").split(",") if p]  # tài liệu đầu vào, mặc định samples/
BUDGET = float(os.environ["ADS_BUDGET_USD"]) if os.environ.get("ADS_BUDGET_USD") else None
if RUNNER == "claude" and not BUDGET:
    raise SystemExit("ADS_RUNNER=claude cần ADS_BUDGET_USD (trần chi phí mỗi run). Chạy `python -m src.engine preflight` để kiểm tra.")
NAMES = {"mai": "Mai (PM)", "ha": "Hà (BA)", "lan": "Lan (Lead)", "an": "An", "chi": "Chi", "binh": "Bình (Tester)"}


class RunBody(BaseModel):
    actor: str


class ProjectGateBody(BaseModel):
    decision: str
    actor: str
    comment: str | None = None


class GateBody(BaseModel):
    decision: str
    actor: str
    comment: str | None = None


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class Workspace:
    """Workspace demo: giữ engine và map số issue → run task."""

    def __init__(self, db: str | Path, engine: Engine | None = None, runner: str = RUNNER,
                 auto_approve_project: bool = AUTO_APPROVE_PROJECT):
        github = None
        if os.environ.get("GITHUB_REPO") and os.environ.get("GITHUB_TOKEN"):
            from src.mcp_gateway.github_rest import GitHubRestClient

            github = GitHubRestClient(os.environ["GITHUB_REPO"], os.environ["GITHUB_TOKEN"])
        self.engine = engine or Engine(db, github=github, repo_dir=os.environ.get("ADS_REPO_DIR"), default_budget=BUDGET)
        self.runner, self.auto_approve_project = runner, auto_approve_project
        self.lock = threading.Lock()
        self.project = yaml.safe_load(PROJECT_FILE.read_text(encoding="utf-8"))
        self.created = _now()
        self.version = 0  # tăng mỗi lần có thay đổi, SSE dựa vào đây
        with self.lock:
            if not self.engine.runs():
                self._seed()

    # ---------------------------------------------------------------- seed
    def _seed(self) -> None:
        eng = self.engine
        paths = DOCS or [str(p.relative_to(ROOT)) for p in sorted((ROOT / "samples").glob("*")) if p.is_file()]
        label = ", ".join(Path(p).name for p in paths)
        view = eng.start("project", {"project": self.project, "source": {"paths": paths}}, label=label, runner=self.runner)
        if not self.auto_approve_project:
            self.version += 1
            return  # PM, Lead duyệt H1, H2 trên UI; duyệt xong mới mở issue
        while view.state == "waiting":
            who = {"pm": "mai", "lead": "lan"}.get(view.waiting.get("role"), "mai")
            view = eng.decide(view.run_id, "approve", actor=who, comment="Tự duyệt khi khởi tạo demo")
        kids = eng.spawn_children(view.run_id)
        # Dữ liệu mẫu chỉ có một issue: mở thêm issue cho các task còn lại để demo có nhiều việc
        d = eng.data(view.run_id)
        have = {k_issue["task_id"] for k_issue in d["issues"]["issues"]}
        base = d["assignments"]["assignments"][0]
        number = max(i["number"] for i in d["issues"]["issues"])
        devs = [m["login"] for m in self.project["members"] if m["role"] == "dev"]
        for k, task in enumerate(t for t in d["tasks"]["tasks"] if t["id"] not in have):
            number += 1
            dev = devs[(k + 1) % len(devs)]
            reviewer = next(x for x in devs if x != dev)
            issue = {"task_id": task["id"], "number": number, "url": f"https://github.com/{self.project['repo']}/issues/{number}",
                     "labels": ["status: Todo", "type: task"]}
            assignment = {**base, "task_id": task["id"], "issue_number": number, "developer": dev, "reviewer": reviewer}
            kids.append(eng.start("task", {"project": d["project"], "task": task, "issue": issue, "assignment": assignment,
                                           "spec": d["spec"]}, label=f"#{number} {task['id']}", parent=view.run_id, runner=self.runner))
        self.version += 1

    # ---------------------------------------------------------------- lookup
    def task_runs(self) -> dict[int, str]:
        out = {}
        for rid, wf, parent, *_ in self.engine.runs():
            if wf == "task":
                num = (self.engine.data(rid).get("issue") or {}).get("number")
                if num:
                    out[num] = rid
        return out

    def run_id(self, n: int) -> str:
        rid = self.task_runs().get(n)
        if not rid:
            raise HTTPException(404, f"Không có issue #{n}")
        return rid

    def issue(self, n: int) -> dict:
        rid = self.run_id(n)
        return mapping.issue(self.engine.view(rid), self.engine.data(rid))

    def run(self, n: int) -> dict:
        view = self.engine.view(self.run_id(n))
        return mapping.run_state(view, self.engine.reg.workflows[view.workflow], n)

    def members(self) -> list[dict]:
        roles: dict[str, list[str]] = {}
        for m in self.project["members"]:
            roles.setdefault(m["login"], []).append(m["role"])
        return [{"login": k, "name": NAMES.get(k, k), "roles": v} for k, v in roles.items()]

    def info(self) -> dict:
        repo = self.project["repo"]
        issues = [self.issue(n) for n in sorted(self.task_runs())]
        runs = [self.run(i["number"]) for i in issues]
        return {
            "id": WS_ID, "name": self.project["name"], "repo": repo, "repoUrl": f"git@github.com:{repo}.git",
            "host": "github.com", "webBase": f"https://github.com/{repo}", "defaultBranch": "develop",
            "sshKey": {"type": "ssh-ed25519", "fingerprint": "SHA256:demo", "publicKey": "ssh-ed25519 AAAA demo",
                       "source": "generated", "addedAt": self.created},
            "createdAt": self.created, "createdBy": "mai", "members": self.members(),
            "stats": {"total": len(issues), "open": sum(i["status"] != "Done" for i in issues),
                      "waiting": sum(r["status"] == "waiting" for r in runs), "running": sum(r["status"] == "running" for r in runs)},
            # ProjectConfig (GET /workspaces/:id dùng cho cả getWorkspace và getProject)
            "preview": {"command": "echo 'Preview chưa hỗ trợ ở bản demo'", "port": 3000},
            "loopLimit": self.project.get("max_review_loops", 3),
        }

    def project_run(self, rid: str) -> dict:
        row = next((r for r in self.engine.runs() if r[0] == rid and r[1] == "project"), None)
        if not row:
            raise HTTPException(404, f"Không có run dự án {rid}")
        v = self.engine.view(rid)
        w = v.waiting or {}
        gate = w.get("gate")
        stage = {"g1_requirements": "g1", "g1b_plan": "g1b"}.get(gate, "issues_created" if v.state == "done" else "debate")
        rounds = sum(1 for t in v.trace if t.get("node") == "pm_critique" and t.get("event") == "skill")
        return {"id": rid, "document": row[3], "stage": stage, "debateRound": rounds,
                "waitingFor": w.get("actor"), "updatedAt": row[5], "state": v.state,
                "gate": gate, "waitingRole": w.get("role"), "options": w.get("options") or [],
                "draft": (w.get("draft") or {}).get("text"), "shows": w.get("shows") or [],
                "spent": round(v.spent, 3), "budget": v.budget,
                "logs": [t for t in (mapping.run_state(v, self.engine.reg.workflows["project"], 0)["logs"])][-40:]}

    def decide_project(self, rid: str, gate: str, decision: str, actor: str, comment: str) -> None:
        with self.lock:
            p = self.project_run(rid)
            if p["gate"] != gate:
                raise HTTPException(409, f"Run đang chờ {p['gate']}, không phải {gate}")
            roles = next((m["roles"] for m in self.members() if m["login"] == actor), [])
            if p["waitingRole"] and p["waitingRole"] not in roles:
                raise HTTPException(403, f"Cổng {gate} cần role {p['waitingRole']}, {actor} không có")
            if decision == "reject" and "reject" not in p["options"]:
                decision = "change_request"
            if decision not in p["options"]:
                raise HTTPException(400, f"Cổng {gate} chỉ nhận {p['options']}")
            view = self.engine.decide(rid, decision, actor=actor, comment=comment)
            self.engine.spawn_children(view.run_id)
            self.version += 1

    # ---------------------------------------------------------------- actions
    def _check_waiting(self, n: int, actor: str, gate: str | None = None) -> dict:
        w = self.engine.view(self.run_id(n)).waiting
        if not w:
            raise HTTPException(409, f"Issue #{n} không chờ ai bấm")
        if gate and w["gate"] != gate:
            raise HTTPException(409, f"Issue #{n} đang chờ {w['gate']}, không phải {gate}")
        if w.get("actor") and w["actor"] != actor:
            raise HTTPException(403, f"Cổng {w['gate']} chờ {w['actor']}, không phải {actor}")
        return w

    def start_run(self, n: int, actor: str) -> None:
        with self.lock:
            w = self._check_waiting(n, actor)
            if w["mode"] != "trigger":
                raise HTTPException(409, f"Issue #{n} đang chờ duyệt {w['gate']}, không phải bấm Run")
            self.engine.decide(self.run_id(n), None, actor=actor)
            self.version += 1

    def decide(self, n: int, gate: str, decision: str, actor: str, comment: str) -> None:
        with self.lock:
            w = self._check_waiting(n, actor, gate)
            # UI gửi 'reject' cho nút "yêu cầu sửa": cổng không có reject thì hiểu là change_request
            if decision == "reject" and "reject" not in (w.get("options") or []):
                decision = "change_request"
            if decision not in (w.get("options") or []):
                raise HTTPException(400, f"Cổng {gate} chỉ nhận {w.get('options')}")
            self.engine.decide(self.run_id(n), decision, actor=actor, comment=comment)
            self.version += 1


def create_app(db: str | Path | None = None, **kw) -> FastAPI:
    ws = Workspace(db or os.environ.get("ADS_DB", ROOT / ".runs" / "server.sqlite"), **kw)
    app = FastAPI(title="AI Delivery Squad API")
    app.state.ws = ws

    def _ws(wid: str) -> Workspace:
        if wid != WS_ID:
            raise HTTPException(404, f"Không có workspace {wid}")
        return ws

    # ---------------- cấp hệ thống (bản demo: kết nối git giả)
    @app.get("/api/git/connection")
    def connection():
        return {"provider": "github", "mode": "token", "account": "demo-org", "tokenHint": "demo",
                "sshKey": ws.info()["sshKey"], "connectedAt": ws.created, "connectedBy": "mai", "lastSyncAt": ws.created}

    @app.get("/api/git/repos")
    @app.post("/api/git/repos/sync")
    def repos(user: str | None = None):
        repo = ws.project["repo"]
        return [{"fullName": repo, "sshUrl": f"git@github.com:{repo}.git", "webUrl": f"https://github.com/{repo}",
                 "defaultBranch": "develop", "private": True, "sshAccess": True, "canWrite": True,
                 "collaborators": [m["login"] for m in ws.members()], "workspaceId": WS_ID}]

    @app.get("/api/workspaces")
    def workspaces(user: str | None = None):
        info = ws.info()
        return [info] if not user or any(m["login"] == user for m in info["members"]) else []

    @app.get("/api/workspaces/{wid}")
    def workspace(wid: str):
        return _ws(wid).info()

    @app.get("/api/people")
    def people():
        return ws.members()

    # ---------------- trong workspace
    @app.get("/api/workspaces/{wid}/issues")
    def issues(wid: str):
        w = _ws(wid)
        return [w.issue(n) for n in sorted(w.task_runs())]

    @app.get("/api/workspaces/{wid}/issues/events")
    async def issue_events(wid: str):
        w = _ws(wid)

        async def gen():
            seen = -1
            while True:
                if w.version != seen:
                    seen = w.version
                    yield f"data: {json.dumps({'version': seen})}\n\n"
                await asyncio.sleep(1)
        return StreamingResponse(gen(), media_type="text/event-stream")

    @app.get("/api/workspaces/{wid}/issues/{n}")
    def get_issue(wid: str, n: int):
        return _ws(wid).issue(n)

    @app.get("/api/workspaces/{wid}/workflows/{wf}")
    def workflow(wid: str, wf: str):
        w = _ws(wid)
        if wf not in w.engine.reg.workflows:
            raise HTTPException(404, f"Không có workflow {wf}")
        return export_workflow(w.engine.reg, wf)

    @app.get("/api/workspaces/{wid}/issues/{n}/run")
    def get_run(wid: str, n: int):
        return _ws(wid).run(n)

    @app.get("/api/workspaces/{wid}/runs")
    def runs(wid: str, active: int = 0):
        w = _ws(wid)
        out = [w.run(n) for n in sorted(w.task_runs())]
        return [r for r in out if r["status"] in ("running", "waiting")] if active else out

    @app.get("/api/workspaces/{wid}/project-runs")
    def project_runs(wid: str):
        w = _ws(wid)
        return [w.project_run(r[0]) for r in w.engine.runs() if r[1] == "project"]

    @app.get("/api/workspaces/{wid}/project-runs/{rid}/data/{key}")
    def project_data(wid: str, rid: str, key: str):
        val = _ws(wid).engine.data(rid).get(key)
        if val is None:
            raise HTTPException(404, f"Run {rid} chưa có {key}")
        return val

    @app.post("/api/workspaces/{wid}/project-runs/{rid}/gates/{gate}", status_code=204)
    def decide_project(wid: str, rid: str, gate: str, body: ProjectGateBody):
        _ws(wid).decide_project(rid, gate, body.decision, body.actor, body.comment or "")

    @app.post("/api/workspaces/{wid}/issues/{n}/run", status_code=204)
    def start_run(wid: str, n: int, body: RunBody):
        _ws(wid).start_run(n, body.actor)

    @app.post("/api/workspaces/{wid}/issues/{n}/gates/{node_id}", status_code=204)
    def decide(wid: str, n: int, node_id: str, body: GateBody):
        _ws(wid).decide(n, node_id, body.decision, body.actor, body.comment or "")

    @app.get("/api/workspaces/{wid}/issues/{n}/run/events")
    async def run_events(wid: str, n: int):
        w = _ws(wid)
        w.run_id(n)

        async def gen():
            seen = -1
            while True:
                if w.version != seen:
                    seen = w.version
                    yield f"data: {json.dumps({'type': 'snapshot', 'run': w.run(n), 'issue': w.issue(n)}, ensure_ascii=False)}\n\n"
                await asyncio.sleep(1)
        return StreamingResponse(gen(), media_type="text/event-stream")

    @app.put("/api/workspaces/{wid}/issues/{n}/reviewer")
    def set_reviewer(wid: str, n: int):
        raise HTTPException(501, "Đổi reviewer chưa hỗ trợ ở bản demo")

    @app.get("/api/workspaces/{wid}/issues/{n}/preview")
    def preview(wid: str, n: int):
        raise HTTPException(404, "Preview chưa hỗ trợ ở bản demo")

    @app.post("/api/workspaces/{wid}/issues/{n}/preview")
    def start_preview(wid: str, n: int):
        raise HTTPException(501, "Preview chưa hỗ trợ ở bản demo")

    return app


app = create_app() if os.environ.get("ADS_NO_AUTOAPP") is None else None
