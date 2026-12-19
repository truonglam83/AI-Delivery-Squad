"""Kiểm tra trước lần chạy thật. Không gọi model sinh chữ nào, nên không tốn token.

Mặc định chỉ kiểm cục bộ. Thêm `online=True` để gọi các API miễn phí:
models.retrieve (Anthropic) và đọc repo, branch (GitHub).
"""

from __future__ import annotations

import os
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from src.engine.llm import load_model_config

ROOT = Path(__file__).resolve().parents[2]
OK, WARN, FAIL = "ok", "warn", "fail"


@dataclass
class Check:
    name: str
    status: str
    detail: str


def _anthropic_credential(env: dict, run: Callable) -> Check:
    if env.get("ANTHROPIC_API_KEY") or env.get("ANTHROPIC_AUTH_TOKEN"):
        return Check("Anthropic: credential", OK, "có biến môi trường ANTHROPIC_API_KEY/AUTH_TOKEN")
    if shutil.which("ant"):
        out = run(["ant", "auth", "status"])
        if out and "(active)" in out:
            return Check("Anthropic: credential", OK, "đăng nhập bằng `ant auth login`")
    return Check("Anthropic: credential", FAIL, "chưa có. Chạy `ant auth login` hoặc đặt ANTHROPIC_API_KEY")


def _models_online(client) -> list[Check]:
    cfg = load_model_config()
    out = []
    for tier, m in sorted({t: c["model"] for t, c in cfg["tiers"].items()}.items()):
        try:
            client.models.retrieve(m)
            out.append(Check(f"Anthropic: model {m}", OK, f"tầng {tier} gọi được"))
        except Exception as e:  # noqa: BLE001
            out.append(Check(f"Anthropic: model {m}", FAIL, f"tầng {tier}: {str(e)[:120]}"))
    return out


def _github(env: dict, gh_get: Callable | None) -> list[Check]:
    repo, token = env.get("GITHUB_REPO"), env.get("GITHUB_TOKEN")
    if not repo or not token:
        return [Check("GitHub: repo và token", FAIL, "thiếu GITHUB_REPO hoặc GITHUB_TOKEN; engine sẽ dùng GitHub giả")]
    out = [Check("GitHub: repo và token", OK, repo)]
    if gh_get is None:
        return out
    try:
        info = gh_get(f"/repos/{repo}")
        perms = info.get("permissions") or {}
        if not perms.get("push"):
            out.append(Check("GitHub: quyền ghi", FAIL, "token không có quyền push vào repo"))
        else:
            out.append(Check("GitHub: quyền ghi", OK, "đọc, ghi được"))
        if not info.get("private"):
            out.append(Check("GitHub: repo private", WARN, "repo đang public; lần chạy thử nên dùng repo private"))
    except Exception as e:  # noqa: BLE001
        return out + [Check("GitHub: truy cập repo", FAIL, str(e)[:120])]
    base = env.get("ADS_BASE_BRANCH", "develop")
    try:
        gh_get(f"/repos/{repo}/branches/{base}")
        out.append(Check(f"GitHub: branch {base}", OK, "có sẵn"))
    except Exception:  # noqa: BLE001
        out.append(Check(f"GitHub: branch {base}", FAIL, f"repo chưa có branch {base}"))
    return out


def _server_mode(env: dict, run: Callable) -> list[Check]:
    """Chạy qua web (đăng nhập GitHub): repo lấy từ file dự án, token từ GITHUB_TOKEN hoặc PM đăng nhập."""
    out = [Check("Chế độ", OK, "server + đăng nhập GitHub: một dự án, khai trong ADS_PROJECT_FILE")]
    out.append(_project_file(env))
    secret = env.get("GITHUB_CLIENT_SECRET")
    out.append(Check("GitHub OAuth App", OK if secret else FAIL,
                     env["GITHUB_CLIENT_ID"] if secret else "thiếu GITHUB_CLIENT_SECRET"))
    url = env.get("ADS_PUBLIC_URL")
    out.append(Check("Địa chỉ server (ADS_PUBLIC_URL)", OK if url else WARN,
                     url or "chưa đặt; dùng http://localhost:5173 (chỉ đúng khi chạy trên máy anh)"))
    git = run(["git", "--version"])
    out.append(Check("git", OK if git else FAIL, (git or "").strip() or "không thấy git; server cần git để clone repo"))
    return out


def _project_file(env: dict) -> Check:
    f = env.get("ADS_PROJECT_FILE")
    if not f:
        return Check("File dự án (ADS_PROJECT_FILE)", FAIL, "chưa đặt; chép config/project.example.yaml, điền repo và thành viên")
    p = Path(f)
    if not p.exists():
        return Check("File dự án (ADS_PROJECT_FILE)", FAIL, f"không thấy {f}")
    import yaml

    repo = str((yaml.safe_load(p.read_text(encoding="utf-8")) or {}).get("repo") or "")
    if "/" not in repo or repo == "your-org/your-repo":
        return Check("File dự án (ADS_PROJECT_FILE)", FAIL, f"{f}: chưa điền repo GitHub thật")
    return Check("File dự án (ADS_PROJECT_FILE)", OK, f"{f} · repo {repo}")


