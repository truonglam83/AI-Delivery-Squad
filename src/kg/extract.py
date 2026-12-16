"""Trích node và cạnh từ từng nguồn: markdown, yaml registry, code Python, artifact của engine.

Mọi hàm ở đây là hàm thuần, không gọi LLM, không đụng DB: nhận nội dung, trả `Extract`.
Mỗi node trỏ về đúng file và dòng gốc để agent chỉ đọc đoạn cần thiết.

Độ tin cậy của cạnh (giống graphify):
- EXTRACTED: ghi rõ trong nguồn (link markdown, `rules: [...]` trong skill.yaml, `depends_on` của task).
- INFERRED: suy ra (tên skill/contract/ID xuất hiện trong đoạn văn).
"""

from __future__ import annotations

import ast
import json
import re
from dataclasses import dataclass, field
from pathlib import PurePosixPath

import yaml

EXTRACTED, INFERRED = "EXTRACTED", "INFERRED"

# ID của artifact engine sinh ra (src/contracts/artifacts.py) -> kind của node
ARTIFACT_IDS = {
    "REQ": "requirement", "US": "story", "AC": "acceptance", "BR": "business_rule", "RISK": "risk",
    "TASK": "task", "TC": "test_case", "BUG": "bug",
}
ARTIFACT_RE = re.compile(r"\b(REQ|US|AC|BR|TASK|TC|BUG)-\d{3}\b|\bRISK-\d{2}\b")


@dataclass
class Node:
    id: str
    kind: str
    name: str
    summary: str = ""
    body: str = ""
    source: str = ""        # file (đường dẫn tương đối) hoặc run:<id>
    line_start: int = 0
    line_end: int = 0


@dataclass
class Edge:
    src: str
    dst: str
    rel: str
    confidence: str = EXTRACTED


@dataclass
class Extract:
    nodes: list[Node] = field(default_factory=list)
    edges: list[Edge] = field(default_factory=list)

    def node(self, *a, **kw) -> Node:
        n = Node(*a, **kw)
        self.nodes.append(n)
        return n

    def edge(self, src: str, dst: str, rel: str, confidence: str = EXTRACTED) -> None:
        if src and dst and src != dst:
            self.edges.append(Edge(src, dst, rel, confidence))

    def extend(self, other: "Extract") -> "Extract":
        self.nodes += other.nodes
        self.edges += other.edges
        return self


def artifact_node_id(artifact_id: str) -> str:
    return f"{ARTIFACT_IDS[artifact_id.split('-')[0]]}:{artifact_id}"


def first_line(text: str, limit: int = 200) -> str:
    for line in text.splitlines():
        s = line.strip().strip("#>*-|` ").strip()
        if s and not s.startswith("```"):
            return s[:limit]
    return ""


# ---------------------------------------------------------------- từ vựng: tên thực thể đã biết trong repo
@dataclass
class Vocabulary:
    """Tên thực thể có thể xuất hiện trong văn bản, để nối cạnh `mentions` (INFERRED).

    Chỉ dùng tên đủ đặc trưng (skill có gạch nối, tool có dấu chấm, contract CamelCase, rule có gạch dưới).
    Tên ngắn như agent `dev` chỉ nhận khi nằm trong backtick.
    """
    terms: dict[str, str] = field(default_factory=dict)        # chuỗi -> node id, so khớp nguyên từ
    backticked: dict[str, str] = field(default_factory=dict)   # chỉ khớp khi viết `chuỗi`
    files: set[str] = field(default_factory=set)               # đường dẫn file trong repo

    def key(self) -> str:
        return json.dumps([sorted(self.terms.items()), sorted(self.backticked.items()), sorted(self.files)])

    def mentions(self, text: str) -> list[str]:
        found: list[str] = []
        for m in re.finditer(r"[A-Za-z][\w.-]*[\w]", text):
            nid = self.terms.get(m.group(0))
            if nid:
                found.append(nid)
        for m in re.finditer(r"`([^`\n]{1,80})`", text):
            tok = m.group(1).strip()
            nid = self.backticked.get(tok) or self.terms.get(tok)
            if nid:
                found.append(nid)
            elif tok.rstrip("/") in self.files:
                found.append(file_node_id(tok.rstrip("/")))
        for m in ARTIFACT_RE.finditer(text):
            found.append(artifact_node_id(m.group(0)))
        return list(dict.fromkeys(found))


