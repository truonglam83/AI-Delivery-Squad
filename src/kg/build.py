"""Đọc nguồn -> trích node/cạnh -> ghi DB. Chạy lại chỉ xử lý nguồn đã đổi (so sha).

Ba loại nguồn:
1. Repo (docs, rules, knowledge, skills, agents, workflows, code Python): `index_repo`.
2. Tài liệu khách (docx, xlsx, md, txt) đọc qua src/ingestor.py: `index_documents`.
3. Artifact engine sinh ra (REQ, US, AC, TASK, TC, BUG, TechSpec...): `index_artifacts`, `index_engine_runs`.
Thêm: `import_graphify` nạp graph.json của graphify nếu đội đã chạy graphify.
"""

from __future__ import annotations

import hashlib
import json
import re
import subprocess
from dataclasses import dataclass, field
from pathlib import Path

from src.kg import extract as ex
from src.kg.store import KnowledgeStore

# Thư mục không index: môi trường, output sinh ra, frontend build
SKIP_DIRS = {".git", ".runs", "venv", ".venv", "node_modules", "__pycache__", "output", "logs", "dist", ".pytest_cache"}
TEXT_EXT = {".md", ".py", ".yaml", ".yml"}
# Bỏ qua mặc định: test nhiều chuỗi mẫu, làm nhiễu kết quả tìm; agent xem test qua repo_map
DEFAULT_EXCLUDE = ("tests/",)


@dataclass
class BuildReport:
    indexed: list[str] = field(default_factory=list)
    unchanged: int = 0
    removed: list[str] = field(default_factory=list)

    def __str__(self) -> str:
        return f"index {len(self.indexed)} nguồn, giữ {self.unchanged} nguồn không đổi, xoá {len(self.removed)} nguồn"


# Tăng khi đổi cách trích (extract.py) để lần build sau index lại mọi nguồn
EXTRACTOR_VERSION = "1"


def _sha(*parts: str) -> str:
    h = hashlib.sha1(EXTRACTOR_VERSION.encode())
    for p in parts:
        h.update(p.encode("utf-8"))
    return h.hexdigest()


def list_repo_files(root: Path) -> list[str]:
    """File được git theo dõi (nếu là repo git), không thì duyệt thư mục."""
    try:
        out = subprocess.run(["git", "-C", str(root), "ls-files", "--cached", "--others", "--exclude-standard"],
                             capture_output=True, text=True, timeout=30, check=True).stdout
        files = [f for f in out.splitlines() if f]
    except (OSError, subprocess.SubprocessError):
        files = [str(p.relative_to(root)).replace("\\", "/") for p in root.rglob("*") if p.is_file()]
    return sorted(f for f in files
                  if Path(f).suffix in TEXT_EXT and not set(Path(f).parts) & SKIP_DIRS and (root / f).is_file())


def build_vocabulary(root: Path, files: list[str]) -> ex.Vocabulary:
    v = ex.Vocabulary(files=set(files) | {str(Path(f).parent) for f in files})
    for f in files:
        p = Path(f)
        if p.parts[0] == "skills" and p.name == "skill.yaml":
            v.terms[p.parent.name] = f"skill:{p.parent.name}"
        elif p.parts[0] == "agents" and p.suffix == ".yaml":
            v.backticked[p.stem] = f"agent:{p.stem}"
        elif p.parts[0] == "rules" and p.suffix == ".md":
            v.terms[p.stem] = f"rule:{p.stem}"
        elif p.parts[0] == "knowledge" and p.suffix == ".md":
            v.backticked[p.stem] = f"knowledge:{p.stem}"
        elif p.parts[0] == "workflows" and p.suffix == ".yaml":
            v.backticked[p.stem] = f"workflow:{p.stem}"
    tools = root / "config" / "tools.yaml"
    if tools.is_file():
        for t in re.findall(r"id:\s*([a-z_]+\.[a-z_]+)", tools.read_text(encoding="utf-8")):
            v.terms[t] = f"tool:{t}"
    contracts = root / "src" / "contracts" / "artifacts.py"
    if contracts.is_file():
        for name in re.findall(r"^class (\w+)\((?:Contract|BaseModel)\)", contracts.read_text(encoding="utf-8"), re.M):
            if name != "Contract":
                v.terms[name] = f"contract:{name}"
    return v


