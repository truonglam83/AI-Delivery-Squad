"""Preflight: không gọi model sinh chữ, kiểm bằng client và GitHub giả."""

import subprocess

from src.engine.preflight import FAIL, OK, WARN, preflight


class FakeModels:
    def __init__(self, missing=()):
        self.missing = set(missing)

    def retrieve(self, m):
        if m in self.missing:
            raise RuntimeError("not_found")
        return {"id": m}


class FakeClient:
    def __init__(self, missing=()):
        self.models = FakeModels(missing)


def _gh(private=True, push=True, branch=True):
    def get(path):
        if path.endswith("/branches/develop"):
            if not branch:
                raise RuntimeError("404")
            return {}
        return {"private": private, "permissions": {"push": push}}
    return get


def _by(checks, prefix):
    return [c for c in checks if c.name.startswith(prefix)]


def test_offline_missing_everything_fails(tmp_path):
    cs = preflight({}, run=lambda cmd: None)
    assert _by(cs, "Anthropic: credential")[0].status == FAIL
    assert _by(cs, "GitHub: repo")[0].status == FAIL
    assert _by(cs, "Trần chi phí")[0].status == FAIL
    assert not _by(cs, "Anthropic: model")  # offline không gọi API


def test_online_all_good(tmp_path):
    repo = tmp_path / "repo"
    subprocess.run(["git", "init", "-q", str(repo)], check=True)
    subprocess.run(["git", "-C", str(repo), "remote", "add", "origin", "https://github.com/me/sandbox.git"], check=True)
    doc = tmp_path / "a.docx"
    doc.write_text("x")
    env = {"ANTHROPIC_API_KEY": "k", "GITHUB_REPO": "me/sandbox", "GITHUB_TOKEN": "t", "ADS_REPO_DIR": str(repo),
           "ADS_BUDGET_USD": "15", "ADS_DOCS": str(doc), "ADS_RUNNER": "claude"}
    from src.engine.preflight import _run

    cs = preflight(env, online=True, client=FakeClient(), gh_get=_gh(), run=_run)
    bad = [c for c in cs if c.status != OK]
    assert not bad, bad


def test_online_flags_problems():
    env = {"ANTHROPIC_API_KEY": "k", "GITHUB_REPO": "me/sandbox", "GITHUB_TOKEN": "t", "ADS_BUDGET_USD": "abc"}
    cs = preflight(env, online=True, client=FakeClient(missing={"claude-sonnet-5-5"}),
                   gh_get=_gh(private=False, push=False, branch=False), run=lambda cmd: None)
    assert _by(cs, "Anthropic: model claude-sonnet-5-5")[0].status == FAIL
    assert _by(cs, "GitHub: quyền ghi")[0].status == FAIL
    assert _by(cs, "GitHub: repo private")[0].status == WARN
    assert _by(cs, "GitHub: branch develop")[0].status == FAIL
    assert _by(cs, "Trần chi phí")[0].status == FAIL


def test_cli_refuses_claude_without_budget(capsys, tmp_path):
    from src.engine.__main__ import main

    assert main(["--db", str(tmp_path / "x.sqlite"), "start", "project", "--runner", "claude"]) == 2


def test_server_mode_skips_cli_github_checks(tmp_path):
    pf = tmp_path / "project.yaml"
    pf.write_text("name: X\nrepo: org/x\nmembers: []\n", encoding="utf-8")
    env = {"GITHUB_CLIENT_ID": "cid", "GITHUB_CLIENT_SECRET": "sec", "ADS_BUDGET_USD": "10", "ADS_RUNNER": "claude",
           "ADS_PROJECT_FILE": str(pf)}
    checks = preflight(env, run=lambda cmd: "git version 2.40")
    names = {c.name: c for c in checks}
    assert "GitHub: repo và token" not in names and "Repo local (ADS_REPO_DIR)" not in names
    assert names["GitHub OAuth App"].status == OK
    assert names["git"].status == OK
    assert names["File dự án (ADS_PROJECT_FILE)"].status == OK
    assert not any(c.status == FAIL for c in checks if c.name in ("GitHub OAuth App", "git", "Trần chi phí (ADS_BUDGET_USD)"))


def test_server_mode_needs_secret():
    checks = preflight({"GITHUB_CLIENT_ID": "cid"}, run=lambda cmd: "git version 2")
    assert {c.name: c for c in checks}["GitHub OAuth App"].status == FAIL
    assert {c.name: c for c in checks}["File dự án (ADS_PROJECT_FILE)"].status == FAIL