def file_node_id(path: str) -> str:
    return ("code:" if path.endswith(".py") else "doc:") + path


# ---------------------------------------------------------------- markdown
_HEADING = re.compile(r"^(#{1,4})\s+(.+?)\s*#*\s*$")
_LINK = re.compile(r"\[([^\]]*)\]\(([^)\s]+)\)")


def _resolve(base: str, target: str) -> str:
    """Đường dẫn link tương đối trong markdown -> đường dẫn từ gốc repo."""
    target = target.split("#")[0]
    parts: list[str] = []
    for p in (PurePosixPath(base).parent / target).parts:
        if p == "..":
            if parts:
                parts.pop()
        elif p not in (".", ""):
            parts.append(p)
    return "/".join(parts)


def extract_markdown(path: str, text: str, vocab: Vocabulary | None = None, doc_kind: str = "doc") -> Extract:
    """Một node doc cho cả file, một node section cho mỗi heading (tới ####), kèm đoạn văn và dòng gốc."""
    vocab = vocab or Vocabulary()
    out = Extract()
    lines = text.splitlines()
    doc_id = f"doc:{path}"
    title = next((m.group(2) for m in map(_HEADING.match, lines) if m), PurePosixPath(path).name)
    out.node(doc_id, doc_kind, title, first_line(text), "", path, 1, len(lines))

    heads: list[tuple[int, int, str]] = []  # (dòng 0-based, level, tiêu đề)
    in_code = False
    for i, line in enumerate(lines):
        if line.lstrip().startswith("```"):
            in_code = not in_code
        m = None if in_code else _HEADING.match(line)
        if m:
            heads.append((i, len(m.group(1)), m.group(2).strip()))

    stack: list[tuple[int, str]] = []  # (level, id) để biết section cha
    sections: list[tuple[str, int, int]] = [(doc_id, 0, heads[0][0] if heads else len(lines))]
    for k, (i, level, head) in enumerate(heads):
        end = heads[k + 1][0] if k + 1 < len(heads) else len(lines)
        sid = f"sec:{path}#L{i + 1}"
        body = "\n".join(lines[i:end]).strip()
        out.node(sid, "section", head, first_line("\n".join(lines[i + 1:end])), body, path, i + 1, end)
        while stack and stack[-1][0] >= level:
            stack.pop()
        out.edge(stack[-1][1] if stack else doc_id, sid, "contains")
        stack.append((level, sid))
        sections.append((sid, i, end))

    for sid, start, end in sections:
        chunk = "\n".join(lines[start:end])
        for _, target in _LINK.findall(chunk):
            if re.match(r"^[a-z]+:", target) or target.startswith("#"):
                continue
            resolved = _resolve(path, target)
            if resolved:
                out.edge(sid, file_node_id(resolved), "links_to")
        for nid in vocab.mentions(chunk):
            if nid != doc_id:
                out.edge(sid, nid, "mentions", INFERRED)
    return out


# ---------------------------------------------------------------- yaml registry (agents, skills, workflows, tools)
def extract_agent(path: str, text: str) -> Extract:
    d = yaml.safe_load(text) or {}
    out = Extract()
    aid = f"agent:{d.get('id', PurePosixPath(path).stem)}"
    out.node(aid, "agent", d.get("name", aid), d.get("persona", ""), text.strip(), path, 1, len(text.splitlines()))
    for s in d.get("skills") or []:
        out.edge(aid, f"skill:{s}", "has_skill")
    for t in d.get("tools_allowed") or []:
        out.edge(aid, f"tool:{t}", "can_use")
    return out


