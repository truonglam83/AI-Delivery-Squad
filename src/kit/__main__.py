"""CLI của bộ đồ nghề dùng chung.

    python -m src.kit report [--tasks N]     # đo token, tiền input cũ và mới trên flow mẫu
    python -m src.kit repo-map [thư mục]     # in bản đồ repo (cache theo commit)
    python -m src.kit prompt <agent> <skill> # in prompt theo khối, kèm độ dài từng khối
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(prog="python -m src.kit")
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("report")
    r.add_argument("--tasks", type=int, default=1)
    m = sub.add_parser("repo-map")
    m.add_argument("path", nargs="?", default=".")
    p = sub.add_parser("prompt")
    p.add_argument("agent")
    p.add_argument("skill")
    a = ap.parse_args(argv)
    if a.cmd == "report":
        from src.kit.savings import report

        print(report(a.tasks))
    elif a.cmd == "repo-map":
        from src.engine.core import ROOT
        from src.kit.repo_map import RepoMapCache

        print(RepoMapCache(ROOT / ".runs" / "cache" / "repo_map").get(Path(a.path)))
    else:
        from src.kit.prompt import build_parts
        from src.registry.loader import load_registry

        reg, _ = load_registry()
        parts = build_parts(reg, a.agent, a.skill)
        for name in ("shared", "skill", "role"):
            text = getattr(parts, name)
            print(f"===== khối {name}: {len(text)} ký tự =====\n{text}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