def module_map(files: list[str]) -> dict[str, str]:
    """'src.kg.store' -> 'src/kg/store.py' cho import nội bộ."""
    res: dict[str, str] = {}
    for f in files:
        if f.endswith(".py"):
            mod = f[:-3].replace("/", ".")
            if mod.endswith(".__init__"):
                mod = mod[: -len(".__init__")]
            res[mod] = f
    return res


def extract_file(rel: str, text: str, vocab: ex.Vocabulary, modules: dict[str, str]) -> ex.Extract:
    p = Path(rel)
    top = p.parts[0] if len(p.parts) > 1 else ""
    if p.suffix == ".md":
        out = ex.extract_markdown(rel, text, vocab)
        stem = p.stem
        if top == "rules":
            out.node(f"rule:{stem}", "rule", stem, ex.first_line(text), "", rel, 1, len(text.splitlines()))
            out.edge(f"rule:{stem}", f"doc:{rel}", "documented_in")
        elif top == "knowledge":
            out.node(f"knowledge:{stem}", "knowledge", stem, ex.first_line(text), "", rel, 1, len(text.splitlines()))
            out.edge(f"knowledge:{stem}", f"doc:{rel}", "documented_in")
        return out
    if p.suffix in (".yaml", ".yml"):
        try:
            if top == "agents":
                return ex.extract_agent(rel, text)
            if top == "skills" and p.name == "skill.yaml":
                return ex.extract_skill(rel, text)
            if top == "workflows":
                return ex.extract_workflow(rel, text)
            if rel == "config/tools.yaml":
                return ex.extract_tools(rel, text)
        except Exception:  # yaml hỏng thì bỏ qua file, không làm hỏng cả lần build
            return ex.Extract()
        return ex.Extract()
    if p.suffix == ".py":
        out = ex.extract_python(rel, text, modules)
        if rel == "src/contracts/artifacts.py":
            out.extend(ex.extract_contracts(rel, text))
        return out
    return ex.Extract()


def index_repo(store: KnowledgeStore, project: str, root: Path | str, force: bool = False,
               exclude: tuple[str, ...] = DEFAULT_EXCLUDE) -> BuildReport:
    """Index docs + registry + code của một repo. Chạy lại chỉ index file đổi; file đã xoá thì gỡ khỏi DB."""
    root = Path(root).resolve()
    files = [f for f in list_repo_files(root) if not f.startswith(exclude)]
    vocab = build_vocabulary(root, files)
    modules = module_map(files)
    # File markdown phụ thuộc từ vựng (tên skill, contract...): từ vựng đổi thì index lại
    vkey = _sha(vocab.key())
    report = BuildReport()
    for rel in files:
        text = (root / rel).read_text(encoding="utf-8", errors="replace")
        sha = _sha(text, vkey if rel.endswith(".md") else "", json.dumps(modules) if rel.endswith(".py") else "")
        origin = f"file:{rel}"
        if not force and store.source_sha(project, origin) == sha:
            report.unchanged += 1
            continue
        store.replace_origin(project, origin, sha, extract_file(rel, text, vocab, modules))
        report.indexed.append(rel)
    present = {f"file:{f}" for f in files}
    for origin in store.origins(project, "file:"):
        if origin not in present:
            with store.conn:
                store.remove_origin(project, origin)
            report.removed.append(origin)
    return report