def extract_skill(path: str, text: str) -> Extract:
    d = yaml.safe_load(text) or {}
    out = Extract()
    sid = f"skill:{d.get('id', PurePosixPath(path).parent.name)}"
    out.node(sid, "skill", d.get("name", sid), d.get("description", ""), text.strip(), path, 1, len(text.splitlines()))
    for r in d.get("rules") or []:
        out.edge(sid, f"rule:{r}", "follows_rule")
    for k in d.get("knowledge") or []:
        out.edge(sid, f"knowledge:{k}", "uses_knowledge")
    for t in d.get("tools") or []:
        out.edge(sid, f"tool:{t}", "uses_tool")
    for i in d.get("inputs") or []:
        if isinstance(i, dict) and i.get("contract"):
            out.edge(sid, f"contract:{i['contract']}", "consumes")
    o = d.get("output") or {}
    if isinstance(o, dict) and o.get("contract"):
        out.edge(sid, f"contract:{o['contract']}", "produces")
    out.edge(sid, f"doc:{PurePosixPath(path).parent}/SKILL.md", "documented_in")
    return out


def extract_workflow(path: str, text: str) -> Extract:
    d = yaml.safe_load(text) or {}
    out = Extract()
    if not isinstance(d, dict) or "nodes" not in d:
        return out
    wid = f"workflow:{d.get('id', PurePosixPath(path).stem)}"
    out.node(wid, "workflow", d.get("id", wid), d.get("description", ""), "", path, 1, len(text.splitlines()))
    lines = text.splitlines()
    for n in d.get("nodes") or []:
        if not isinstance(n, dict) or "id" not in n:
            continue
        line = next((i + 1 for i, l in enumerate(lines) if re.match(rf"\s*-\s*id:\s*{re.escape(str(n['id']))}\s*$", l)), 0)
        step = f"step:{d.get('id')}/{n['id']}"
        out.node(step, "step", f"{d.get('id')}/{n['id']}", f"{n.get('type', '')} {n.get('skill', '')}".strip(),
                 yaml.safe_dump(n, allow_unicode=True, sort_keys=False).strip(), path, line, line)
        out.edge(wid, step, "contains")
        if n.get("skill"):
            out.edge(step, f"skill:{n['skill']}", "runs")
        if n.get("agent"):
            out.edge(step, f"agent:{n['agent']}", "run_by")
        for nxt in _next_ids(n.get("next")):
            out.edge(step, f"step:{d.get('id')}/{nxt}", "next")
    return out


def _next_ids(v) -> list[str]:
    if isinstance(v, str):
        return [v]
    if isinstance(v, dict):
        return [x for x in v.values() if isinstance(x, str)]
    if isinstance(v, list):
        return [x for x in v if isinstance(x, str)]
    return []


def extract_tools(path: str, text: str) -> Extract:
    out = Extract()
    lines = text.splitlines()
    for t in (yaml.safe_load(text) or {}).get("tools") or []:
        line = next((i + 1 for i, l in enumerate(lines) if f"id: {t['id']}," in l or f"id: {t['id']}}}" in l), 0)
        out.node(f"tool:{t['id']}", "tool", t["id"], t.get("description", ""), f"effect: {t.get('effect')}", path, line, line)
    return out


def extract_contracts(path: str, text: str) -> Extract:
    """Các class Contract trong src/contracts/artifacts.py thành node contract."""
    out = Extract()
    for n in ast.parse(text).body:
        if isinstance(n, ast.ClassDef) and any(getattr(b, "id", "") in ("Contract", "BaseModel") for b in n.bases):
            out.node(f"contract:{n.name}", "contract", n.name, first_line(ast.get_docstring(n) or ""),
                     "\n".join(text.splitlines()[n.lineno - 1:n.end_lineno]), path, n.lineno, n.end_lineno or n.lineno)
            out.edge(f"contract:{n.name}", f"code:{path}", "defined_in")
    return out


