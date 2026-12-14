"""CLI: python -m src.registry [validate | export <workflow> | mermaid <workflow> | prompt <agent> <skill> | catalog]."""

from __future__ import annotations

import json
import sys

from src.registry.export import export_workflow, to_mermaid
from src.registry.prompt import build_prompt
from src.registry.validator import validate


def main(argv: list[str]) -> int:
    cmd = argv[0] if argv else "validate"
    reg, issues = validate()
    errors = [i for i in issues if i.level == "error"]
    if cmd == "validate":
        print(f"Skills: {len(reg.skills)} | Agents: {len(reg.agents)} | Workflows: {len(reg.workflows)}")
        for wf in reg.workflows.values():
            gates = sum(1 for n in wf.nodes if n.type == "gate")
            debates = sum(1 for n in wf.nodes if n.type == "debate")
            extra = f", {debates} debate" if debates else ""
            print(f"  - {wf.id} v{wf.version}: {len(wf.nodes)} node, {gates} cổng{extra}")
        for i in issues:
            print(i)
        print("OK" if not errors else f"{len(errors)} lỗi")
        return 1 if errors else 0
    if errors:
        print("\n".join(map(str, errors)))
        return 1
    if cmd == "export":
        print(json.dumps(export_workflow(reg, argv[1]), ensure_ascii=False, indent=2))
    elif cmd == "mermaid":
        print(to_mermaid(reg, argv[1]))
    elif cmd == "catalog":
        from src.registry.catalog import build_catalog
        print(build_catalog(reg), end="")
    elif cmd == "prompt":
        print(build_prompt(reg, argv[1], argv[2]))
    else:
        print(__doc__)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