def index_documents(store: KnowledgeStore, project: str, docs_dir: Path | str, force: bool = False) -> BuildReport:
    """Tài liệu khách (docx, xlsx, md, txt): đổi sang Markdown bằng src/ingestor.py rồi tách section."""
    from src.ingestor import InputIngestor

    docs_dir = Path(docs_dir).resolve()
    report = BuildReport()
    seen = set()
    for p in sorted(docs_dir.rglob("*")):
        if not p.is_file() or p.suffix.lower() not in (".docx", ".xlsx", ".md", ".txt") or p.name.startswith("~$"):
            continue
        rel = f"docs-in/{p.relative_to(docs_dir).as_posix()}"
        origin = f"input:{rel}"
        seen.add(origin)
        sha = _sha(hashlib.sha1(p.read_bytes()).hexdigest())
        if not force and store.source_sha(project, origin) == sha:
            report.unchanged += 1
            continue
        md = InputIngestor.ingest(str(p))
        out = ex.extract_markdown(rel, md, doc_kind="input_doc")
        store.replace_origin(project, origin, sha, out)
        report.indexed.append(rel)
    for origin in store.origins(project, "input:"):
        if origin not in seen:
            with store.conn:
                store.remove_origin(project, origin)
            report.removed.append(origin)
    return report


def _jsonable(data: dict) -> dict:
    return {k: (v.model_dump(mode="json") if hasattr(v, "model_dump") else v) for k, v in data.items()}


def index_artifacts(store: KnowledgeStore, project: str, origin: str, data: dict) -> bool:
    """Artifact của một run (tên state -> contract hoặc dict). Trả True nếu có thay đổi."""
    data = _jsonable(data)
    sha = _sha(json.dumps(data, ensure_ascii=False, sort_keys=True, default=str))
    if store.source_sha(project, origin) == sha:
        return False
    out = ex.extract_artifacts(origin, data)
    for state, value in data.items():  # DocumentBundle: tài liệu khách đã đổi sang Markdown
        if isinstance(value, dict) and isinstance(value.get("markdown"), str) and "documents" in value:
            out.extend(ex.extract_markdown(f"{origin}/{state}.md", value["markdown"], doc_kind="input_doc"))
    store.replace_origin(project, origin, sha, out)
    return True


def index_engine_runs(store: KnowledgeStore, project: str, engine_db: Path | str, run_ids: list[str] | None = None) -> BuildReport:
    """Đọc state các run trong .runs/engine.sqlite và index artifact của chúng."""
    from src.engine.core import Engine

    eng = Engine(db=engine_db)
    report = BuildReport()
    for run_id, *_ in eng.runs():
        if run_ids and run_id not in run_ids:
            continue
        if index_artifacts(store, project, f"run:{run_id}", eng.data(run_id)):
            report.indexed.append(f"run:{run_id}")
        else:
            report.unchanged += 1
    return report


def import_graphify(store: KnowledgeStore, project: str, graph_json: Path | str) -> int:
    """Nạp graph.json của graphify (dạng node-link của networkx). Trả số node đã nạp."""
    data = json.loads(Path(graph_json).read_text(encoding="utf-8"))
    out = ex.Extract()
    for n in data.get("nodes", []):
        nid = f"gfy:{n.get('id')}"
        out.node(nid, str(n.get("file_type") or n.get("type") or "graphify"), str(n.get("label") or n.get("id")),
                 str(n.get("description") or n.get("summary") or ""), "", str(n.get("source_file") or ""),
                 int(str(n.get("source_location") or "L0").lstrip("L").split("-")[0] or 0)
                 if str(n.get("source_location") or "").lstrip("L").split("-")[0].isdigit() else 0)
    for e in data.get("links", data.get("edges", [])):
        conf = str(e.get("confidence") or ex.EXTRACTED).upper()
        out.edge(f"gfy:{e.get('source')}", f"gfy:{e.get('target')}", str(e.get("relation") or "related"),
                 ex.EXTRACTED if conf == ex.EXTRACTED else ex.INFERRED)
    store.replace_origin(project, f"graphify:{Path(graph_json).name}", _sha(json.dumps(data, sort_keys=True)), out)
    return len(out.nodes)