# ---------------------------------------------------------------- code Python
def extract_python(path: str, text: str, known_modules: dict[str, str] | None = None) -> Extract:
    """Module, class và hàm top-level, kèm import nội bộ. known_modules: 'src.kg.store' -> 'src/kg/store.py'."""
    out = Extract()
    known_modules = known_modules or {}
    mid = f"code:{path}"
    try:
        tree = ast.parse(text)
    except SyntaxError:
        out.node(mid, "code", path, "", "", path, 1, len(text.splitlines()))
        return out
    out.node(mid, "code", path, first_line(ast.get_docstring(tree) or ""), "", path, 1, len(text.splitlines()))
    lines = text.splitlines()
    for n in tree.body:
        if isinstance(n, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)) and not n.name.startswith("_"):
            sid = f"symbol:{path}::{n.name}"
            kind = "class" if isinstance(n, ast.ClassDef) else "function"
            out.node(sid, kind, n.name, first_line(ast.get_docstring(n) or ""),
                     "\n".join(lines[n.lineno - 1:n.end_lineno]), path, n.lineno, n.end_lineno or n.lineno)
            out.edge(mid, sid, "defines")
        elif isinstance(n, (ast.Import, ast.ImportFrom)):
            names = [a.name for a in n.names] if isinstance(n, ast.Import) else [n.module or ""]
            if isinstance(n, ast.ImportFrom) and n.module:
                names += [f"{n.module}.{a.name}" for a in n.names]
            for name in names:
                target = known_modules.get(name)
                if target and target != path:
                    out.edge(mid, f"code:{target}", "imports")
    return out


# ---------------------------------------------------------------- artifact engine sinh ra (REQ, US, AC, TASK, TC, BUG...)
_LINK_FIELDS = {
    "requirement_ids": "refines", "story_ids": "implements", "ac_ids": "covers", "depends_on": "depends_on",
    "case_id": "found_by", "target_id": "challenges", "target": "challenges", "objection_ref": "rebuts",
}
_NAME_FIELDS = ("title", "statement", "i_want", "name", "then", "description", "claim", "issue")


def _artifact_name(d: dict) -> str:
    for f in _NAME_FIELDS:
        if isinstance(d.get(f), str) and d[f].strip():
            return d[f].strip()[:160]
    return d.get("id", "")


def extract_artifacts(origin: str, data: dict, project_label: str = "") -> Extract:
    """Duyệt JSON state của một run (tên state -> contract) và lấy mọi phần tử có ID chuẩn.

    Không phụ thuộc tên contract: phần tử nào có `id` dạng REQ-001, US-001... thành node; các field
    `requirement_ids`, `story_ids`, `ac_ids`, `depends_on`, `case_id`, `target`... thành cạnh. Phần tử
    lồng (AC trong story) nối bằng cạnh `has`. TechSpec (component, API, bảng) và IssueSet, AssignmentPlan
    xử lý riêng vì không có ID chuẩn.
    """
    out = Extract()

    def walk(obj, parent: str | None, state: str, path: str) -> None:
        if isinstance(obj, list):
            for i, x in enumerate(obj):
                walk(x, parent, state, f"{path}[{i}]")
            return
        if not isinstance(obj, dict):
            return
        me = parent
        aid = obj.get("id")
        if isinstance(aid, str) and ARTIFACT_RE.fullmatch(aid):
            me = artifact_node_id(aid)
            flat = {k: v for k, v in obj.items() if not (isinstance(v, list) and v and isinstance(v[0], dict))}
            body = json.dumps(flat, ensure_ascii=False)
            summary = ""
            if obj.get("as_a"):
                summary = f"Là {obj['as_a']}, tôi muốn {obj.get('i_want', '')} để {obj.get('so_that', '')}"
            elif obj.get("given"):
                summary = f"Given {obj['given']} / When {obj.get('when', '')} / Then {obj.get('then', '')}"
            else:
                summary = (obj.get("description") or obj.get("statement") or obj.get("expected") or "")[:240]
            out.node(me, ARTIFACT_IDS[aid.split("-")[0]], f"{aid} {_artifact_name(obj)}", summary, body,
                     f"{origin}#{state}{path}")
            if parent and parent != me:
                out.edge(parent, me, "has")
            if project_label:
                out.edge(me, f"project:{project_label}", "part_of")
        elif isinstance(obj.get("method"), str) and isinstance(obj.get("path"), str):
            me = f"api:{obj['method'].upper()} {obj['path']}"
            out.node(me, "api", me[4:], obj.get("summary", ""), json.dumps(obj, ensure_ascii=False), f"{origin}#{state}{path}")
        elif isinstance(obj.get("name"), str) and isinstance(obj.get("columns"), list):
            me = f"entity:{obj['name']}"
            cols = ", ".join(f"{c.get('name')} {c.get('type', '')}".strip() for c in obj["columns"] if isinstance(c, dict))
            out.node(me, "entity", obj["name"], f"Bảng {obj['name']}: {cols}"[:240], json.dumps(obj, ensure_ascii=False),
                     f"{origin}#{state}{path}")
        elif isinstance(obj.get("task_id"), str) and ARTIFACT_RE.fullmatch(obj["task_id"]):
            me = artifact_node_id(obj["task_id"])  # TestSuite, BugReportSet...: phần tử con thuộc task này
        for key, rel in _LINK_FIELDS.items():
            val = obj.get(key)
            for ref in (val if isinstance(val, list) else [val]):
                if isinstance(ref, str) and ARTIFACT_RE.fullmatch(ref) and me:
                    out.edge(me, artifact_node_id(ref), rel)
        for k, v in obj.items():
            if isinstance(v, (list, dict)) and k not in _LINK_FIELDS:
                walk(v, me, state, f"{path}.{k}")

    for state, value in data.items():
        if hasattr(value, "model_dump"):
            value = value.model_dump(mode="json")
        if not isinstance(value, (dict, list)):
            continue
        walk(value, None, state, "")
        if isinstance(value, dict):
            _tech_spec(out, origin, state, value)
            _issues(out, value)
    _text_mentions(out)
    return out


