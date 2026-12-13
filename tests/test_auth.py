"""Đăng nhập GitHub và workspace thật: GitHub giả, không gọi GitHub thật."""

import urllib.parse

from fastapi.testclient import TestClient

from server.app import create_app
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


def _app():
    return create_app(":memory:", auth=CFG, oauth=GitHubOAuth(CFG, FakeGitHub()))


def _as(app, login):
    c = TestClient(app, base_url="http://web.test")
    r = c.get("/api/auth/github/login", follow_redirects=False)
    q = urllib.parse.parse_qs(urllib.parse.urlparse(r.headers["location"]).query)
    assert q["redirect_uri"] == ["http://web.test/api/auth/github/callback"]
    r = c.get(f"/api/auth/github/callback?code={login}&state={q['state'][0]}", follow_redirects=False)
    assert r.status_code == 302 and r.headers["location"] == "http://web.test/"
    return c


ENABLE = {"fullName": REPO, "name": "Tính thuế", "preview": {"command": "npm run dev", "port": 5173},
          "members": [{"login": "tom", "roles": ["pm", "lead"]}, {"login": "an", "roles": ["dev"]},
                      {"login": "chi", "roles": ["dev"]}, {"login": "x", "roles": []}]}


def test_demo_mode_has_no_login():
    c = TestClient(create_app(":memory:", auth=AuthConfig("demo")))
    assert c.get("/api/auth/config").json() == {"mode": "demo"}
    assert c.get("/api/workspaces/demo/issues").status_code == 200


def test_everything_needs_login():
    c = TestClient(_app(), base_url="http://web.test")
    assert c.get("/api/auth/config").json() == {"mode": "github"}
    for path in ("/api/auth/me", "/api/workspaces", "/api/git/repos", "/api/people"):
        assert c.get(path).status_code == 401, path


def test_login_me_and_bad_state():
    app = _app()
    c = _as(app, "tom")
    assert c.get("/api/auth/me").json() == {"login": "tom", "name": "Tom", "avatarUrl": "a"}
    assert "tok-" not in c.get("/api/auth/me").text  # token không về trình duyệt
    d = TestClient(app, base_url="http://web.test")
    d.get("/api/auth/github/login", follow_redirects=False)
    r = d.get("/api/auth/github/callback?code=tom&state=sai", follow_redirects=False)
    assert "login_error=state" in r.headers["location"] and COOKIE not in d.cookies


def test_no_workspace_until_created_then_collaborators_see_it():
    app = _app()
    tom = _as(app, "tom")
    assert tom.get("/api/workspaces").json() == []
    repos = {r["fullName"]: r for r in tom.get("/api/git/repos").json()}
    assert repos[REPO]["sshAccess"] and repos[REPO]["collaborators"] == ["tom", "an", "chi"] and "workspaceId" not in repos[REPO]

    w = tom.post("/api/workspaces", json=ENABLE).json()
    assert w["id"] == "tinh-thue" and w["createdBy"] == "tom" and w["defaultBranch"] == "develop"
    assert {m["login"]: m["roles"] for m in w["members"]} == {"tom": ["pm", "lead"], "an": ["dev"], "chi": ["dev"]}
    assert tom.get("/api/workspaces/tinh-thue/issues").json() == []  # workspace mới, chưa có run
    assert tom.get("/api/git/repos").json()[0]["workspaceId"] == "tinh-thue"

    # không tạo trùng repo
    assert tom.post("/api/workspaces", json=ENABLE).status_code == 409
    an = _as(app, "an")
    assert an.post("/api/workspaces", json=ENABLE).status_code == 409

    # collaborator thấy workspace; người không vào được repo thì không thấy
    assert [x["id"] for x in an.get("/api/workspaces").json()] == ["tinh-thue"]
    assert [p["roles"] for p in an.get("/api/people").json() if p["login"] == "an"] == [["dev"]]
    lan = _as(app, "lan")
    assert lan.get("/api/workspaces").json() == []
    assert lan.get("/api/workspaces/tinh-thue").status_code == 404


def test_enable_needs_write_access_and_only_creator_edits():
    app = _app()
    chi = _as(app, "chi")  # chỉ đọc
    assert chi.post("/api/workspaces", json=ENABLE).status_code == 403
    tom = _as(app, "tom")
    tom.post("/api/workspaces", json=ENABLE)
    an = _as(app, "an")
    assert an.put("/api/workspaces/tinh-thue/members", json={"members": []}).status_code == 403
    assert an.delete("/api/workspaces/tinh-thue").status_code == 403
    w = tom.put("/api/workspaces/tinh-thue/members", json={"members": [{"login": "an", "roles": ["dev", "tester"]}]}).json()
    assert {m["login"]: m["roles"] for m in w["members"]} == {"an": ["dev", "tester"], "tom": ["pm"]}  # người tạo luôn là PM
    assert tom.delete("/api/workspaces/tinh-thue").status_code == 204
    assert an.get("/api/workspaces").json() == []


def test_logout():
    c = _as(_app(), "tom")
    assert c.post("/api/auth/logout").status_code == 204
    c.cookies.clear()
    assert c.get("/api/auth/me").status_code == 401
