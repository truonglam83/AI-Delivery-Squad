"""Đăng nhập GitHub và dự án thật (một dự án, khai trong file): GitHub giả, không gọi GitHub thật."""

import urllib.parse

import pytest
import yaml
from fastapi.testclient import TestClient

from server.app import ROOT, create_app
from server.auth import COOKIE, AuthConfig, GitHubOAuth

REPO = "org/tinh-thue"


class FakeGitHub:
    """Code `<login>` đổi được token `tok-<login>`. Repo REPO: tom có quyền ghi, an là collaborator, lan không vào được."""

    ACCESS = {"tom": {REPO: True, "tom/khac": True}, "an": {REPO: True}, "chi": {REPO: False}, "lan": {}}

    def __call__(self, method, url, headers, body):
        if url.endswith("/login/oauth/access_token"):
            code = urllib.parse.parse_qs(body.decode())["code"][0]
            return {"access_token": f"tok-{code}"} if code in self.ACCESS else {"error": "bad_verification_code"}
        login = headers["Authorization"].removeprefix("Bearer tok-")
        access = self.ACCESS[login]
        path = urllib.parse.urlparse(url).path
        if path == "/user":
            return {"login": login, "name": login.title(), "avatar_url": "a"}
        if path == "/user/repos":
            return [{"full_name": r, "private": True, "default_branch": "develop", "permissions": {"push": w},
                     "html_url": f"https://github.com/{r}", "owner": {}} for r, w in access.items()]
        if path.endswith("/collaborators"):
            return [{"login": x} for x in ("tom", "an", "chi")]
        full = path.removeprefix("/repos/")
        if full in access:
            return {"full_name": full, "default_branch": "develop", "permissions": {"push": access[full]}}
        raise PermissionError("404")


CFG = AuthConfig("github", "cid", "sec", "http://web.test")
DEMO = yaml.safe_load((ROOT / "config" / "project.demo.yaml").read_text(encoding="utf-8"))


def _app(tmp_path, **kw):
    f = tmp_path / "project.yaml"
    f.write_text(yaml.safe_dump({**DEMO, "name": "Tính thuế", "repo": REPO, "members": [
        {"login": "tom", "role": "pm"}, {"login": "tom", "role": "lead"}, {"login": "an", "role": "dev"},
        {"login": "chi", "role": "dev"}]}, allow_unicode=True), encoding="utf-8")
    return create_app(":memory:", auth=CFG, oauth=GitHubOAuth(CFG, FakeGitHub()), project_file=f, **kw)


def _as(app, login):
    c = TestClient(app, base_url="http://web.test")
    r = c.get("/api/auth/github/login", follow_redirects=False)
    q = urllib.parse.parse_qs(urllib.parse.urlparse(r.headers["location"]).query)
    assert q["redirect_uri"] == ["http://web.test/api/auth/github/callback"]
    r = c.get(f"/api/auth/github/callback?code={login}&state={q['state'][0]}", follow_redirects=False)
    assert r.status_code == 302 and r.headers["location"] == "http://web.test/"
    return c


def test_demo_mode_has_no_login():
    c = TestClient(create_app(":memory:", auth=AuthConfig("demo")))
    assert c.get("/api/auth/config").json() == {"mode": "demo"}
    assert c.get("/api/project/issues").status_code == 200
    assert c.get("/api/project").json()["id"] == "demo"


def test_everything_needs_login(tmp_path):
    c = TestClient(_app(tmp_path), base_url="http://web.test")
    assert c.get("/api/auth/config").json() == {"mode": "github"}
    for path in ("/api/auth/me", "/api/project", "/api/project/issues", "/api/people"):
        assert c.get(path).status_code == 401, path


def test_login_me_and_bad_state(tmp_path):
    app = _app(tmp_path)
    c = _as(app, "tom")
    assert c.get("/api/auth/me").json() == {"login": "tom", "name": "Tom", "avatarUrl": "a"}
    assert "tok-" not in c.get("/api/auth/me").text  # token không về trình duyệt
    d = TestClient(app, base_url="http://web.test")
    d.get("/api/auth/github/login", follow_redirects=False)
    r = d.get("/api/auth/github/callback?code=tom&state=sai", follow_redirects=False)
    assert "login_error=state" in r.headers["location"] and COOKIE not in d.cookies


def test_project_comes_from_file_members_and_collaborators_get_in(tmp_path):
    app = _app(tmp_path)
    tom = _as(app, "tom")
    w = tom.get("/api/project").json()
    assert w["repo"] == REPO and w["name"] == "Tính thuế" and w["createdBy"] == "tom"
    assert {m["login"]: m["roles"] for m in w["members"]} == {"tom": ["pm", "lead"], "an": ["dev"], "chi": ["dev"]}
    assert tom.get("/api/project/issues").json() == []  # dự án thật, chưa có run
    # không còn endpoint tạo/xoá dự án hay liệt kê repo
    assert tom.post("/api/project", json={}).status_code == 405
    assert tom.get("/api/git/repos").status_code == 404
    an = _as(app, "an")
    assert [p["roles"] for p in an.get("/api/people").json() if p["login"] == "an"] == [["dev"]]
    lan = _as(app, "lan")  # không vào được repo
    assert lan.get("/api/project").status_code == 403
    assert lan.get("/api/project/issues").status_code == 403


def test_only_pm_edits_roles(tmp_path):
    app = _app(tmp_path)
    tom, an = _as(app, "tom"), _as(app, "an")
    assert an.put("/api/project/members", json={"members": []}).status_code == 403
    assert tom.put("/api/project/members", json={"members": [{"login": "an", "roles": ["dev"]}]}).status_code == 400  # thiếu PM
    w = tom.put("/api/project/members", json={"members": [{"login": "tom", "roles": ["pm"]},
                                                          {"login": "an", "roles": ["dev", "tester"]}]}).json()
    assert {m["login"]: m["roles"] for m in w["members"]} == {"tom": ["pm"], "an": ["dev", "tester"]}
    assert app.state.pstate.members(REPO)[1]["roles"] == ["dev", "tester"]


def test_real_project_file_needs_a_repo(tmp_path):
    f = tmp_path / "p.yaml"
    f.write_text(yaml.safe_dump({**DEMO, "repo": "your-org/your-repo"}), encoding="utf-8")
    with pytest.raises(SystemExit):
        create_app(":memory:", auth=CFG, oauth=GitHubOAuth(CFG, FakeGitHub()), project_file=f)


def test_logout(tmp_path):
    c = _as(_app(tmp_path), "tom")
    assert c.post("/api/auth/logout").status_code == 204
    c.cookies.clear()
    assert c.get("/api/auth/me").status_code == 401