def _text_mentions(out: Extract) -> None:
    """ID, đường dẫn API, tên bảng nhắc trong văn bản (vd 'POST /api/tax/calculate dùng tax_brackets') -> mentions."""
    linked = {(e.src, e.dst) for e in out.edges}
    apis = {n.name.split(" ", 1)[-1]: n.id for n in out.nodes if n.kind == "api"}
    tables = {n.name: n.id for n in out.nodes if n.kind == "entity"}
    for n in list(out.nodes):
        if n.kind in ("api", "entity", "issue", "person", "component"):
            continue
        text = n.body or n.summary
        refs = [artifact_node_id(m.group(0)) for m in ARTIFACT_RE.finditer(text)]
        refs += [nid for p, nid in apis.items() if p in text]
        refs += [nid for t, nid in tables.items() if re.search(r"\b" + re.escape(t) + r"\b", text)]
        for ref in dict.fromkeys(refs):
            if ref != n.id and (n.id, ref) not in linked and (ref, n.id) not in linked:
                out.edge(n.id, ref, "mentions", INFERRED)
                linked.add((n.id, ref))


def _tech_spec(out: Extract, origin: str, state: str, d: dict) -> None:
    if "components" not in d or "summary" not in d:
        return
    for c in d.get("components") or []:
        if isinstance(c, dict) and c.get("name"):
            out.node(f"component:{c['name']}", "component", c["name"], c.get("responsibility", ""),
                     json.dumps(c, ensure_ascii=False), f"{origin}#{state}")
    for api in d.get("api_endpoints") or []:
        m = re.match(r"\s*(GET|POST|PUT|PATCH|DELETE)\s+(\S+)", str(api), re.I)
        key = f"{m.group(1).upper()} {m.group(2)}" if m else str(api).split(" -")[0].strip()[:80]
        out.node(f"api:{key}", "api", key, str(api)[:240], str(api), f"{origin}#{state}")
    for tbl in d.get("data_model") or []:
        key = re.split(r"[\s(:]", str(tbl).strip(), maxsplit=1)[0][:60]
        if key:
            out.node(f"entity:{key}", "entity", key, str(tbl)[:240], str(tbl), f"{origin}#{state}")


def _issues(out: Extract, d: dict) -> None:
    for i in d.get("issues") or []:
        if isinstance(i, dict) and i.get("task_id") and i.get("number"):
            iid = f"issue:#{i['number']}"
            out.node(iid, "issue", f"#{i['number']}", i.get("url", ""), json.dumps(i, ensure_ascii=False), i.get("url", ""))
            out.edge(artifact_node_id(i["task_id"]), iid, "tracked_in")
    for a in d.get("assignments") or []:
        if isinstance(a, dict) and a.get("task_id"):
            for role in ("developer", "tester", "reviewer", "lead"):
                if a.get(role):
                    out.node(f"person:{a[role]}", "person", a[role], "", "", "")
                    out.edge(artifact_node_id(a["task_id"]), f"person:{a[role]}", f"owned_by_{role}")
