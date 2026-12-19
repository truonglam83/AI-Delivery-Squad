"""CLI knowledge graph của dự án.

    python -m src.kg build [--root .] [--force]          # index docs, registry, code của repo (incremental)
    python -m src.kg docs <thư mục>                       # index tài liệu khách (docx, xlsx, md, txt)
    python -m src.kg runs [--engine-db .runs/engine.sqlite] [--run ID ...]  # index artifact REQ/US/TASK... của engine
    python -m src.kg artifacts <file.json>                # index artifact từ file JSON (tên state -> contract)
    python -m src.kg graphify <graph.json>                # nạp graph.json do graphify sinh ra
    python -m src.kg search "từ khoá" [--kind skill]
    python -m src.kg explain <id|tên>
    python -m src.kg read <id|tên>
    python -m src.kg path <A> <B>
    python -m src.kg impact <id|tên>
    python -m src.kg stats
    python -m src.kg html [--out .runs/knowledge.html] [--kinds skill,agent,...]
    python -m src.kg measure                              # đo token: đọc file so với hỏi graph

Tuỳ chọn chung: --db (mặc định .runs/knowledge.sqlite hoặc $SQUAD_KG_DB), --project (mặc định $SQUAD_KG_PROJECT,
rồi tên dự án trong $ADS_PROJECT_FILE, không có thì squad = chính repo này).
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from src.kg import build
from src.kg.query import ROOT, KnowledgeGraph


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(prog="python -m src.kg")
    ap.add_argument("--db")
    ap.add_argument("--project")
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build")
    b.add_argument("--root", default=str(ROOT))
    b.add_argument("--force", action="store_true")
    d = sub.add_parser("docs")
    d.add_argument("dir")
    d.add_argument("--force", action="store_true")
    r = sub.add_parser("runs")
    r.add_argument("--engine-db", default=str(ROOT / ".runs" / "engine.sqlite"))
    r.add_argument("--run", action="append")
    a_ = sub.add_parser("artifacts")
    a_.add_argument("file")
    g = sub.add_parser("graphify")
    g.add_argument("file")
    s = sub.add_parser("search")
    s.add_argument("query")
    s.add_argument("--kind", default="")
    s.add_argument("--limit", type=int, default=8)
    for name in ("explain", "read", "impact"):
        sub.add_parser(name).add_argument("ref")
    p = sub.add_parser("path")
    p.add_argument("a")
    p.add_argument("b")
    sub.add_parser("stats")
    h = sub.add_parser("html")
    h.add_argument("--out", default=str(ROOT / ".runs" / "knowledge.html"))
    h.add_argument("--kinds", default="")
    sub.add_parser("measure")
    a = ap.parse_args(argv)

    kg = KnowledgeGraph(a.db, a.project)
    st, proj = kg.store, kg.project
    if a.cmd == "build":
        print(build.index_repo(st, proj, a.root, a.force))
    elif a.cmd == "docs":
        print(build.index_documents(st, proj, a.dir, a.force))
    elif a.cmd == "runs":
        print(build.index_engine_runs(st, proj, a.engine_db, a.run))
    elif a.cmd == "artifacts":
        data = json.loads(Path(a.file).read_text(encoding="utf-8"))
        changed = build.index_artifacts(st, proj, f"artifacts:{Path(a.file).name}", data)
        print("đã index" if changed else "không đổi")
    elif a.cmd == "graphify":
        print(f"nạp {build.import_graphify(st, proj, a.file)} node từ graphify")
    elif a.cmd == "search":
        print(kg.search(a.query, a.kind, a.limit))
    elif a.cmd in ("explain", "read", "impact"):
        print(getattr(kg, a.cmd)(a.ref))
    elif a.cmd == "path":
        print(kg.path(a.a, a.b))
    elif a.cmd == "stats":
        print(kg.overview())
    elif a.cmd == "html":
        from src.kg.html import export_html

        kinds = set(filter(None, a.kinds.split(","))) or None
        print(export_html(st, proj, a.out, kinds))
    elif a.cmd == "measure":
        from src.kg.measure import measure, report

        kg.ensure_built()
        print(report(measure(kg, ROOT)))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
