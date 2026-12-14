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
import base64
import json
import os
import secrets
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from contextvars import ContextVar
from datetime import datetime, timezone
from pathlib import Path

import yaml
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse, RedirectResponse, StreamingResponse
from pydantic import BaseModel

from server import mapping
from server.auth import COOKIE, STATE_COOKIE, AuthConfig, GitHubOAuth, Sessions, repo_entry
from server.workspaces import WorkspaceStore, clean_members, project_from, visible_to
from src.engine.repo import ensure_clone, standard_labels
from src.engine.core import ROOT, Engine
from src.registry.export import export_workflow

# Đọc .env ở gốc repo (biến đã đặt trong shell được ưu tiên)
load_dotenv(ROOT / ".env", override=False)

WS_ID = "demo"
# Cấu hình bằng biến môi trường (mặc định: demo với agent giả, tự duyệt H1/H2)
PROJECT_FILE = Path(os.environ.get("ADS_PROJECT_FILE", ROOT / "config" / "project.demo.yaml"))
RUNNER = os.environ.get("ADS_RUNNER", "fake-happy")            # fake-happy | fake-worker | claude
AUTO_APPROVE_PROJECT = os.environ.get("ADS_AUTO_APPROVE_PROJECT", "1" if RUNNER.startswith("fake") else "0") == "1"
DOCS = [p for p in os.environ.get("ADS_DOCS", "").split(",") if p]  # tài liệu đầu vào, mặc định samples/
BUDGET = float(os.environ["ADS_BUDGET_USD"]) if os.environ.get("ADS_BUDGET_USD") else None
if RUNNER == "claude" and not BUDGET:
    raise SystemExit("ADS_RUNNER=claude cần ADS_BUDGET_USD (trần chi phí mỗi run). Chạy `python -m src.engine preflight` để kiểm tra.")
# Chỉ ghi lên repo GitHub thật khi chạy Claude thật (hoặc bật hẳn), để agent giả không tạo issue rác trên repo của bạn
REAL_GITHUB = RUNNER == "claude" or os.environ.get("ADS_REAL_GITHUB") == "1"
BASE_BRANCH = os.environ.get("ADS_BASE_BRANCH", "develop")
STATUS_LABELS = yaml.safe_load((ROOT / "workflows" / "statuses.yaml").read_text(encoding="utf-8"))["labels"]
DOC_TYPES = {".md", ".txt", ".docx", ".xlsx", ".pdf", ".csv"}
BACKGROUND = os.environ.get("ADS_BACKGROUND", "1" if RUNNER == "claude" else "0") == "1"
COLLAB_LIMIT = 40  # số repo tối đa đọc danh sách collaborator mỗi lần liệt kê
CURRENT: ContextVar[dict] = ContextVar("ads_user")
NAMES = {"mai": "Mai (PM)", "ha": "Hà (BA)", "lan": "Lan (Lead)", "an": "An", "chi": "Chi", "binh": "Bình (Tester)"}


class EnableBody(BaseModel):
    fullName: str
    name: str | None = None
    members: list[dict] = []
    preview: dict | None = None
    actor: str | None = None


class DocFile(BaseModel):
    name: str
    contentBase64: str


class StartProjectBody(BaseModel):
    files: list[DocFile]
    actor: str | None = None


class MembersBody(BaseModel):
    members: list[dict]
    actor: str | None = None


class RunBody(BaseModel):
    actor: str | None = None


class ProjectGateBody(BaseModel):
    decision: str
    actor: str | None = None
    comment: str | None = None