def _repo_dir(env: dict, run: Callable) -> Check:
    d = env.get("ADS_REPO_DIR")
    if not d:
        return Check("Repo local (ADS_REPO_DIR)", WARN, "chưa đặt; agent viết code (A6, A7) sẽ không chạy được")
    p = Path(d)
    if not (p / ".git").exists():
        return Check("Repo local (ADS_REPO_DIR)", FAIL, f"{d} không phải git clone")
    url = (run(["git", "-C", str(p), "remote", "get-url", "origin"]) or "").strip()
    if not url:
        return Check("Repo local (ADS_REPO_DIR)", FAIL, "clone chưa có remote origin")
    repo = env.get("GITHUB_REPO")
    if repo and repo.lower() not in url.lower():
        return Check("Repo local (ADS_REPO_DIR)", FAIL, f"origin {url} không khớp GITHUB_REPO {repo}")
    return Check("Repo local (ADS_REPO_DIR)", OK, url)


def _imports() -> list[Check]:
    out = []
    for mod, why in (("anthropic", "agent trả JSON"), ("claude_agent_sdk", "agent viết code"),
                     ("mcp", "lớp MCP cho agent"), ("langgraph.checkpoint.sqlite", "lưu state run")):
        try:
            __import__(mod)
            out.append(Check(f"Thư viện {mod}", OK, why))
        except Exception as e:  # noqa: BLE001
            out.append(Check(f"Thư viện {mod}", FAIL, f"{why}: {e}. Chạy pip install -r requirements.txt"))
    try:
        from src.mcp_gateway.connect import sdk_options

        sdk_options("dev", Path("/tmp"))
        out.append(Check("Lớp MCP", OK, "tạo được cấu hình MCP cho agent dev"))
    except Exception as e:  # noqa: BLE001
        out.append(Check("Lớp MCP", FAIL, str(e)[:120]))
    return out


def _registry() -> Check:
    from src.registry.validator import validate

    try:
        _, problems = validate(ROOT)
    except Exception as e:  # noqa: BLE001
        return Check("Registry YAML", FAIL, str(e)[:120])
    errs = [p for p in problems if p.level == "error"]
    return Check("Registry YAML", FAIL if errs else OK, f"{len(errs)} lỗi" if errs else "validator OK")


def _budget_and_docs(env: dict) -> list[Check]:
    out = []
    b = env.get("ADS_BUDGET_USD")
    try:
        ok = b is not None and float(b) > 0
    except ValueError:
        ok = False
    out.append(Check("Trần chi phí (ADS_BUDGET_USD)", OK if ok else FAIL,
                     f"{b} USD mỗi run" if ok else "chưa đặt; bắt buộc trước khi chạy thật"))
    docs = [d for d in (env.get("ADS_DOCS") or "").split(",") if d.strip()]
    missing = [d for d in docs if not Path(d.strip()).exists()]
    if not docs:
        out.append(Check("Tài liệu (ADS_DOCS)", WARN, "chưa đặt; server sẽ dùng tài liệu mẫu trong samples/"))
    elif missing:
        out.append(Check("Tài liệu (ADS_DOCS)", FAIL, f"không thấy: {', '.join(missing)}"))
    else:
        out.append(Check("Tài liệu (ADS_DOCS)", OK, f"{len(docs)} file"))
    runner = env.get("ADS_RUNNER", "fake-happy")
    out.append(Check("Runner (ADS_RUNNER)", OK if runner == "claude" else WARN,
                     "claude: chạy thật" if runner == "claude" else f"{runner}: vẫn là agent giả"))
    return out


def _run(cmd: list[str]) -> str | None:
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=20).stdout
    except Exception:  # noqa: BLE001
        return None


def preflight(env: dict | None = None, *, online: bool = False, client=None, gh_get: Callable | None = None,
              run: Callable = _run) -> list[Check]:
    env = dict(os.environ if env is None else env)
    checks = [_registry(), *_imports(), _anthropic_credential(env, run)]
    if online:
        if client is None:
            import anthropic

            client = anthropic.Anthropic()
        checks += _models_online(client)
        if gh_get is None and not env.get("GITHUB_CLIENT_ID") and env.get("GITHUB_REPO") and env.get("GITHUB_TOKEN"):
            from src.mcp_gateway.github_rest import GitHubRestClient

            gh = GitHubRestClient(env["GITHUB_REPO"], env["GITHUB_TOKEN"])
            gh_get = lambda path: gh._http("GET", path, None)  # noqa: E731  (chỉ đọc)
    if env.get("GITHUB_CLIENT_ID"):
        checks += _server_mode(env, run)
        checks += [c for c in _budget_and_docs(env) if not c.name.startswith("Tài liệu")]
        return checks
    checks += _github(env, gh_get if online else None)
    checks += [_repo_dir(env, run), *_budget_and_docs(env)]
    return checks


def render(checks: list[Check]) -> str:
    icon = {OK: "✓", WARN: "!", FAIL: "✗"}
    lines = [f" {icon[c.status]} {c.name}: {c.detail}" for c in checks]
    fails = sum(c.status == FAIL for c in checks)
    lines.append("")
    lines.append("Sẵn sàng chạy thật." if not fails else f"Chưa sẵn sàng: {fails} mục cần sửa (✗).")
    return "\n".join(lines)
