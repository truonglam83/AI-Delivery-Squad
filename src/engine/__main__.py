"""CLI của engine.

    python -m src.engine demo                    # chạy flow project với agent giả, dừng ở cổng đầu tiên
    python -m src.engine runs                    # liệt kê các run
    python -m src.engine status <run_id> [--all] # xem run đang ở đâu, đang chờ ai
    python -m src.engine decide <run_id> approve|change_request|reject|run [--actor x] [--comment "..."]
    python -m src.engine start <workflow> --input key=file.json|yaml ... [--runner fake|fake-happy]
    python -m src.engine show <run_id> <state_key> # in JSON một kết quả trong state

State lưu ở .runs/engine.sqlite (đổi bằng --db). Run project xong sẽ tự mở run task cho từng issue.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

import yaml

from src.engine.core import DEFAULT_DB, ROOT, Engine, RunView
from src.engine.format import describe as _line

def _knowledge(eng: Engine, run_id: str) -> None:
    """Một dòng cho biết knowledge graph của dự án đã có gì (engine index sau mỗi bước)."""
    from src.kg.sync import project_key

    project = project_key(eng.data(run_id))
    if eng.knowledge and project:
        st = eng.knowledge.status(project)
        kinds = ", ".join(f"{k} {v}" for k, v in list(st["kinds"].items())[:8])
        print(f"\n  Knowledge graph '{project}': {st['nodes']} node, {st['edges']} cạnh ({kinds}). "
              f"Tra: python -m src.kg --db {eng.knowledge.db} --project {project} stats")


def _print(view: RunView, since: int = 0) -> None:
    cost = f" · đã tiêu {view.spent:.2f}" + (f"/{view.budget:.2f}" if view.budget else "") + " USD" if view.spent or view.budget else ""
    print(f"\n=== {view.run_id} · {view.label} · {view.state}" + (f" · issue: {view.status}" if view.status else "") + cost)
    for t in view.trace[since:]:
        s = _line(t)
        if s:
            print("  " + s.replace("\n", "\n  "))
    if view.waiting:
        w = view.waiting
        print(f"\n  ⏸ Đang chờ cổng {w['gate']} ({w['mode']}) · role {w['role']}" + (f" · người làm: {w['actor']}" if w.get("actor") else ""))
        if w.get("shows"):
            print(f"    Xem: {', '.join(w['shows'])}  (python -m src.engine show {view.run_id} <tên>)")
        d = w.get("draft") or {}
        if d.get("text"):
            print("    Bản review A8 soạn sẵn (runner giả thì đây là văn bản mẫu):\n      " + d["text"].replace("\n", "\n      "))
        opts = "|".join(w["options"]) if w.get("options") else "run"
        print(f"    Tiếp: python -m src.engine decide {view.run_id} {opts}")


def _load(path: str):
    text = Path(path).read_text(encoding="utf-8")
    return yaml.safe_load(text) if path.endswith((".yaml", ".yml")) else json.loads(text)


def _after(eng: Engine, view: RunView) -> None:
    for kid in eng.spawn_children(view.run_id):
        _print(kid)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m src.engine")
    ap.add_argument("--db", default=str(DEFAULT_DB))
    sub = ap.add_subparsers(dest="cmd", required=True)
    d = sub.add_parser("demo", help="chạy flow project trên tài liệu mẫu với agent giả")
    d.add_argument("--raw", action="store_true", help="dùng nguyên đầu ra mẫu (có vòng lặp, lỗi check), không chỉnh cho suôn sẻ")
    s = sub.add_parser("start")
    s.add_argument("workflow")
    s.add_argument("--input", action="append", default=[], metavar="key=file")
    s.add_argument("--runner", default="fake", help="fake | fake-happy | fake-worker (agent giả + worker GitHub) | claude (Claude thật, tốn tiền)")
    s.add_argument("--budget", type=float, default=None, help="trần chi phí USD cho run, chạm trần thì dừng chờ duyệt")
    sub.add_parser("runs")
    st = sub.add_parser("status")
    st.add_argument("run_id")
    st.add_argument("--all", action="store_true", help="in toàn bộ lịch sử")
    dc = sub.add_parser("decide")
    dc.add_argument("run_id")
    dc.add_argument("decision", choices=["approve", "change_request", "reject", "run"])
    dc.add_argument("--actor", default=None)
    dc.add_argument("--comment", default="")
    es = sub.add_parser("estimate", help="ước tính token và chi phí trước khi chạy thật")
    es.add_argument("--docs", nargs="*", help="tài liệu thật để đếm đúng phần lớn nhất")
    es.add_argument("--tasks", type=int, default=3, help="số task dự kiến (nhân chi phí flow task)")
    es.add_argument("--loops", type=float, default=1.5, help="hệ số vòng sửa trung bình cho flow task")
    es.add_argument("--api", action="store_true", help="đếm input bằng API count_tokens (miễn phí, cần key)")
    pf = sub.add_parser("preflight", help="kiểm tra đủ điều kiện chạy thật (không tốn token)")
    pf.add_argument("--online", action="store_true", help="gọi API miễn phí: models.retrieve, đọc repo GitHub")
    sh = sub.add_parser("show")
    sh.add_argument("run_id")
    sh.add_argument("key")
    a = ap.parse_args(argv)

    if a.cmd == "preflight":
        from src.engine.preflight import FAIL, preflight, render

        checks = preflight(online=a.online)
        print(render(checks))
        return 1 if any(c.status == FAIL for c in checks) else 0

    if a.cmd == "estimate":
        from src.engine.estimate import estimate, render
        from src.registry.loader import load_registry

        reg, _ = load_registry(ROOT)
        client = None
        if a.api:
            import anthropic

            client = anthropic.Anthropic()
        bundle = None
        if a.docs:
            from src.contracts.artifacts import DocumentSource
            from src.workers.ingest import run as ingest

            bundle = ingest({"source": DocumentSource(paths=a.docs)})
        p = estimate(reg, "project", client, bundle)
        t = estimate(reg, "task", client, None, loops=a.loops)
        print(render(p, "flow dự án (một lần)"))
        print()
        print(render(t, f"flow task (mỗi task, hệ số vòng {a.loops})"))
        total = sum(r.cost_usd for r in p) + a.tasks * sum(r.cost_usd for r in t)
        print(f"\n≈ Tổng cho 1 lần chạy với {a.tasks} task: {total:.2f} USD (chưa gồm agent viết code bằng Agent SDK ở bước 5)")
        return 0

    github = None
    if os.environ.get("GITHUB_REPO") and os.environ.get("GITHUB_TOKEN"):
        # Có GITHUB_REPO + GITHUB_TOKEN thì runner claude/fake-worker thao tác trên repo thật
        from src.mcp_gateway.github_rest import GitHubRestClient

        github = GitHubRestClient(os.environ["GITHUB_REPO"], os.environ["GITHUB_TOKEN"])
    # ADS_REPO_DIR: bản clone repo thật, agent viết code làm việc trong worktree tách từ đây
    eng = Engine(a.db, github=github, repo_dir=os.environ.get("ADS_REPO_DIR"))
    if a.cmd == "demo":
        project = _load(str(ROOT / "config" / "project.example.yaml"))
        source = {"paths": [str(p.relative_to(ROOT)) for p in sorted((ROOT / "samples").glob("*")) if p.is_file()]}
        view = eng.start("project", {"project": project, "source": source}, label="demo",
                         runner="fake" if a.raw else "fake-happy")
        _print(view)
    elif a.cmd == "start":
        inputs = {}
        for item in a.input:
            k, _, f = item.partition("=")
            inputs[k] = _load(f)
        if a.runner == "claude" and not a.budget:
            print("--runner claude cần --budget (trần chi phí USD cho run).")
            return 2
        view = eng.start(a.workflow, inputs, runner=a.runner, budget_usd=a.budget)
        _print(view)
        _after(eng, view)
    elif a.cmd == "runs":
        rows = eng.runs()
        if not rows:
            print("Chưa có run nào. Thử: python -m src.engine demo")
        for rid, wf, parent, label, state, created, runner in rows:
            ind = "    " if parent else ""
            print(f"{ind}{rid:<22} {state:<8} {label:<24} {runner}")
    elif a.cmd == "status":
        view = eng.view(a.run_id)
        n = 0 if a.all else max(0, len(view.trace) - 12)
        _print(view, n)
        _knowledge(eng, a.run_id)
    elif a.cmd == "decide":
        before = eng.view(a.run_id)
        if not before.waiting:
            print(f"Run {a.run_id} không chờ cổng nào ({before.state}).")
            return 1
        actor = a.actor or before.waiting.get("actor") or before.waiting.get("role") or "human"
        decision = None if a.decision == "run" else a.decision
        view = eng.decide(a.run_id, decision, actor=actor, comment=a.comment)
        _print(view, len(before.trace))
        _after(eng, view)
    elif a.cmd == "show":
        val = eng.data(a.run_id).get(a.key)
        if val is None:
            print(f"Run {a.run_id} chưa có '{a.key}'. Có: {', '.join(sorted(eng.data(a.run_id)))}")
            return 1
        print(json.dumps(val, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
