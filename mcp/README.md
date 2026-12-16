# MCP server của AI Delivery Squad

## MCP là gì (bản ngắn)

Agent AI giống một nhân viên giỏi nhưng ngồi trong phòng kín. **MCP là quầy lễ tân**:
agent muốn **xem** gì (rule, skill, tài liệu) hay **làm** gì (sửa code, push, tạo issue) thì nhờ quầy.
Quầy có danh sách quyền: agent nào được làm việc gì, và ghi sổ mọi lần nhờ.

MCP **không phải nơi lưu dữ liệu**. Dữ liệu vẫn ở chỗ cũ:

| Dữ liệu | Nằm ở | MCP đưa cho agent bằng |
|---|---|---|
| Rules, knowledge, skills, agents, workflows | Repo này (`rules/`, `knowledge/`, ...) | Resource `squad://...` (chỉ đọc) |
| Code của task | Git worktree của task | Tool `repo_read`, `repo_write`, `repo_run_tests`, `git_commit`, `git_push` |
| Issue, PR, comment, label | GitHub | Tool `github_*` |
| Tài liệu khách (docx, xlsx) | Thư mục tài liệu | Tool `docs_read` |

## Các file

```
mcp/server.py            Lớp vỏ: tạo MCP server, gắn resource và tool
src/mcp_gateway/
  connect.py             Cấu hình Agent SDK cho engine (sdk_options)
  policy.py              Ai được dùng tool nào (đọc config/tools.yaml + agents/*.yaml)
  gateway.py             Cửa duy nhất: kiểm quyền -> chạy tool -> ghi log
  toolbox.py             Phần thực thi từng tool (đọc file, chạy test, git, GitHub)
  resources.py           Đọc rules/knowledge/skills/agents/workflows
  github_rest.py         Gọi GitHub REST API
  audit.py               Ghi log ra logs/mcp_audit.jsonl
.mcp.json                Khai báo cho Claude Code: pull repo về là có MCP
```

Code lõi nằm trong `src/mcp_gateway/` vì thư mục tên `mcp` không import được như một package Python
(trùng tên thư viện `mcp`).

## Quyền: lấy từ file có sẵn, không khai báo lại

- Danh sách tool: `config/tools.yaml`. Tên tool trong MCP đổi dấu chấm thành gạch dưới (`repo.read` -> `repo_read`).
- Agent được dùng tool nào: `tools_allowed` trong `agents/<agent>.yaml`.
- Agent có `access: read` thì **không bao giờ** được tool `effect: write`, kể cả khi ai đó lỡ thêm vào `tools_allowed`.
- Agent **không thấy** tool không có quyền. Nếu cố gọi, gateway vẫn chặn và ghi log `denied`.

Ví dụ: `--agent dev` chỉ có `repo_read`, `repo_write`, `repo_run_tests`, `git_commit`, `git_push`.
`--agent reviewer` chỉ có `github_read_pr`, `repo_read`.

Chặn thêm cho an toàn:
- Không đọc/ghi ra ngoài worktree (`../`, đường dẫn tuyệt đối) và không đụng `.git/`.
- `git_push` từ chối nhánh `main`, `master`, `develop` (xem `docs/BRANCHING.md`).
- Log không chứa nội dung file hay body comment, chỉ ghi độ dài.

## Engine dùng MCP thế nào

Khi engine cho một agent viết code (Dev, Test Writer...) chạy bằng Claude Agent SDK, runner gọi:

```python
from claude_agent_sdk import ClaudeAgentOptions
from src.mcp_gateway.connect import sdk_options

opts = ClaudeAgentOptions(**sdk_options("dev", worktree_cua_task), system_prompt=..., max_budget_usd=...)
```

`sdk_options` làm 4 việc:
1. Khai báo server MCP `squad` = `python mcp/server.py --agent dev --worktree <worktree>`.
2. Tắt hết tool có sẵn của SDK (`tools=[]`: không Bash, không Edit). Agent **chỉ còn đường đi qua MCP**.
3. Cho phép tự chạy đúng các tool agent có quyền, ví dụ `mcp__squad__repo_write`.
4. Bỏ qua mọi cấu hình MCP khác trên máy (`strict_mcp_config`), chỉ chuyển `GITHUB_TOKEN`, `GITHUB_REPO` (và `SQUAD_KG_DB`, `SQUAD_KG_PROJECT` nếu có) sang server.

Agent nào cũng có thêm hai tool chỉ đọc: `squad_doc(kind, name)` đọc rules, knowledge, skills chưa có trong prompt,
và `repo_map()` trả bản đồ worktree (cây file, class/hàm, lệnh test), cache theo commit (`src/kit/repo_map.py`).
Thêm năm tool chỉ đọc của knowledge graph dự án (`src/kg/`): `kg_search`, `kg_explain`, `kg_read`, `kg_impact`,
`kg_path`, để agent tra docs, yêu cầu, task, API theo node thay vì đọc cả file. Xem `docs/KNOWLEDGE_GRAPH.md`.

```
Engine (node dev) ──sdk_options("dev")──► Agent SDK ──► Claude
                                              │ chỉ gọi được mcp__squad__*
                                              ▼
                                     mcp/server.py --agent dev
                                     kiểm quyền ─► repo / git / GitHub
                                     ghi log    ─► logs/mcp_audit.jsonl
```

## Chạy thử

```bash
pip install -r requirements.txt
python mcp/server.py --agent dev --worktree .
```

Server nói chuyện qua stdin/stdout nên chạy tay sẽ đứng chờ, đó là bình thường. Cách dễ nhất là mở
**Claude Code trong thư mục repo**: nó đọc `.mcp.json`, hỏi bạn có bật server `ai-delivery-squad` không,
rồi gõ `/mcp` để xem trạng thái.

Tuỳ chọn (tham số hoặc biến môi trường):

| Tham số | Biến môi trường | Mặc định |
|---|---|---|
| `--agent` | `SQUAD_AGENT` | `dev` |
| `--worktree` | `SQUAD_WORKTREE` | `.` |
| `--docs` | `SQUAD_DOCS_DIR` | bằng worktree |
| `--test-command` | `SQUAD_TEST_COMMAND` | `python -m pytest -q` |
| `--audit` | `SQUAD_AUDIT_LOG` | `logs/mcp_audit.jsonl` |
| | `GITHUB_TOKEN`, `GITHUB_REPO` (`owner/name`) | không có thì tool `github_*` báo lỗi rõ ràng |

## Chưa làm

- `app_run` (chạy app cho tester) chờ Phase 8.
- Client GitHub mới test bằng dữ liệu giả, chưa chạy với GitHub thật.
- Bản đồ repo "as-is" mới có cây file, symbol, lệnh test (tool `repo_map`, xem `docs/SHARED_KIT.md`); chưa có tóm tắt kiến trúc, API.
