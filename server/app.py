"""FastAPI cho UI (web/), nối với engine (src/engine).

Chạy:  uvicorn server.app:app --port 8080
Web:   cd web && npm run dev

Hệ thống chạy **một dự án duy nhất**, khai trong file `ADS_PROJECT_FILE` (tên, repo, thành viên).
Mọi endpoint của dự án nằm dưới `/api/project`. Có dự án mới thì sửa file dự án (hoặc trỏ sang file
khác) rồi khởi động lại server: cùng workflow, agent, skill.

- Không bật đăng nhập GitHub (local): dự án mẫu config/project.demo.yaml, agent giả.
  Lần đầu khởi động server tự chạy flow dự án (tự duyệt H1, H2) để có sẵn issue.
- Đăng nhập GitHub (thật): repo và thành viên lấy từ file dự án; agent ghi repo bằng `GITHUB_TOKEN`
  hoặc token của PM đăng nhập đầu tiên.
Chưa có: preview, đổi reviewer.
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
from contextvars import ContextVar
from datetime import datetime, timezone
from pathlib import Path

import yaml
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse, RedirectResponse, StreamingResponse
from pydantic import BaseModel

from server import mapping
from server.auth import COOKIE, STATE_COOKIE, AuthConfig, GitHubOAuth, Sessions
from server.project import ProjectState, clean_members, engine_project, is_member, members_from_file, slug
from src.engine.repo import ensure_clone, standard_labels
from src.engine.core import ROOT, Engine
from src.registry.export import export_workflow

# Đọc .env ở gốc repo (biến đã đặt trong shell được ưu tiên)
load_dotenv(ROOT / ".env", override=False)

PROJECT_ID = "demo"
# Cấu hình bằng biến môi trường (mặc định: demo với agent giả, tự duyệt H1/H2)
# File dự án: bản thật đặt ADS_PROJECT_FILE (vd config/project.yaml chép từ project.example.yaml)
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
CURRENT: ContextVar[dict] = ContextVar("ads_user")
NAMES = {"mai": "Mai (PM)", "ha": "Hà (BA)", "lan": "Lan (Lead)", "an": "An", "chi": "Chi", "binh": "Bình (Tester)"}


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


class Project:
    """Dự án đang chạy: giữ engine và map số issue → run task."""

    def __init__(self, db: str | Path, engine: Engine | None = None, runner: str = RUNNER,
                 auto_approve_project: bool = AUTO_APPROVE_PROJECT, *, pid: str = PROJECT_ID, project: dict | None = None,
                 meta: dict | None = None, github=None, seed: bool = True, background: bool | None = None):
        if github is None and os.environ.get("GITHUB_REPO") and os.environ.get("GITHUB_TOKEN"):
            from src.mcp_gateway.github_rest import GitHubRestClient

            github = GitHubRestClient(os.environ["GITHUB_REPO"], os.environ["GITHUB_TOKEN"])
        self.engine = engine or Engine(db, github=github, repo_dir=os.environ.get("ADS_REPO_DIR"), default_budget=BUDGET)
        self.runner, self.auto_approve_project = runner, auto_approve_project
        self.lock = threading.Lock()
        self.pid = pid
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
            "id": self.pid, "name": self.project["name"], "repo": repo, "repoUrl": f"git@github.com:{repo}.git",
            "host": "github.com", "webBase": f"https://github.com/{repo}", "defaultBranch": self.meta.get("defaultBranch", "develop"),
            "createdAt": self.created, "createdBy": self.meta.get("createdBy", "mai"), "members": self.members(),
            "stats": {"total": len(issues), "open": sum(i["status"] != "Done" for i in issues),
                      "waiting": sum(r["status"] == "waiting" for r in runs), "running": sum(r["status"] == "running" for r in runs)},
            # ProjectConfig (GET /project dùng cho cả thông tin dự án và cấu hình)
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
        # Cổng không gán người cụ thể (skill_failed, budget_limit...) thì người bấm phải có đúng role, như cổng flow dự án
        if not w.get("actor") and w.get("role"):
            roles = next((m["roles"] for m in self.members() if m["login"].lower() == actor.lower()), [])
            if w["role"] not in roles:
                raise HTTPException(403, f"Cổng {w['gate']} cần role {w['role']}, {actor} không có")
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
               github_factory=_github_client, clone_fn=ensure_clone, project_file: str | Path | None = None,
               **kw) -> FastAPI:
    db = db or os.environ.get("ADS_DB", ROOT / ".runs" / "server.sqlite")
    data_dir = Path(db).parent if str(db) != ":memory:" else ROOT / ".runs"
    docs_dir = data_dir / "docs"
    auth = auth or AuthConfig.from_env()
    real = auth.mode == "github"
    # Local: dự án mẫu, agent giả chạy sẵn. GitHub: dự án khai trong file, thành viên đăng nhập bằng GitHub.
    template = yaml.safe_load(Path(project_file or PROJECT_FILE).read_text(encoding="utf-8"))
    if real and "/" not in str(template.get("repo") or "") or real and template.get("repo") == "your-org/your-repo":
        raise SystemExit("Bản thật cần file dự án có repo GitHub thật: đặt ADS_PROJECT_FILE (xem config/project.example.yaml).")
    REPO = template.get("repo")
    pstate = ProjectState(db) if real else None
    state: dict = {"project": None if real else Project(db, **kw)}
    state_lock = threading.Lock()
    repo_cache: dict[str, tuple[float, list[dict]]] = {}
    oauth = oauth or GitHubOAuth(auth)
    sessions = Sessions(db)
    app = FastAPI(title="AI Delivery Squad API")
    app.state.project, app.state.auth, app.state.sessions, app.state.pstate = state["project"], auth, sessions, pstate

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
        if real:
            on_login(user, token)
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

    def members() -> list[dict]:
        """Thành viên đang dùng: bản PM sửa trên UI, chưa sửa thì theo file dự án."""
        return pstate.members(REPO) or members_from_file(template)

    def project_token() -> tuple[str | None, str | None]:
        if os.environ.get("GITHUB_TOKEN"):
            return os.environ["GITHUB_TOKEN"], "GITHUB_TOKEN"
        return pstate.token(REPO)

    def on_login(user: dict, token: str) -> None:
        """PM đăng nhập lần đầu: giữ token của PM để agent ghi repo, chuẩn bị label và branch develop."""
        me = next((m for m in members() if m["login"].lower() == user["login"].lower()), None)
        if not me or "pm" not in me["roles"]:
            return
        if not project_token()[0]:
            pstate.set_token(REPO, token, user["login"])
            reload_project()
        tok = project_token()[0]
        if REAL_GITHUB and not pstate.prepared(REPO):
            try:
                info = oauth.repo(tok, REPO)
                gh = github_factory(REPO, tok)
                gh.ensure_labels(standard_labels(STATUS_LABELS))
                gh.create_branch(BASE_BRANCH, info.get("default_branch") or "main")
                pstate.mark_prepared(REPO)
            except Exception:  # noqa: BLE001  (chưa chuẩn bị được thì lần đăng nhập sau thử lại)
                pass

    def can_see() -> bool:
        """Vào được dự án khi là thành viên, hoặc collaborator của repo trên GitHub (chỉ xem)."""
        if is_member(members(), CURRENT.get()["login"]):
            return True
        return REPO.lower() in {r["full_name"].lower() for r in my_repos()}

    def _p() -> Project:
        if not real:
            return state["project"]
        if not can_see():
            raise HTTPException(403, f"Bạn không có quyền trên repo {REPO} của dự án")
        token, by = project_token()
        if REAL_GITHUB and not token:
            raise HTTPException(503, "Chưa có token ghi repo: một PM của dự án cần đăng nhập một lần (hoặc đặt GITHUB_TOKEN)")
        with state_lock:
            if state["project"] is None:
                state["project"] = open_project(token, by)
            return state["project"]

    def open_project(token: str | None, by: str | None) -> Project:
        """Dựng engine cho dự án thật. Mỗi repo một file SQLite riêng, nên đổi sang dự án mới không lẫn dữ liệu cũ."""
        pid = slug(REPO)
        gh, clone, gh_env = None, None, None
        if REAL_GITHUB:  # chỉ ghi lên repo thật khi chạy Claude thật, agent giả dùng GitHub giả
            gh = github_factory(REPO, token)
            clone = clone_fn(REPO, token, data_dir / "repos" / pid)
            # MCP server của agent viết code cần đúng repo và token của dự án
            gh_env = {"GITHUB_REPO": REPO, "GITHUB_TOKEN": token}
        edb = ":memory:" if str(db) == ":memory:" else data_dir / f"project-{pid}.sqlite"
        p_docs = docs_dir / pid
        p_docs.mkdir(parents=True, exist_ok=True)
        eng = Engine(edb, github=gh, default_budget=BUDGET, repo_dir=clone, base_branch=BASE_BRANCH,
                     docs_dir=p_docs, test_command=os.environ.get("ADS_TEST_COMMAND"), github_env=gh_env)
        ms = members()
        creator = next((m["login"] for m in ms if "pm" in m["roles"]), by or "")
        return Project(edb, eng, kw.get("runner", RUNNER), False, pid=pid, project=engine_project(template, ms),
                       meta={"members": ms, "createdBy": creator}, seed=False)

    def reload_project() -> None:
        with state_lock:
            state["project"] = None

    # ---------------- dự án
    @app.get("/api/project")
    def get_project():
        return _p().info()

    @app.put("/api/project/members")
    def update_members(body: MembersBody):
        """PM sửa role thành viên (ghi đè danh sách trong file dự án)."""
        if not real:
            raise HTTPException(501, "Chế độ local không sửa role")
        _p()
        if "pm" not in next((m["roles"] for m in members() if m["login"].lower() == CURRENT.get()["login"].lower()), []):
            raise HTTPException(403, "Chỉ PM của dự án được sửa role")
        new = clean_members(body.members)
        if not any("pm" in m["roles"] for m in new):
            raise HTTPException(400, "Cần ít nhất một PM")
        if not any("dev" in m["roles"] for m in new):
            raise HTTPException(400, "Cần ít nhất một Dev")
        pstate.set_members(REPO, new)
        reload_project()
        return _p().info()

    @app.get("/api/people")
    def people():
        """Thành viên dự án (bản thật luôn có người đang đăng nhập)."""
        if not real:
            return state["project"].members()
        u = CURRENT.get()
        out = {m["login"].lower(): dict(m) for m in members()}
        me = out.setdefault(u["login"].lower(), {"login": u["login"], "name": u["name"], "roles": []})
        me["name"] = u["name"]
        return list(out.values())

    @app.get("/api/project/issues")
    def issues():
        w = _p()
        return w.all_issues()

    @app.get("/api/project/issues/events")
    async def issue_events():
        w = _p()

        async def gen():
            seen = -1
            while True:
                if w.version != seen:
                    seen = w.version
                    yield f"data: {json.dumps({'version': seen})}\n\n"
                await asyncio.sleep(1)
        return StreamingResponse(gen(), media_type="text/event-stream")

    @app.get("/api/project/issues/{n}")
    def get_issue(n: int):
        return _p().issue(n)

    @app.get("/api/project/workflows/{wf}")
    def workflow(wf: str):
        w = _p()
        if wf not in w.engine.reg.workflows:
            raise HTTPException(404, f"Không có workflow {wf}")
        return export_workflow(w.engine.reg, wf)

    @app.get("/api/project/issues/{n}/run")
    def get_run(n: int):
        return _p().run(n)

    @app.get("/api/project/runs")
    def runs(active: int = 0):
        w = _p()
        out = [w.run(n) for n in sorted(w.task_runs())]
        return [r for r in out if r["status"] in ("running", "waiting")] if active else out

    @app.get("/api/project/project-runs")
    def project_runs():
        w = _p()
        return [w.project_run(r[0]) for r in w.engine.runs() if r[1] == "project"]

    @app.post("/api/project/project-runs")
    def start_project(body: StartProjectBody, request: Request):
        """PM tải tài liệu lên, engine chạy flow dự án: debate yêu cầu → H1 → Tech Lead → H2 → tạo issue."""
        w = _p()
        actor = who(request, body.actor)
        if "pm" not in next((m["roles"] for m in w.members() if m["login"].lower() == actor.lower()), []):
            raise HTTPException(403, "Chỉ PM của dự án bắt đầu flow dự án")
        if not body.files:
            raise HTTPException(400, "Cần ít nhất một tài liệu")
        folder = docs_dir / w.pid / datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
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

    @app.get("/api/project/project-runs/{rid}/data/{key}")
    def project_data(rid: str, key: str):
        val = _p().engine.data(rid).get(key)
        if val is None:
            raise HTTPException(404, f"Run {rid} chưa có {key}")
        return val

    @app.post("/api/project/project-runs/{rid}/gates/{gate}", status_code=204)
    def decide_project(rid: str, gate: str, body: ProjectGateBody, request: Request):
        _p().decide_project(rid, gate, body.decision, who(request, body.actor), body.comment or "")

    @app.post("/api/project/issues/{n}/run", status_code=204)
    def start_run(n: int, body: RunBody, request: Request):
        _p().start_run(n, who(request, body.actor))

    @app.post("/api/project/issues/{n}/gates/{node_id}", status_code=204)
    def decide(n: int, node_id: str, body: GateBody, request: Request):
        _p().decide(n, node_id, body.decision, who(request, body.actor), body.comment or "")

    @app.get("/api/project/issues/{n}/run/events")
    async def run_events(n: int):
        w = _p()
        w.run_id(n)

        async def gen():
            seen = -1
            while True:
                if w.version != seen:
                    seen = w.version
                    yield f"data: {json.dumps({'type': 'snapshot', 'run': w.run(n), 'issue': w.issue(n)}, ensure_ascii=False)}\n\n"
                await asyncio.sleep(1)
        return StreamingResponse(gen(), media_type="text/event-stream")

    @app.put("/api/project/issues/{n}/reviewer")
    def set_reviewer(n: int):
        raise HTTPException(501, "Đổi reviewer chưa hỗ trợ trên server (chỉ bản demo có)")

    @app.get("/api/project/issues/{n}/preview")
    def preview(n: int):
        raise HTTPException(404, "Preview chưa hỗ trợ trên server (chỉ bản demo có)")

    @app.post("/api/project/issues/{n}/preview")
    def start_preview(n: int):
        raise HTTPException(501, "Preview chưa hỗ trợ trên server (chỉ bản demo có)")

    return app


app = create_app() if os.environ.get("ADS_NO_AUTOAPP") is None else None
