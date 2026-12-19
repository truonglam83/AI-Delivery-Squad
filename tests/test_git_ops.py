"""Thao tác git/GitHub cho chạy thật: REST client, clone bằng token, branch task, chuẩn bị repo khi mở dự án."""

import base64
import subprocess
import time
import urllib.parse
from pathlib import Path

import pytest
import yaml
from fastapi import HTTPException
from fastapi.testclient import TestClient

import server.app as srv
from server.auth import AuthConfig, GitHubOAuth
from src.engine.agent_sdk import Worktrees
from src.engine.fake_github import FakeGitHub
from src.engine.repo import ensure_clone, standard_labels
from src.mcp_gateway.github_rest import GitHubRestClient

ROOT = Path(__file__).resolve().parents[1]


def git(*a, cwd=None):
    return subprocess.run(["git", *a], cwd=cwd, check=True, capture_output=True, text=True).stdout


# ---------------------------------------------------------------- REST client
def test_rest_client_labels_and_branches():
    calls, labels, refs = [], [{"name": "status: Todo"}], {"develop": "abc"}

    def t(method, path, body):
        calls.append((method, path, body))
        if path.endswith("/labels?per_page=100"):
            return labels
        if path.startswith("/repos/o/r/git/ref/heads/"):
            name = path.rsplit("/heads/", 1)[1]
            if name not in refs:
                raise RuntimeError("404")
            return {"object": {"sha": refs[name]}}
        return {}

    gh = GitHubRestClient("o/r", "tok", transport=t)
    assert gh.ensure_labels({"status: Todo": "ededed", "type: bug": "d73a4a"}) == ["type: bug"]
    assert ("POST", "/repos/o/r/labels", {"name": "type: bug", "color": "d73a4a"}) in calls
    gh.add_labels(5, ["doc-changed"])
    assert ("POST", "/repos/o/r/issues/5/labels", {"labels": ["doc-changed"]}) in calls
    assert gh.create_branch("task/TASK-001", "develop") is True
    assert ("POST", "/repos/o/r/git/refs", {"ref": "refs/heads/task/TASK-001", "sha": "abc"}) in calls
    refs["task/TASK-001"] = "abc"
    assert gh.create_branch("task/TASK-001", "develop") is False
    with pytest.raises(RuntimeError):
        gh.create_branch("x", "khong-co")


def test_standard_labels_cover_statuses_and_types():
    labs = standard_labels({"todo": "status: Todo", "done": "status: Done"})
    assert {"status: Todo", "status: Done", "type: task", "type: bug", "severity: critical", "doc-changed"} <= set(labs)


