"""Server API nối Workspace với engine (agent giả)."""

import os

os.environ.setdefault("ADS_NO_AUTOAPP", "1")

import pytest
from fastapi.testclient import TestClient

from server.app import create_app

W = "/api/workspaces/demo"


@pytest.fixture
def c():
    return TestClient(create_app(":memory:"))


def test_seed_creates_issues_waiting_for_dev(c):
    issues = c.get(f"{W}/issues").json()
    assert [i["status"] for i in issues] == ["Todo"] * len(issues) and len(issues) >= 2
    run = c.get(f"{W}/issues/12/run").json()
    assert run["status"] == "waiting" and run["currentNode"] == "dev_run" and run["waitingFor"] == "an"
    assert c.get(f"{W}/project-runs").json()[0]["stage"] == "issues_created"


def test_only_waiting_person_can_act(c):
    assert c.post(f"{W}/issues/12/run", json={"actor": "chi"}).status_code == 403
    assert c.post(f"{W}/issues/12/gates/g_solution_review", json={"decision": "approve", "actor": "lan"}).status_code == 409


def test_full_task_through_api(c):
    assert c.post(f"{W}/issues/12/run", json={"actor": "an"}).status_code == 204
    run = c.get(f"{W}/issues/12/run").json()
    assert run["currentNode"] == "g_solution_review" and run["waitingFor"] == "lan"
    assert any(a["kind"] == "review" for a in run["artifacts"])  # bản review A8 soạn sẵn
    # Nút "yêu cầu sửa" của UI gửi reject: cổng H4 hiểu là change_request
    assert c.post(f"{W}/issues/12/gates/g_solution_review", json={"decision": "reject", "actor": "lan", "comment": "Đổi hướng"}).status_code == 204
    assert c.get(f"{W}/issues/12/run").json()["currentNode"] == "g_solution_review"
    for gate, actor in [("g_solution_review", "lan"), ("g3_peer_review", "chi")]:
        assert c.post(f"{W}/issues/12/gates/{gate}", json={"decision": "approve", "actor": actor}).status_code == 204
    assert c.get(f"{W}/issues/12").json()["status"] == "Need test"
    assert c.post(f"{W}/issues/12/run", json={"actor": "binh"}).status_code == 204
    assert c.post(f"{W}/issues/12/gates/g4_test_signoff", json={"decision": "approve", "actor": "binh"}).status_code == 204
    issue = c.get(f"{W}/issues/12").json()
    assert issue["status"] == "Done" and c.get(f"{W}/issues/12/run").json()["status"] == "done"


def test_workflow_export_for_diagram(c):
    wf = c.get(f"{W}/workflows/task").json()
    assert {"dev_run", "g_solution_review", "done"} <= {n["id"] for n in wf["nodes"]}
