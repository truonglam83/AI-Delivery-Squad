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
import sys
from pathlib import Path

import yaml

from src.engine.core import DEFAULT_DB, ROOT, Engine, RunView

ICON = {"skill": "▸", "gate": "■", "end": "●", "max_visits": "↺", "comment": "  ✉", "status": "  ◆", "start": "○"}


def _line(t: dict) -> str | None:
    ev = t.get("event")
    if ev == "start":
        return f"○ bắt đầu workflow {t['workflow']} (runner: {t['runner']})"
    if ev == "skill":
        s = f"▸ {t['node']:<20} {t['agent']} · {t['skill']} → {t['writes']}"
        if t.get("visit", 1) > 1:
            s += f"  (lần {t['visit']})"
        for p in t.get("problems") or []:
            s += f"\n      ⚠ {p}"
        return s
    if ev == "gate":
        who = f" bởi {t['actor']}" if t.get("actor") else ""
        note = f": {t['comment']}" if t.get("comment") else ""
        return f"■ {t['node']:<20} {t['decision']}{who}{note}"
    if ev == "max_visits":
        return f"↺ {t['node']:<20} vượt số vòng, chuyển tới {t['to']}"
    if ev == "comment":
        return f"    ✉ post lên {t['target']} #{t.get('number')}: {t['title']}"
    if ev == "status":
        return f"    ◆ issue → {t['status']}"
    if ev == "end":
        sp = f", mở workflow {t['spawns']} cho từng issue" if t.get("spawns") else ""
        return f"● {t['node']:<20} kết thúc: {t['outcome']}{sp}"
    return None


def _print(view: RunView, since: int = 0) -> None:
    print(f"\n=== {view.run_id} · {view.label} · {view.state}" + (f" · issue: {view.status}" if view.status else ""))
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
    s.add_argument("--runner", default="fake")
    sub.add_parser("runs")
    st = sub.add_parser("status")
    st.add_argument("run_id")
    st.add_argument("--all", action="store_true", help="in toàn bộ lịch sử")
    dc = sub.add_parser("decide")
    dc.add_argument("run_id")
    dc.add_argument("decision", choices=["approve", "change_request", "reject", "run"])
    dc.add_argument("--actor", default=None)
    dc.add_argument("--comment", default="")
    sh = sub.add_parser("show")
    sh.add_argument("run_id")
    sh.add_argument("key")
    a = ap.parse_args(argv)

    eng = Engine(a.db)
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
        view = eng.start(a.workflow, inputs, runner=a.runner)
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