class GateBody(BaseModel):
    decision: str
    actor: str | None = None
    comment: str | None = None


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class Workspace:
    """Workspace demo: giữ engine và map số issue → run task."""

    def __init__(self, db: str | Path, engine: Engine | None = None, runner: str = RUNNER,
                 auto_approve_project: bool = AUTO_APPROVE_PROJECT, *, wid: str = WS_ID, project: dict | None = None,
                 meta: dict | None = None, github=None, seed: bool = True, background: bool | None = None):
        if github is None and os.environ.get("GITHUB_REPO") and os.environ.get("GITHUB_TOKEN"):
            from src.mcp_gateway.github_rest import GitHubRestClient

            github = GitHubRestClient(os.environ["GITHUB_REPO"], os.environ["GITHUB_TOKEN"])
        self.engine = engine or Engine(db, github=github, repo_dir=os.environ.get("ADS_REPO_DIR"), default_budget=BUDGET)
        self.runner, self.auto_approve_project = runner, auto_approve_project
        self.lock = threading.Lock()
        self.wid = wid
        self.project = project or yaml.safe_load(PROJECT_FILE.read_text(encoding="utf-8"))
        self.meta = meta or {}
        self.created = self.meta.get("createdAt") or _now()
        self.version = 0  # tăng mỗi lần có thay đổi, SSE dựa vào đây
        # Claude thật: mỗi bước có thể mất vài phút, nên chạy nền và trả lời UI ngay; agent giả chạy luôn.
        self.background = BACKGROUND if background is None else background
        self.busy: set[str] = set()
        self.errors: dict[str, str] = {}
        with self.lock:
            if seed and not self.engine.runs():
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

    def bug_runs(self) -> dict[int, str]:
        """Số bug issue → run của task gốc (bug được sửa ngay trong run đó, MR riêng)."""
        out = {}
        for num, rid in self.task_runs().items():
            for b in (self.engine.data(rid).get("bugs") or {}).get("bugs") or []:
                out[b["number"]] = rid
        return out

    def run_id(self, n: int) -> str:
        rid = self.task_runs().get(n) or self.bug_runs().get(n)
        if not rid:
            raise HTTPException(404, f"Không có issue #{n}")
        return rid

    def all_issues(self) -> list[dict]:
        out = []
        for n, rid in sorted(self.task_runs().items()):
            view, data = self.engine.view(rid), self.engine.data(rid)
            out.append(mapping.issue(view, data))
            out += mapping.bug_issues(view, data)
        return sorted(out, key=lambda i: i["number"])

    def issue(self, n: int) -> dict:
        rid = self.run_id(n)
        view, data = self.engine.view(rid), self.engine.data(rid)
        if n in self.task_runs():
            return mapping.issue(view, data)
        return next(b for b in mapping.bug_issues(view, data) if b["number"] == n)

    def run(self, n: int) -> dict:
        rid = self.run_id(n)
        view = self.engine.view(rid)
        r = mapping.run_state(view, self.engine.reg.workflows[view.workflow], n)
        confirm = mapping.confirm(view, self.engine.data(rid))
        if confirm:
            r["confirm"] = confirm
        r["debates"] = mapping.debates(self.engine.data(rid))
        if rid in self.busy:
            r["status"] = "running"
        if rid in self.errors:
            r["error"] = self.errors[rid]
        return r

    def execute(self, rid: str, fn) -> None:
        """Chạy một bước engine. Nền: đánh dấu run đang chạy, chạy xong mới tăng version để UI tải lại."""
        if rid in self.busy:
            raise HTTPException(409, "Agent đang chạy bước này, chờ xong đã")
        self.errors.pop(rid, None)
        if not self.background:
            fn()
            self.version += 1
            return
        self.busy.add(rid)
        self.version += 1

        def go():
            try:
                with self.lock:
                    fn()
            except Exception as e:  # noqa: BLE001  (lỗi hiện trên UI, run giữ nguyên chỗ cũ)
                self.errors[rid] = str(e)[:500]
            finally:
                self.busy.discard(rid)
                self.version += 1

        threading.Thread(target=go, daemon=True, name=f"run-{rid}").start()

    def members(self) -> list[dict]:
        roles: dict[str, list[str]] = {}
        for m in self.project["members"]:
            roles.setdefault(m["login"], []).append(m["role"])
        names = {m["login"]: m.get("name") for m in self.meta.get("members") or []}
        return [{"login": k, "name": names.get(k) or NAMES.get(k, k), "roles": v} for k, v in roles.items()]

    def info(self) -> dict:
        repo = self.project["repo"]
        issues = [self.issue(n) for n in sorted(self.task_runs())]
        runs = [self.run(i["number"]) for i in issues]
        return {
            "id": self.wid, "name": self.project["name"], "repo": repo, "repoUrl": f"git@github.com:{repo}.git",
            "host": "github.com", "webBase": f"https://github.com/{repo}", "defaultBranch": self.meta.get("defaultBranch", "develop"),
            "sshKey": {"type": "ssh-ed25519", "fingerprint": "SHA256:demo", "publicKey": "ssh-ed25519 AAAA demo",
                       "source": "generated", "addedAt": self.created},
            "createdAt": self.created, "createdBy": self.meta.get("createdBy", "mai"), "members": self.members(),
            "stats": {"total": len(issues), "open": sum(i["status"] != "Done" for i in issues),
                      "waiting": sum(r["status"] == "waiting" for r in runs), "running": sum(r["status"] == "running" for r in runs)},
            # ProjectConfig (GET /workspaces/:id dùng cho cả getWorkspace và getProject)
            "preview": self.meta.get("preview") or {"command": "echo 'Preview chưa hỗ trợ'", "port": 3000},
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
        rounds = sum(1 for t in v.trace if t.get("node") == "debate_requirements" and t.get("event") == "debate")
        return {"id": rid, "document": row[3], "stage": stage, "debateRound": rounds,
                "waitingFor": w.get("actor"), "updatedAt": row[5], "state": "running" if rid in self.busy else v.state,
                "gate": gate, "waitingRole": w.get("role"), "options": w.get("options") or [],
                "draft": (w.get("draft") or {}).get("text"), "shows": w.get("shows") or [], "escalation": w.get("escalation") or [],
                "spent": round(v.spent, 3), "budget": v.budget, "running": rid in self.busy,
                "error": self.errors.get(rid),
                "logs": [t for t in (mapping.run_state(v, self.engine.reg.workflows["project"], 0)["logs"])][-40:]}

    def decide_project(self, rid: str, gate: str, decision: str, actor: str, comment: str) -> None:
        with self.lock:
            p = self.project_run(rid)
            if p["gate"] != gate:
                raise HTTPException(409, f"Run đang chờ {p['gate']}, không phải {gate}")
            roles = next((m["roles"] for m in self.members() if m["login"].lower() == actor.lower()), [])
            if p["waitingRole"] and p["waitingRole"] not in roles:
                raise HTTPException(403, f"Cổng {gate} cần role {p['waitingRole']}, {actor} không có")
            if decision == "reject" and "reject" not in p["options"]:
                decision = "change_request"
            if decision not in p["options"]:
                raise HTTPException(400, f"Cổng {gate} chỉ nhận {p['options']}")

        def step():
            view = self.engine.decide(rid, decision, actor=actor, comment=comment)
            self.engine.spawn_children(view.run_id)
        self.execute(rid, step)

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
        rid = self.run_id(n)
        self.execute(rid, lambda: self.engine.decide(rid, None, actor=actor))

    def decide(self, n: int, gate: str, decision: str, actor: str, comment: str) -> None:
        with self.lock:
            w = self._check_waiting(n, actor, gate)
            # UI gửi 'reject' cho nút "yêu cầu sửa": cổng không có reject thì hiểu là change_request
            if decision == "reject" and "reject" not in (w.get("options") or []):
                decision = "change_request"
            if decision not in (w.get("options") or []):
                raise HTTPException(400, f"Cổng {gate} chỉ nhận {w.get('options')}")
        rid = self.run_id(n)
        self.execute(rid, lambda: self.engine.decide(rid, decision, actor=actor, comment=comment))


def _github_client(repo: str, token: str):
    from src.mcp_gateway.github_rest import GitHubRestClient

    return GitHubRestClient(repo, token)


def create_app(db: str | Path | None = None, *, auth: AuthConfig | None = None, oauth: GitHubOAuth | None = None,
               github_factory=_github_client, clone_fn=ensure_clone, **kw) -> FastAPI:
    db = db or os.environ.get("ADS_DB", ROOT / ".runs" / "server.sqlite")
    data_dir = Path(db).parent if str(db) != ":memory:" else ROOT / ".runs"
    docs_dir = data_dir / "docs"
    auth = auth or AuthConfig.from_env()
    real = auth.mode == "github"
    # Demo: một workspace từ file cấu hình, có agent giả chạy sẵn. GitHub: workspace do người dùng bật, lưu SQLite.
    ws = None if real else Workspace(db, **kw)
    store = WorkspaceStore(db) if real else None
    template = yaml.safe_load(PROJECT_FILE.read_text(encoding="utf-8"))
    live: dict[str, Workspace] = {}
    live_lock = threading.Lock()
    pool = ThreadPoolExecutor(8)
    repo_cache: dict[str, tuple[float, list[dict]]] = {}
    oauth = oauth or GitHubOAuth(auth)
    sessions = Sessions(db)
    app = FastAPI(title="AI Delivery Squad API")
    app.state.ws, app.state.auth, app.state.sessions, app.state.store = ws, auth, sessions, store

    # ---------------- đăng nhập
    @app.middleware("http")
    async def require_login(request: Request, call_next):
        p = request.url.path
        if real and p.startswith("/api/") and not p.startswith("/api/auth/"):
            user = sessions.get(request.cookies.get(COOKIE))
            if not user:
                return JSONResponse({"detail": "Chưa đăng nhập"}, status_code=401)
            request.state.user = user
            CURRENT.set(user)
        return await call_next(request)

    def who(request: Request, given: str | None) -> str:
        """Chế độ GitHub: người thao tác luôn là người đang đăng nhập, bỏ qua actor client gửi."""
        if real:
            return request.state.user["login"]
        if not given:
            raise HTTPException(400, "Thiếu actor")
        return given

    @app.get("/api/auth/config")
    def auth_config():
        return {"mode": auth.mode}

    @app.get("/api/auth/me")
    def me(request: Request):
        if not real:
            raise HTTPException(404, "Chế độ demo không có đăng nhập")
        u = sessions.get(request.cookies.get(COOKIE))
        if not u:
            raise HTTPException(401, "Chưa đăng nhập")
        return {k: u[k] for k in ("login", "name", "avatarUrl")}

    @app.get("/api/auth/github/login")
    def gh_login():
        if not real:
            raise HTTPException(404, "Chưa bật đăng nhập GitHub")
        state = secrets.token_urlsafe(16)
        r = RedirectResponse(oauth.authorize_url(state), status_code=302)
        r.set_cookie(STATE_COOKIE, state, max_age=600, httponly=True, samesite="lax", secure=auth.secure_cookie)
        return r

    @app.get("/api/auth/github/callback")
    def gh_callback(request: Request, code: str = "", state: str = "", error: str = ""):
        back = f"{auth.public_url}/"
        if error or not code or not state or state != request.cookies.get(STATE_COOKIE):
            return RedirectResponse(back + "?login_error=" + (error or "state"), status_code=302)
        try:
            token = oauth.exchange(code)
            user = oauth.user(token)
        except Exception:  # noqa: BLE001
            return RedirectResponse(back + "?login_error=exchange", status_code=302)
        sid = sessions.create(user, token)
        r = RedirectResponse(back, status_code=302)
        r.delete_cookie(STATE_COOKIE)
        r.set_cookie(COOKIE, sid, max_age=7 * 24 * 3600, httponly=True, samesite="lax", secure=auth.secure_cookie)
        return r

    @app.post("/api/auth/logout", status_code=204)
    def logout(request: Request):
        sessions.delete(request.cookies.get(COOKIE))
        r = JSONResponse(None, status_code=204)
        r.delete_cookie(COOKIE)
        return r

    def my_repos() -> list[dict]:
        """Repo người đăng nhập vào được trên GitHub, nhớ 2 phút cho mỗi phiên."""
        u = CURRENT.get()
        hit = repo_cache.get(u["token"])
        if hit and hit[0] > time.time():
            return hit[1]
        try:
            rs = oauth.repos(u["token"])
        except Exception as e:  # noqa: BLE001
            raise HTTPException(502, f"Không đọc được repo từ GitHub: {e}") from e
        repo_cache[u["token"]] = (time.time() + 120, rs)
        return rs

    def can_see(rec: dict) -> bool:
        """Thấy workspace khi là thành viên, người tạo, hoặc collaborator của repo trên GitHub."""
        if visible_to(rec, CURRENT.get()["login"]):
            return True
        return rec["repo"].lower() in {r["full_name"].lower() for r in my_repos()}

    def _ws(wid: str) -> Workspace:
        if real:
            rec = store.get(wid)
            if not rec or not can_see(rec):
                raise HTTPException(404, f"Không có workspace {wid}")
            return open_ws(rec)
        if wid != WS_ID:
            raise HTTPException(404, f"Không có workspace {wid}")
        return ws

    def open_ws(rec: dict) -> Workspace:
        """Mở (và giữ) engine của một workspace thật. Mỗi workspace một file SQLite riêng."""
        with live_lock:
            w = live.get(rec["id"])
            if w is None:
                gh, clone, gh_env = None, None, None
                if REAL_GITHUB:  # chỉ ghi lên repo thật khi chạy Claude thật, agent giả dùng GitHub giả
                    gh = github_factory(rec["repo"], rec["token"])
                    clone = clone_fn(rec["repo"], rec["token"], data_dir / "repos" / rec["id"])
                    # MCP server của agent viết code cần đúng repo và token của workspace này
                    gh_env = {"GITHUB_REPO": rec["repo"], "GITHUB_TOKEN": rec["token"]}
                edb = ":memory:" if str(db) == ":memory:" else data_dir / f"ws-{rec['id']}.sqlite"
                ws_docs = docs_dir / rec["id"]
                ws_docs.mkdir(parents=True, exist_ok=True)
                eng = Engine(edb, github=gh, default_budget=BUDGET, repo_dir=clone, base_branch=BASE_BRANCH,
                             docs_dir=ws_docs, test_command=os.environ.get("ADS_TEST_COMMAND"), github_env=gh_env)
                w = Workspace(edb, eng, kw.get("runner", RUNNER), False, wid=rec["id"],
                              project=project_from(rec, template), meta=rec, seed=False)
                live[rec["id"]] = w
            return w

    def gh_repo_access(token: str, repo: str) -> dict:
        try:
            return oauth.repo(token, repo)
        except Exception as e:  # noqa: BLE001
            raise HTTPException(403, f"Bạn không vào được repo {repo} trên GitHub") from e

    # ---------------- cấp hệ thống
    @app.get("/api/git/connection")
    def connection():
        if real:
            u, now = CURRENT.get(), _now()
            return {"provider": "github", "mode": "token", "account": u["login"], "tokenHint": "OAuth",
                    "sshKey": {"type": "oauth", "fingerprint": "không dùng SSH, agent ghi repo bằng token của người bật workspace",
                               "publicKey": "", "source": "generated", "addedAt": now},
                    "connectedAt": now, "connectedBy": u["login"], "lastSyncAt": now}
        return {"provider": "github", "mode": "token", "account": "demo-org", "tokenHint": "demo",
                "sshKey": ws.info()["sshKey"], "connectedAt": ws.created, "connectedBy": "mai", "lastSyncAt": ws.created}

    @app.post("/api/git/repos/sync")
    def repos_sync():
        return repos(request_sync=True)

    @app.get("/api/git/repos")
    def repos(user: str | None = None, request_sync: bool = False):
        if real:
            token = CURRENT.get()["token"]
            try:
                if request_sync:
                    repo_cache.pop(token, None)
                out = [repo_entry(r) for r in my_repos() if not r.get("archived")]
            except HTTPException:
                raise
            on = {w["repo"].lower(): w for w in store.all()}
            writable = [e for e in out if e["canWrite"] and e["fullName"].lower() not in on][:COLLAB_LIMIT]
            collabs = dict(zip([e["fullName"] for e in writable],
                               pool.map(lambda e: oauth.collaborators(token, e["fullName"]), writable)))
            for e in out:
                w = on.get(e["fullName"].lower())
                if w:
                    e.update(workspaceId=w["id"], sshAccess=True, collaborators=[m["login"] for m in w["members"]])
                else:
                    # chưa có SSH: "vào được" nghĩa là token có quyền ghi, agent push bằng token đó
                    e.update(sshAccess=e["canWrite"], collaborators=collabs.get(e["fullName"], []))
            return out
        repo = ws.project["repo"]
        return [{"fullName": repo, "sshUrl": f"git@github.com:{repo}.git", "webUrl": f"https://github.com/{repo}",
                 "defaultBranch": "develop", "private": True, "sshAccess": True, "canWrite": True,
                 "collaborators": [m["login"] for m in ws.members()], "workspaceId": WS_ID}]

    @app.get("/api/workspaces")
    def workspaces(user: str | None = None):
        if real:
            return [open_ws(r).info() for r in store.all() if can_see(r)]
        info = ws.info()
        return [info] if not user or any(m["login"] == user for m in info["members"]) else []

    @app.get("/api/workspaces/{wid}")
    def workspace(wid: str):
        return _ws(wid).info()

    @app.post("/api/workspaces")
    def enable_repo(body: EnableBody):
        if not real:
            raise HTTPException(501, "Bản demo không bật thêm workspace")
        u = CURRENT.get()
        if store.by_repo(body.fullName):
            raise HTTPException(409, f"Repo {body.fullName} đã là workspace")
        info = gh_repo_access(u["token"], body.fullName)
        if not (info.get("permissions") or {}).get("push"):
            raise HTTPException(403, f"Cần quyền ghi repo {body.fullName} để bật workspace")
        members = clean_members(body.members, u["login"], u["name"])
        if not any("dev" in m["roles"] for m in members):
            raise HTTPException(400, "Cần ít nhất một Dev")
        if REAL_GITHUB:  # chuẩn bị repo: label hệ thống, branch develop
            gh = github_factory(info.get("full_name") or body.fullName, u["token"])
            gh.ensure_labels(standard_labels(STATUS_LABELS))
            gh.create_branch(BASE_BRANCH, info.get("default_branch") or "main")
        rec = store.create(name=body.name or body.fullName.split("/")[-1], repo=info.get("full_name") or body.fullName,
                           members=members, created_by=u["login"], preview=body.preview,
                           default_branch=info.get("default_branch") or "main", token=u["token"])
        return open_ws(rec).info()

    @app.put("/api/workspaces/{wid}/members")
    def update_members(wid: str, body: MembersBody):
        if not real:
            raise HTTPException(501, "Bản demo không sửa role")
        u = CURRENT.get()
        _ws(wid)
        rec = store.get(wid)
        if rec["createdBy"].lower() != u["login"].lower():
            raise HTTPException(403, "Chỉ người tạo workspace được sửa role")
        store.set_members(wid, clean_members(body.members, rec["createdBy"], u["name"]))
        with live_lock:
            live.pop(wid, None)
        return open_ws(store.get(wid)).info()

    @app.delete("/api/workspaces/{wid}", status_code=204)
    def disable_workspace(wid: str):
        if not real:
            raise HTTPException(501, "Bản demo không tắt workspace")
        _ws(wid)
        if store.get(wid)["createdBy"].lower() != CURRENT.get()["login"].lower():
            raise HTTPException(403, "Chỉ người tạo workspace được tắt")
        store.delete(wid)
        with live_lock:
            live.pop(wid, None)

    @app.get("/api/people")
    def people():
        if not real:
            return ws.members()
        u = CURRENT.get()
        seen: dict[str, dict] = {}
        for r in store.all():
            if can_see(r):
                for m in r["members"]:
                    cur = seen.setdefault(m["login"].lower(), {"login": m["login"], "name": m.get("name") or m["login"], "roles": []})
                    cur["roles"] += [x for x in m["roles"] if x not in cur["roles"]]
        me = seen.setdefault(u["login"].lower(), {"login": u["login"], "name": u["name"], "roles": []})
        me["name"] = u["name"]
        return list(seen.values())

    # ---------------- trong workspace
    @app.get("/api/workspaces/{wid}/issues")
    def issues(wid: str):
        w = _ws(wid)
        return w.all_issues()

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

    @app.post("/api/workspaces/{wid}/project-runs")
    def start_project(wid: str, body: StartProjectBody, request: Request):
        """PM tải tài liệu lên, engine chạy flow dự án: debate yêu cầu → H1 → Tech Lead → H2 → tạo issue."""
        w = _ws(wid)
        actor = who(request, body.actor)
        if "pm" not in next((m["roles"] for m in w.members() if m["login"].lower() == actor.lower()), []):
            raise HTTPException(403, "Chỉ PM của workspace bắt đầu flow dự án")
        if not body.files:
            raise HTTPException(400, "Cần ít nhất một tài liệu")
        folder = docs_dir / wid / datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
        folder.mkdir(parents=True, exist_ok=True)
        paths = []
        for f in body.files:
            name = Path(f.name).name
            if Path(name).suffix.lower() not in DOC_TYPES:
                raise HTTPException(400, f"{name}: chỉ nhận {', '.join(sorted(DOC_TYPES))}")
            try:
                data = base64.b64decode(f.contentBase64, validate=True)
            except ValueError as e:
                raise HTTPException(400, f"{name}: nội dung không phải base64") from e
            if len(data) > 10 * 1024 * 1024:
                raise HTTPException(400, f"{name}: quá 10 MB")
            (folder / name).write_bytes(data)
            paths.append(str(folder / name))
        label = ", ".join(Path(p).name for p in paths)
        rid = f"project-{uuid.uuid4().hex[:6]}"
        # Hội đồng agent debate và tự chốt; chỉ dừng khi cần người (H1/H2 escalation). Chạy nền khi dùng Claude thật.
        # Không cần người thì xong luôn: mở task cho từng issue, task tự chạy.
        def go():
            view = w.engine.start("project", {"project": w.project, "source": {"paths": paths}},
                                  label=label, runner=w.runner, run_id=rid)
            w.engine.spawn_children(view.run_id)
        w.execute(rid, go)
        return {"runId": rid}

    @app.get("/api/workspaces/{wid}/project-runs/{rid}/data/{key}")
    def project_data(wid: str, rid: str, key: str):
        val = _ws(wid).engine.data(rid).get(key)
        if val is None:
            raise HTTPException(404, f"Run {rid} chưa có {key}")
        return val

    @app.post("/api/workspaces/{wid}/project-runs/{rid}/gates/{gate}", status_code=204)
    def decide_project(wid: str, rid: str, gate: str, body: ProjectGateBody, request: Request):
        _ws(wid).decide_project(rid, gate, body.decision, who(request, body.actor), body.comment or "")

    @app.post("/api/workspaces/{wid}/issues/{n}/run", status_code=204)
    def start_run(wid: str, n: int, body: RunBody, request: Request):
        _ws(wid).start_run(n, who(request, body.actor))

    @app.post("/api/workspaces/{wid}/issues/{n}/gates/{node_id}", status_code=204)
    def decide(wid: str, n: int, node_id: str, body: GateBody, request: Request):
        _ws(wid).decide(n, node_id, body.decision, who(request, body.actor), body.comment or "")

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
