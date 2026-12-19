"""Lưu knowledge graph vào SQLite và truy vấn.

Bảng:
- kg_nodes   (project, id) -> kind, name, summary, body, source, dòng
- kg_edges   (project, src, dst, rel) -> confidence
- kg_sources (project, origin) -> sha: mỗi nguồn (file, run) đã index với bản nào, để chạy lại chỉ nguồn đổi
- kg_fts     FTS5 trên name/summary/body đã bỏ dấu tiếng Việt, tìm theo từ khoá xếp hạng bm25

Mỗi dòng có cột project (nhãn dự án; repo squad này dùng nhãn "squad"). SQLite cùng kiểu với engine (.runs/engine.sqlite),
không cần dựng thêm server. Khi cần chia sẻ nhiều máy, đổi sang Postgres giữ nguyên bảng.
"""

from __future__ import annotations

import sqlite3
import unicodedata
from collections import deque
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from src.kg.extract import Extract

SCHEMA = """
CREATE TABLE IF NOT EXISTS kg_nodes (
    project TEXT NOT NULL, id TEXT NOT NULL, kind TEXT NOT NULL, name TEXT NOT NULL,
    summary TEXT DEFAULT '', body TEXT DEFAULT '', source TEXT DEFAULT '',
    line_start INTEGER DEFAULT 0, line_end INTEGER DEFAULT 0, origin TEXT NOT NULL,
    PRIMARY KEY (project, id));
CREATE TABLE IF NOT EXISTS kg_edges (
    project TEXT NOT NULL, src TEXT NOT NULL, dst TEXT NOT NULL, rel TEXT NOT NULL,
    confidence TEXT NOT NULL, origin TEXT NOT NULL,
    PRIMARY KEY (project, src, dst, rel));
CREATE INDEX IF NOT EXISTS kg_edges_dst ON kg_edges (project, dst);
CREATE INDEX IF NOT EXISTS kg_nodes_origin ON kg_nodes (project, origin);
CREATE INDEX IF NOT EXISTS kg_edges_origin ON kg_edges (project, origin);
CREATE TABLE IF NOT EXISTS kg_sources (
    project TEXT NOT NULL, origin TEXT NOT NULL, sha TEXT NOT NULL, indexed_at TEXT NOT NULL,
    PRIMARY KEY (project, origin));
CREATE VIRTUAL TABLE IF NOT EXISTS kg_fts USING fts5(
    name, summary, body, project UNINDEXED, id UNINDEXED, tokenize='unicode61');
"""


def fold(text: str) -> str:
    """Bỏ dấu tiếng Việt và viết thường, để 'quyết định' và 'quyet dinh' tìm ra nhau."""
    text = unicodedata.normalize("NFD", text.replace("đ", "d").replace("Đ", "D"))
    return "".join(c for c in text if unicodedata.category(c) != "Mn").lower()


@dataclass
class NodeRow:
    id: str
    kind: str
    name: str
    summary: str
    body: str
    source: str
    line_start: int
    line_end: int

    @property
    def where(self) -> str:
        if self.line_start and not self.source.startswith("run:"):
            return f"{self.source}:{self.line_start}" + (f"-{self.line_end}" if self.line_end > self.line_start else "")
        return self.source


@dataclass
class EdgeRow:
    src: str
    dst: str
    rel: str
    confidence: str


_COLS = "id, kind, name, summary, body, source, line_start, line_end"
# Loại node "văn bản thô": xếp sau node có cấu trúc khi điểm tìm kiếm gần nhau
LOW_KINDS = ("section", "doc", "input_doc", "code", "function", "class")
_LOW_Q = ",".join("?" * len(LOW_KINDS))
# Từ hỏi và hư từ tiếng Việt (đã bỏ dấu), bỏ khỏi truy vấn để không bắt mọi node phải chứa "nào", "được"...
STOPWORDS = set("""nao duoc dung la cua cho voi va co khong the gi nhu trong nhung cac mot de khi thi o tu ra vao ai
sao bao nhieu theo nay do day kia hay hoac neu phai can da dang se bi boi tai ve den len xuong rang thuoc moi
what which who how is are the a an of to in for and or with does do""".split())


