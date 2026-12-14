"""Bản đồ repo "as-is": cây file, symbol chính, lệnh test. Tính một lần mỗi commit rồi dùng lại.

Agent viết code (A5, A6, A7, A8, A9) mỗi lần chạy đều phải tự tìm hiểu repo bằng `repo_read` từng thư mục,
và mọi kết quả đó nằm lại trong context tới cuối phiên. Bản đồ này cho agent bức tranh tổng thể ngay từ đầu,
nên chỉ cần đọc đúng file cần sửa.

- Không gọi LLM: đọc `git ls-files`, đếm dòng, lấy tên class/hàm (Python bằng `ast`, JS/TS bằng regex).
- Cache theo commit (HEAD + trạng thái file đang sửa) ở `<cache_dir>/<key>.md`, nhiều agent, nhiều task dùng chung.
- Có trần độ dài (`max_chars`), repo lớn thì gom theo thư mục.
"""

from __future__ import annotations

import ast
import hashlib
import json
import re
import subprocess
from collections import defaultdict
from pathlib import Path

DEFAULT_MAX_CHARS = 8000
SKIP_DIRS = {".git", "node_modules", "venv", ".venv", "__pycache__", "dist", "build", ".runs", ".pytest_cache"}
CODE_EXT = {".py", ".ts", ".tsx", ".js", ".jsx", ".go", ".java", ".kt", ".rb", ".php", ".cs", ".sql"}
_JS_SYMBOL = re.compile(r"^export\s+(?:default\s+)?(?:async\s+)?(?:function|class|const|interface|type)\s+([A-Za-z_]\w*)", re.M)
_GO_SYMBOL = re.compile(r"^func\s+(?:\([^)]*\)\s*)?([A-Z]\w*)|^type\s+([A-Z]\w*)", re.M)


def _git(root: Path, *args: str) -> str | None:
    try:
        r = subprocess.run(["git", *args], cwd=root, capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return r.stdout if r.returncode == 0 else None


def list_files(root: Path) -> list[str]:
    out = _git(root, "ls-files")
    if out is not None:
        files = [f for f in out.splitlines() if f]
    else:
        files = [str(p.relative_to(root)) for p in root.rglob("*") if p.is_file()]
    return sorted(f for f in files if not (set(Path(f).parts) & SKIP_DIRS))


def cache_key(root: Path) -> str | None:
    """HEAD + trạng thái file đang sửa. Không phải git repo thì không cache."""
    head = _git(root, "rev-parse", "HEAD")
    if head is None:
        return None
    status = _git(root, "status", "--porcelain") or ""
    if not status:
        return head.strip()
    dirty = hashlib.sha1(status.encode()).hexdigest()[:10]
    return f"{head.strip()}-{dirty}"


def symbols(path: Path) -> list[str]:
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return []
    if path.suffix == ".py":
        try:
            tree = ast.parse(text)
        except SyntaxError:
            return []
        return [n.name for n in tree.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))
                and not n.name.startswith("_")]
    if path.suffix in {".ts", ".tsx", ".js", ".jsx"}:
        return _JS_SYMBOL.findall(text)
    if path.suffix == ".go":
        return [a or b for a, b in _GO_SYMBOL.findall(text)]
    return []


def _lines(path: Path) -> int:
    try:
        with path.open("rb") as f:
            return sum(1 for _ in f)
    except OSError:
        return 0


def test_hints(root: Path, files: list[str]) -> list[str]:
    hints = []
    names = set(files)
    if {"pytest.ini", "pyproject.toml", "setup.cfg"} & names or any(f.startswith("tests/") for f in files):
        hints.append("Python: python -m pytest -q")
    for pkg in [f for f in files if f.endswith("package.json") and "node_modules" not in f][:3]:
        try:
            scripts = json.loads((root / pkg).read_text(encoding="utf-8")).get("scripts", {})
        except (OSError, ValueError):
            continue
        run = [k for k in ("test", "lint", "build", "e2e") if k in scripts]
        if run:
            hints.append(f"{pkg}: npm run {' | '.join(run)}")
    if "go.mod" in names:
        hints.append("Go: go test ./...")
    return hints


def build_repo_map(root: Path | str, max_chars: int = DEFAULT_MAX_CHARS) -> str:
    root = Path(root).resolve()
    files = list_files(root)
    by_dir: dict[str, list[str]] = defaultdict(list)
    for f in files:
        by_dir[str(Path(f).parent)].append(f)
    head = [f"# Bản đồ repo ({len(files)} file)", ""]
    hints = test_hints(root, files)
    if hints:
        head += ["Lệnh kiểm tra: " + "; ".join(hints), ""]
    detailed, names_only, summary = [], [], []
    for d in sorted(by_dir):
        entries = []
        for f in by_dir[d]:
            p = root / f
            sym = symbols(p) if p.suffix in CODE_EXT else []
            line = f"- {Path(f).name} ({_lines(p)} dòng)"
            if sym:
                line += ": " + ", ".join(sym[:8]) + (" …" if len(sym) > 8 else "")
            entries.append(line)
        detailed.append(f"## {d}/\n" + "\n".join(entries))
        names_only.append(f"- {d}/: " + ", ".join(Path(f).name for f in by_dir[d]))
        exts = sorted({Path(f).suffix or Path(f).name for f in by_dir[d]})
        summary.append(f"- {d}/: {len(by_dir[d])} file ({', '.join(exts[:6])})")
    body = "\n\n".join(detailed)
    text = "\n".join(head) + body
    if len(text) <= max_chars:
        return text
    # Repo vừa: bỏ symbol, giữ tên file
    text = "\n".join(head) + "Bỏ bớt tên class/hàm cho gọn; đọc chi tiết bằng repo_read.\n" + "\n".join(names_only)
    if len(text) <= max_chars:
        return text
    # Repo lớn: chỉ liệt kê thư mục, agent đọc chi tiết bằng repo_read
    text = "\n".join(head) + "Repo lớn nên chỉ liệt kê thư mục; đọc chi tiết bằng repo_read.\n" + "\n".join(summary)
    return text if len(text) <= max_chars else text[:max_chars] + "\n…(cắt bớt)"


class RepoMapCache:
    def __init__(self, cache_dir: Path | str, max_chars: int = DEFAULT_MAX_CHARS):
        self.dir = Path(cache_dir)
        self.max_chars = max_chars

    def get(self, root: Path | str) -> str:
        root = Path(root)
        key = cache_key(root)
        if key is None:
            return build_repo_map(root, self.max_chars)
        path = self.dir / f"{key}.md"
        if path.exists():
            return path.read_text(encoding="utf-8")
        text = build_repo_map(root, self.max_chars)
        self.dir.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return text
