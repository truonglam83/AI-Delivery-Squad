"""Truy vấn graph và trả văn bản gọn cho agent (ít token) hoặc cho người đọc trên terminal.

Agent dùng theo thứ tự: kg_search tìm node -> kg_explain xem quan hệ -> kg_read đọc đúng đoạn gốc.
Không bao giờ trả cả file: chỉ id, tên, một dòng tóm tắt và vị trí file:dòng.
"""

from __future__ import annotations

import os
from pathlib import Path

from src.kg.build import index_repo
from src.kg.store import KnowledgeStore, NodeRow

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_DB = ROOT / ".runs" / "knowledge.sqlite"
MAX_EDGES = 25


def _label(nid: str, name: str, n: int = 60) -> str:
    """'acceptance:AC-001' + 'AC-001 thuế = 750.000' -> 'acceptance:AC-001 thuế = 750.000' (không lặp id)."""
    key = nid.split(":", 1)[-1]
    if name.startswith(key):
        name = name[len(key):].strip()
    return f"{nid} ({_short(name, n)})" if name and name not in nid else nid


def _short(text: str, n: int = 120) -> str:
    text = " ".join(text.split())
    return text if len(text) <= n else text[: n - 1] + "…"


def default_project() -> str:
    """Nhãn dự án mặc định: $SQUAD_KG_PROJECT, rồi tên dự án trong $ADS_PROJECT_FILE, không có thì 'squad' (repo này)."""
    if os.getenv("SQUAD_KG_PROJECT"):
        return os.environ["SQUAD_KG_PROJECT"]
    pf = os.getenv("ADS_PROJECT_FILE")
    if pf and Path(pf).is_file():
        import yaml

        from src.kg.sync import project_key

        try:
            key = project_key({"project": yaml.safe_load(Path(pf).read_text(encoding="utf-8")) or {}})
        except Exception:  # file dự án hỏng thì preflight báo, ở đây dùng mặc định
            key = None
        if key:
            return key
    return "squad"


class KnowledgeGraph:
    def __init__(self, db: Path | str | None = None, project: str | None = None):
        self.store = KnowledgeStore(db or os.getenv("SQUAD_KG_DB") or DEFAULT_DB)
        self.project = project or default_project()

    def ensure_built(self, root: Path | str = ROOT) -> None:
        """Lần đầu chưa có gì thì tự index repo (chỉ parse, không gọi LLM, vài giây)."""
        if not self.store.origins(self.project, "file:"):
            index_repo(self.store, self.project, root)

    def _line(self, n: NodeRow) -> str:
        s = f"- {n.id} [{n.kind}] {_short(n.name, 80)}"
        if n.summary and n.summary != n.name:
            s += f" — {_short(n.summary)}"
        return s + (f" ({n.where})" if n.where else "")

    def search(self, query: str, kind: str = "", limit: int = 8) -> str:
        hits = self.store.search(self.project, query, kind, limit)
        if not hits:
            return f"Không tìm thấy '{query}'. Thử từ khoá khác hoặc bỏ bộ lọc kind."
        return "\n".join(self._line(n) for n in hits)

    def _missing(self, ref: str) -> str:
        return f"Không có node '{ref}'. Dùng kg_search để tìm id."

    def explain(self, ref: str) -> str:
        node = self.store.resolve(self.project, ref)
        if not node:
            return self._missing(ref)
        out, inc = self.store.edges(self.project, node.id)
        names = self.store.names(self.project, {e.dst for e in out} | {e.src for e in inc})

        def label(nid: str) -> str:
            return _label(nid, names.get(nid, ("", ""))[1])

        lines = [self._line(node), f"Quan hệ ({len(out)} ra, {len(inc)} vào):"]
        for e in out[:MAX_EDGES]:
            lines.append(f"  --{e.rel}--> {label(e.dst)}" + (" [INFERRED]" if e.confidence == "INFERRED" else ""))
        for e in inc[:MAX_EDGES]:
            lines.append(f"  <--{e.rel}-- {label(e.src)}" + (" [INFERRED]" if e.confidence == "INFERRED" else ""))
        if len(out) > MAX_EDGES or len(inc) > MAX_EDGES:
            lines.append(f"  … còn nữa, dùng kg_search với kind để lọc")
        return "\n".join(lines)

    def read(self, ref: str, max_chars: int = 4000) -> str:
        """Đọc đúng đoạn gốc của node (section markdown, hàm, artifact), không phải cả file."""
        node = self.store.resolve(self.project, ref)
        if not node:
            return self._missing(ref)
        body = node.body or node.summary
        if not body and node.source and node.line_start and (ROOT / node.source).is_file():
            lines = (ROOT / node.source).read_text(encoding="utf-8").splitlines()
            body = "\n".join(lines[node.line_start - 1:min(node.line_end, node.line_start + 80)])
        if len(body) > max_chars:
            body = body[:max_chars] + f"\n… (cắt, xem tiếp tại {node.where})"
        return f"{node.id} ({node.where})\n{body}"

    def path(self, a: str, b: str) -> str:
        na, nb = self.store.resolve(self.project, a), self.store.resolve(self.project, b)
        if not na or not nb:
            return self._missing(a if not na else b)
        hops = self.store.path(self.project, na.id, nb.id)
        if hops is None:
            return f"Không có đường nối {na.id} và {nb.id} trong 6 bước."
        if not hops:
            return na.id
        lines = [f"{len(hops)} bước từ {na.id} tới {nb.id}:"]
        lines += [f"  {s} --{r}--> {d}" for s, r, d in hops]
        return "\n".join(lines)

    def impact(self, ref: str, depth: int = 3) -> str:
        node = self.store.resolve(self.project, ref)
        if not node:
            return self._missing(ref)
        rows = self.store.impact(self.project, node.id, depth)
        if not rows:
            return f"Không có gì phụ thuộc vào {node.id}."
        names = self.store.names(self.project, {r[1] for r in rows})
        by_kind: dict[str, list[str]] = {}
        for d, nid, rel, via in rows:
            kind, name = names.get(nid, (nid.split(":")[0], ""))
            label = _label(nid, name, 50)
            by_kind.setdefault(kind, []).append(f"{label} ({rel}{'' if via == node.id else ' qua ' + via}, bậc {d})")
        lines = [f"Nếu đổi {node.id}, {len(rows)} node có thể bị ảnh hưởng:"]
        for kind, items in sorted(by_kind.items(), key=lambda kv: -len(kv[1])):
            lines.append(f"{kind} ({len(items)}):")
            lines += [f"  - {i}" for i in items[:15]]
            if len(items) > 15:
                lines.append(f"  … và {len(items) - 15} node nữa")
        return "\n".join(lines)

    def overview(self) -> str:
        st = self.store.stats(self.project)
        hubs = self.store.hubs(self.project, 10)
        lines = [f"Dự án {self.project}: {st['nodes']} node, {st['edges']} cạnh, {st['sources']} nguồn, index lúc {st['indexed_at']}",
                 "Loại node: " + ", ".join(f"{k} {v}" for k, v in st["kinds"].items()),
                 "Loại cạnh: " + ", ".join(f"{k} {v}" for k, v in st["rels"].items()),
                 "Node trung tâm (nhiều quan hệ nhất):"]
        lines += [f"  - {nid} ({n})" for nid, n in hubs]
        return "\n".join(lines)