class KnowledgeStore:
    def __init__(self, db: Path | str):
        if str(db) != ":memory:":
            Path(db).parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(str(db), check_same_thread=False)
        self.conn.executescript(SCHEMA)

    # ------------------------------------------------------------ ghi
    def source_sha(self, project: str, origin: str) -> str | None:
        row = self.conn.execute("SELECT sha FROM kg_sources WHERE project=? AND origin=?", (project, origin)).fetchone()
        return row[0] if row else None

    def origins(self, project: str, prefix: str = "") -> list[str]:
        return [r[0] for r in self.conn.execute(
            "SELECT origin FROM kg_sources WHERE project=? AND origin LIKE ?", (project, prefix + "%"))]

    def remove_origin(self, project: str, origin: str) -> None:
        c = self.conn
        ids = [r[0] for r in c.execute("SELECT id FROM kg_nodes WHERE project=? AND origin=?", (project, origin))]
        c.executemany("DELETE FROM kg_fts WHERE project=? AND id=?", [(project, i) for i in ids])
        c.execute("DELETE FROM kg_nodes WHERE project=? AND origin=?", (project, origin))
        c.execute("DELETE FROM kg_edges WHERE project=? AND origin=?", (project, origin))
        c.execute("DELETE FROM kg_sources WHERE project=? AND origin=?", (project, origin))

    def replace_origin(self, project: str, origin: str, sha: str, ex: Extract) -> None:
        """Xoá mọi thứ nguồn này sinh ra lần trước rồi ghi bản mới, trong một transaction."""
        c = self.conn
        with c:
            self.remove_origin(project, origin)
            for n in ex.nodes:
                c.execute("DELETE FROM kg_fts WHERE project=? AND id=?", (project, n.id))
                c.execute(f"INSERT OR REPLACE INTO kg_nodes ({_COLS}, project, origin) VALUES (?,?,?,?,?,?,?,?,?,?)",
                          (n.id, n.kind, n.name, n.summary, n.body, n.source, n.line_start, n.line_end, project, origin))
                c.execute("INSERT INTO kg_fts (name, summary, body, project, id) VALUES (?,?,?,?,?)",
                          (fold(f"{n.name} {n.id}"), fold(n.summary), fold(n.body), project, n.id))
            c.executemany("INSERT OR REPLACE INTO kg_edges VALUES (?,?,?,?,?,?)",
                          [(project, e.src, e.dst, e.rel, e.confidence, origin) for e in ex.edges])
            c.execute("INSERT OR REPLACE INTO kg_sources VALUES (?,?,?,?)",
                      (project, origin, sha, datetime.now(timezone.utc).isoformat(timespec="seconds")))

    def clear(self, project: str) -> None:
        with self.conn as c:
            for t in ("kg_nodes", "kg_edges", "kg_sources", "kg_fts"):
                c.execute(f"DELETE FROM {t} WHERE project=?", (project,))

    # ------------------------------------------------------------ đọc
    def projects(self) -> list[str]:
        return [r[0] for r in self.conn.execute("SELECT DISTINCT project FROM kg_sources ORDER BY project")]

    def get(self, project: str, node_id: str) -> NodeRow | None:
        row = self.conn.execute(f"SELECT {_COLS} FROM kg_nodes WHERE project=? AND id=?", (project, node_id)).fetchone()
        return NodeRow(*row) if row else None

    def resolve(self, project: str, ref: str) -> NodeRow | None:
        """Nhận id, tên, hoặc từ khoá; trả node khớp nhất."""
        ref = ref.strip()
        node = self.get(project, ref)
        if node:
            return node
        row = self.conn.execute(
            f"SELECT {_COLS} FROM kg_nodes WHERE project=? AND (lower(name)=lower(?) OR id LIKE ?) "
            "ORDER BY CASE kind WHEN 'section' THEN 1 ELSE 0 END, length(id) LIMIT 1",
            (project, ref, f"%:{ref}")).fetchone()
        if row:
            return NodeRow(*row)
        hits = self.search(project, ref, limit=1)
        return hits[0] if hits else None

    def search(self, project: str, query: str, kind: str = "", limit: int = 8) -> list[NodeRow]:
        """Tìm theo từ khoá. Thứ tự: thực thể trùng tên đúng một từ trong câu (vd `TaskPlan`, `reviewer`),
        rồi node có đủ mọi từ, rồi node có một phần số từ. Node có cấu trúc (skill, task, REQ...) xếp trên
        đoạn văn và code khi điểm gần nhau."""
        words = [t for t in "".join(c if c.isalnum() or c in "_.-" else " " for c in fold(query)).split()]
        terms = [t.strip(".-") for t in words if len(t.strip(".-")) > 1 and t not in STOPWORDS]
        if not terms:
            return []
        found: dict[str, NodeRow] = {}
        for t in terms:  # thực thể trùng tên
            sql = (f"SELECT {_COLS} FROM kg_nodes WHERE project=? AND kind NOT IN ({_LOW_Q}) "
                   "AND (lower(substr(id, instr(id, ':') + 1))=? OR lower(name)=?)")
            args: list = [project, *LOW_KINDS, t, t]
            if kind:
                sql += " AND kind=?"
                args.append(kind)
            for r in self.conn.execute(sql + " LIMIT 3", args):
                found.setdefault(r[0], NodeRow(*r))
        fts_terms = [w for t in terms for w in t.replace(".", " ").replace("-", " ").replace("_", " ").split() if len(w) > 1]
        for joiner in (" AND ", " OR "):
            if len(found) >= limit:
                break
            match = joiner.join(f'"{t}"*' for t in dict.fromkeys(fts_terms))
            sql = (f"SELECT n.{_COLS.replace(', ', ', n.')}, bm25(kg_fts, 10.0, 3.0, 1.0) FROM kg_fts f JOIN kg_nodes n "
                   "ON n.project=f.project AND n.id=f.id WHERE kg_fts MATCH ? AND f.project=?")
            args = [match, project]
            if kind:
                sql += " AND n.kind=?"
                args.append(kind)
            sql += " ORDER BY bm25(kg_fts, 10.0, 3.0, 1.0) LIMIT ?"
            args.append(limit * 4)
            rows = self.conn.execute(sql, args).fetchall()
            # bm25 âm, càng nhỏ càng khớp; node có cấu trúc được nhân 1,5 để lên trên đoạn văn cùng điểm
            rows.sort(key=lambda r: r[-1] * (1.0 if r[1] in LOW_KINDS else 1.5))
            for r in rows:
                found.setdefault(r[0], NodeRow(*r[:-1]))
        return list(found.values())[:limit]

    def edges(self, project: str, node_id: str) -> tuple[list[EdgeRow], list[EdgeRow]]:
        out = [EdgeRow(*r) for r in self.conn.execute(
            "SELECT src, dst, rel, confidence FROM kg_edges WHERE project=? AND src=? ORDER BY rel, dst", (project, node_id))]
        inc = [EdgeRow(*r) for r in self.conn.execute(
            "SELECT src, dst, rel, confidence FROM kg_edges WHERE project=? AND dst=? ORDER BY rel, src", (project, node_id))]
        return out, inc

    def names(self, project: str, ids: set[str]) -> dict[str, tuple[str, str]]:
        """id -> (kind, name) cho một nhóm id (id không có node thì bỏ qua)."""
        res: dict[str, tuple[str, str]] = {}
        ids_l = list(ids)
        for i in range(0, len(ids_l), 500):
            chunk = ids_l[i:i + 500]
            q = ",".join("?" * len(chunk))
            for nid, kind, name in self.conn.execute(
                    f"SELECT id, kind, name FROM kg_nodes WHERE project=? AND id IN ({q})", [project, *chunk]):
                res[nid] = (kind, name)
        return res

    def path(self, project: str, a: str, b: str, max_hops: int = 6) -> list[tuple[str, str, str]] | None:
        """Đường ngắn nhất (bỏ qua chiều cạnh) giữa hai node: [(từ, rel, tới)...] theo chiều gốc của cạnh."""
        if a == b:
            return []
        prev: dict[str, tuple[str, EdgeRow]] = {}
        seen, q = {a}, deque([(a, 0)])
        while q:
            cur, d = q.popleft()
            if d >= max_hops:
                continue
            out, inc = self.edges(project, cur)
            for e in out + inc:
                nxt = e.dst if e.src == cur else e.src
                if nxt in seen:
                    continue
                seen.add(nxt)
                prev[nxt] = (cur, e)
                if nxt == b:
                    hops = []
                    while nxt != a:
                        p, edge = prev[nxt]
                        hops.append((edge.src, edge.rel, edge.dst))
                        nxt = p
                    return hops[::-1]
                q.append((nxt, d + 1))
        return None

    # Cạnh "cha chứa con": khi cha đổi thì con bị ảnh hưởng (story -> AC, doc -> section)
    DOWNWARD = ("has", "contains", "defines")
    NO_SPREAD = ("mentions", "has_skill", "can_use", "run_by", "next", "part_of", "documented_in", "tracked_in")

    def impact(self, project: str, node_id: str, depth: int = 3) -> list[tuple[int, str, str, str]]:
        """Những gì bị ảnh hưởng nếu node này đổi: ai trỏ vào nó (implements, depends_on, covers, mentions...)
        và con nó chứa. Trả [(độ sâu, id, rel, qua node)]."""
        res: list[tuple[int, str, str, str]] = []
        seen, q = {node_id}, deque([(node_id, 0)])
        while q:
            cur, d = q.popleft()
            if d >= depth:
                continue
            out, inc = self.edges(project, cur)
            cand = [(e.src, e.rel) for e in inc if e.rel not in self.DOWNWARD]
            cand += [(e.dst, e.rel) for e in out if e.rel in self.DOWNWARD]
            for nid, rel in cand:
                if nid in seen:
                    continue
                seen.add(nid)
                res.append((d + 1, nid, rel, cur))
                # Cạnh yếu: ghi nhận nhưng không lan tiếp (đổi contract không có nghĩa mọi bước của agent đó đều đổi)
                if rel not in self.NO_SPREAD:
                    q.append((nid, d + 1))
        return res

    def stats(self, project: str) -> dict:
        c = self.conn
        kinds = dict(c.execute("SELECT kind, count(*) FROM kg_nodes WHERE project=? GROUP BY kind ORDER BY 2 DESC", (project,)))
        rels = dict(c.execute("SELECT rel, count(*) FROM kg_edges WHERE project=? GROUP BY rel ORDER BY 2 DESC", (project,)))
        n_src = c.execute("SELECT count(*) FROM kg_sources WHERE project=?", (project,)).fetchone()[0]
        last = c.execute("SELECT max(indexed_at) FROM kg_sources WHERE project=?", (project,)).fetchone()[0]
        return {"nodes": sum(kinds.values()), "edges": sum(rels.values()), "sources": n_src,
                "indexed_at": last, "kinds": kinds, "rels": rels}

    def hubs(self, project: str, limit: int = 10) -> list[tuple[str, int]]:
        """Node nhiều cạnh nhất (bỏ qua cạnh contains), giống 'god nodes' của graphify."""
        return self.conn.execute(
            "SELECT id, count(*) FROM (SELECT src AS id FROM kg_edges WHERE project=? AND rel NOT IN ('contains','defines') "
            "UNION ALL SELECT dst FROM kg_edges WHERE project=? AND rel NOT IN ('contains','defines')) "
            "GROUP BY id ORDER BY 2 DESC LIMIT ?", (project, project, limit)).fetchall()

    def all(self, project: str, kinds: set[str] | None = None) -> tuple[list[NodeRow], list[EdgeRow]]:
        nodes = [NodeRow(*r) for r in self.conn.execute(f"SELECT {_COLS} FROM kg_nodes WHERE project=?", (project,))]
        if kinds:
            nodes = [n for n in nodes if n.kind in kinds]
        ids = {n.id for n in nodes}
        edges = [EdgeRow(*r) for r in self.conn.execute(
            "SELECT src, dst, rel, confidence FROM kg_edges WHERE project=?", (project,)) if r[0] in ids and r[1] in ids]
        return nodes, edges