# ---------------------------------------------------------------- clone + worktree trên git thật (repo bare cục bộ)
@pytest.fixture
def origin(tmp_path):
    bare = tmp_path / "host" / "o" / "r.git"
    bare.parent.mkdir(parents=True)
    git("init", "-q", "--bare", "-b", "main", str(bare))
    seed = tmp_path / "seed"
    git("clone", "-q", str(bare), str(seed))
    (seed / "README.md").write_text("x")
    git("add", ".", cwd=seed)
    git("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "init", cwd=seed)
    git("push", "-q", "origin", "HEAD:main", "HEAD:develop", cwd=seed)
    return tmp_path / "host", bare


def test_clone_with_token_and_task_branch_pushed(origin, tmp_path):
    host, bare = origin
    clone = ensure_clone("o/r", "tok-123", tmp_path / "repos" / "ws1", host=f"file://{host}")
    assert (clone / "README.md").exists()
    cfg = git("config", "--get-regexp", "extraheader", cwd=clone)
    assert "Authorization: Basic" in cfg and "tok-123" not in git("remote", "get-url", "origin", cwd=clone)
    assert git("config", "user.name", cwd=clone).strip() == "AI Delivery Squad"
    ensure_clone("o/r", "tok-456", clone, host=f"file://{host}")  # lần sau chỉ fetch, cập nhật token

    wt = Worktrees(clone)
    path = wt.for_task("TASK-001")
    assert path.parent.name == "ws1-worktrees"
    assert "task/TASK-001" in git("branch", "--list", "task/TASK-001", "--format=%(refname:short)", cwd=bare) or \
        "refs/heads/task/TASK-001" in git("show-ref", cwd=bare)
    # agent commit rồi push; mở lại ở máy khác thì làm tiếp trên branch đã có
    (path / "a.py").write_text("print(1)")
    git("add", ".", cwd=path)
    git("commit", "-qm", "feat", cwd=path)
    git("push", "-q", cwd=path)
    other = ensure_clone("o/r", "tok", tmp_path / "repos" / "ws2", host=f"file://{host}")
    p2 = Worktrees(other).for_task("TASK-001")
    assert (p2 / "a.py").exists()


# ---------------------------------------------------------------- server: dự án khai trong file, PM đăng nhập, chạy flow dự án trên repo thật (GitHub giả)
class FakeOAuth:
    def __call__(self, method, url, headers, body):
        if url.endswith("/login/oauth/access_token"):
            return {"access_token": "tok-tom"}
        path = urllib.parse.urlparse(url).path
        if path == "/user":
            return {"login": "tom", "name": "Tom", "avatar_url": ""}
        if path == "/user/repos":
            return [{"full_name": "o/r", "default_branch": "main", "permissions": {"push": True}, "owner": {}}]
        return {"full_name": "o/r", "default_branch": "main", "permissions": {"push": True}}


def test_real_project_prepares_repo_and_runs_project(monkeypatch, tmp_path):
    monkeypatch.setattr(srv, "REAL_GITHUB", True)
    monkeypatch.delenv("GITHUB_TOKEN", raising=False)
    pf = tmp_path / "project.yaml"
    pf.write_text(yaml.safe_dump({**yaml.safe_load(srv.PROJECT_FILE.read_text(encoding="utf-8")), "name": "R", "repo": "o/r",
                                  "members": [{"login": "tom", "role": "pm"}, {"login": "tom", "role": "lead"},
                                              {"login": "an", "role": "dev"}, {"login": "an", "role": "tester"}]}),
                  encoding="utf-8")
    ghs, clones = {}, []
    cfg = AuthConfig("github", "cid", "sec", "http://web.test")
    app = srv.create_app(str(tmp_path / "server.sqlite"), auth=cfg, oauth=GitHubOAuth(cfg, FakeOAuth()),
                         github_factory=lambda repo, token: ghs.setdefault(repo, FakeGitHub(repo)),
                         clone_fn=lambda repo, token, dest: clones.append((repo, token, dest)) or dest,
                         project_file=pf, runner="fake-worker")  # LLM giả, worker GitHub thật chạy trên GitHub giả
    c = TestClient(app, base_url="http://web.test")
    q = urllib.parse.parse_qs(urllib.parse.urlparse(c.get("/api/auth/github/login", follow_redirects=False).headers["location"]).query)
    c.get(f"/api/auth/github/callback?code=x&state={q['state'][0]}", follow_redirects=False)

    # PM đăng nhập: server giữ token của PM và chuẩn bị repo
    gh = ghs["o/r"]
    assert ("create_branch", "develop", "main") in gh.calls
    made = next(x[1] for x in gh.calls if x[0] == "ensure_labels")
    assert "status: Todo" in made and "type: bug" in made

    assert c.get("/api/project").json()["repo"] == "o/r"
    assert clones and clones[0][:2] == ("o/r", "tok-tom")
    W = "/api/project"
    docs = sorted(p for p in (ROOT / "samples").iterdir() if p.is_file())
    files = [{"name": p.name, "contentBase64": base64.b64encode(p.read_bytes()).decode()} for p in docs]
    assert c.post(f"{W}/project-runs", json={"files": [{"name": "x.exe", "contentBase64": "AA=="}]}).status_code == 400
    rid = c.post(f"{W}/project-runs", json={"files": files}).json()["runId"]
    pr = c.get(f"{W}/project-runs").json()[0]
    # Hội đồng debate đồng thuận: không cổng nào cần người, issue tạo luôn
    assert pr["id"] == rid and pr["gate"] is None and pr["stage"] == "issues_created" and pr["debateRound"] == 1
    issues = c.get(f"{W}/issues").json()
    assert issues and all(i["number"] in gh.issues for i in issues)  # issue tạo trên GitHub (giả) của repo


def test_background_mode_returns_immediately():
    proj = yaml.safe_load(srv.PROJECT_FILE.read_text(encoding="utf-8"))
    ws = srv.Project(":memory:", background=True, project={
        **proj, "manual_task_start": True, "autonomy": {"always_human": ["g_solution_review"]}})
    n = sorted(ws.task_runs())[0]
    ws.start_run(n, "an")
    assert ws.run(n)["status"] in ("running", "waiting")
    for _ in range(100):
        if not ws.busy:
            break
        time.sleep(0.05)
    assert not ws.busy and ws.run(n)["currentNode"] == "g_solution_review"
    ws.busy.add(ws.run_id(n))  # đang chạy thì bấm lần nữa bị từ chối
    with pytest.raises(HTTPException):
        ws.execute(ws.run_id(n), lambda: None)
