"""W1 diff-documents: so tài liệu mới với baseline theo từng heading, không dùng LLM."""

from __future__ import annotations

import re

from src.contracts.artifacts import DocChange, DocumentDiff

_HEADING = re.compile(r"^(#{1,6})\s+(.*)$")


def _sections(markdown: str) -> dict[str, str]:
    """Đường heading ('A > B') → nội dung chuẩn hoá của đoạn đó."""
    out: dict[str, list[str]] = {}
    path: list[str] = []
    key = "(đầu tài liệu)"
    for line in markdown.splitlines():
        m = _HEADING.match(line)
        if m:
            level = len(m.group(1))
            path = path[: level - 1] + [m.group(2).strip()]
            key = " > ".join(path)
            out.setdefault(key, [])
            continue
        if line.strip() and not line.strip().startswith("<!--"):
            out.setdefault(key, []).append(" ".join(line.split()))
    return {k: "\n".join(v) for k, v in out.items()}


def diff(base_md: str, new_md: str, base_version: int, new_version: int) -> DocumentDiff:
    old, new = _sections(base_md), _sections(new_md)
    changes: list[DocChange] = []
    for key in list(new) + [k for k in old if k not in new]:
        before, after = old.get(key), new.get(key)
        if before == after:
            continue
        kind = "add" if before is None else "remove" if after is None else "modify"
        changes.append(DocChange(ref=f"D-{len(changes) + 1:03d}", kind=kind, heading=key,
                                 before=before or "", after=after or ""))
    if not changes and " ".join(base_md.split()) != " ".join(new_md.split()):
        raise ValueError("Tài liệu khác nhau nhưng không tìm ra đoạn đổi: kiểm tra lại cách đọc file")
    return DocumentDiff(base_version=base_version, new_version=new_version, changes=changes)


def run(inputs: dict, ctx=None) -> DocumentDiff:
    base, new, req = inputs["baseline"], inputs["documents"], inputs["requirements"]
    return diff(base.markdown, new.markdown, req.version, req.version + 1)
