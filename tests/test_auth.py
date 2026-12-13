"""Đăng nhập GitHub: OAuth giả, không gọi GitHub thật."""

import urllib.parse

import pytest
from fastapi.testclient import TestClient

from server.app import create_app
from server.auth import COOKIE, AuthConfig, GitHubOAuth

W = "/api/workspaces/demo"


class FakeGitHub:
    """Giả GitHub: code 'good' đổi được token; token đó là người dùng `user`."""

    def __init__(self, user="an"):
        self.user, self.calls = user, []

    def __call__(self, method, url, headers, body):
        self.calls.append((method, url))
        if url.endswith("/login/oauth/access_token"):
            code = urllib.parse.parse_qs(body.decode())["code"][0]
            return {"access_token": "tok-1"} if code == "good" else {"error": "bad_verification_code"}
        assert headers["Authorization"] == "Bearer tok-1"
        if url.endswith("/user"):
            return {"login": self.user, "name": "An Nguyễn", "avatar_url": "https://avatars/x"}
        if "/user/repos" in url:
            return [{"full_name": "demo-org/tinh-thue", "private": True, "html_url": "https://github.com/demo-org/tinh-thue",
                     "description": "Tính thuế", "default_branch": "develop", "language": "Python",
                     "permissions": {"push": True}, "owner": {"avatar_url": "a"}, "pushed_at": "2026-12-13T00:00:00Z"},
                    {"full_name": "an/khac", "private": False, "html_url": "https://github.com/an/khac",
                     "default_branch": "main", "permissions": {"push": True}, "owner": {}}]
        raise AssertionError(url)


def _client(user="an"):
    cfg = AuthConfig("github", "cid", "sec", "http://web.test")
    gh = FakeGitHub(user)
    return TestClient(create_app(":memory:", auth=cfg, oauth=GitHubOAuth(cfg, gh)), base_url="http://web.test"), gh


def _login(c, code="good"):
    r = c.get("/api/auth/github/login", follow_redirects=False)
    assert r.status_code == 302 and r.headers["location"].startswith("https://github.com/login/oauth/authorize?")
    q = urllib.parse.parse_qs(urllib.parse.urlparse(r.headers["location"]).query)
    assert q["redirect_uri"] == ["http://web.test/api/auth/github/callback"] and q["client_id"] == ["cid"]
    return c.get(f"/api/auth/github/callback?code={code}&state={q['state'][0]}", follow_redirects=False)


def test_demo_mode_has_no_login():
    c = TestClient(create_app(":memory:", auth=AuthConfig("demo")))
    assert c.get("/api/auth/config").json() == {"mode": "demo"}
    assert c.get(f"{W}/issues").status_code == 200


def test_everything_needs_login_in_github_mode():
    c, _ = _client()
    assert c.get("/api/auth/config").json() == {"mode": "github"}
    assert c.get("/api/auth/me").status_code == 401
    assert c.get(f"{W}/issues").status_code == 401
    assert c.get("/api/git/repos").status_code == 401


def test_login_flow_sets_session_and_lists_repos():
    c, _ = _client()
    r = _login(c)
    assert r.status_code == 302 and r.headers["location"] == "http://web.test/"
    assert COOKIE in c.cookies
    assert c.get("/api/auth/me").json() == {"login": "an", "name": "An Nguyễn", "avatarUrl": "https://avatars/x"}
    repos = c.get("/api/git/repos").json()
    assert [x["fullName"] for x in repos] == ["demo-org/tinh-thue", "an/khac"]
    assert repos[0]["workspaceId"] == "demo" and repos[0]["language"] == "Python" and "workspaceId" not in repos[1]
    assert "tok-1" not in c.get("/api/auth/me").text  # token không về trình duyệt
    me = [p for p in c.get("/api/people").json() if p["login"] == "an"][0]
    assert me["roles"] == ["dev"] and me["name"] == "An Nguyễn"


def test_bad_state_or_code_is_rejected():
    c, _ = _client()
    c.get("/api/auth/github/login", follow_redirects=False)
    r = c.get("/api/auth/github/callback?code=good&state=sai", follow_redirects=False)
    assert "login_error=state" in r.headers["location"] and COOKIE not in c.cookies
    assert "login_error=exchange" in _login(c, "bad").headers["location"]


def test_actor_is_logged_in_user_not_body():
    c, _ = _client("chi")
    _login(c)
    # chi giả làm an: server bỏ qua actor trong body, dùng người đăng nhập, nên bị từ chối
    assert c.post(f"{W}/issues/12/run", json={"actor": "an"}).status_code == 403
    c2, _ = _client("an")
    _login(c2)
    assert c2.post(f"{W}/issues/12/run", json={}).status_code == 204


def test_logout():
    c, _ = _client()
    _login(c)
    assert c.post("/api/auth/logout").status_code == 204
    c.cookies.clear()
    assert c.get("/api/auth/me").status_code == 401
