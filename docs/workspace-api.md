# Workspace API (hợp đồng giữa `web/` và `server/`)

Nguyên tắc: **agent và sub-agent làm việc chính** (phân tích, viết code, review, test). Người chỉ bấm Run, duyệt ở các cổng và bắt lỗi cơ bản. UI vì vậy xoay quanh "việc cần bạn duyệt" và "agent đang làm tới đâu".

Workspace (`web/`) nói chuyện với backend qua `WorkspaceRegistry` và `WorkspaceApi` trong
[`web/src/api/types.ts`](../web/src/api/types.ts). Hai bản cài:

| Chế độ | Bật bằng | Ghi chú |
|---|---|---|
| `mock` (mặc định) | không cần gì | Engine giả lập LangGraph trong trình duyệt, 2 workspace mẫu, lưu localStorage |
| `http` | `VITE_API_MODE=http` | Gọi FastAPI ở `/api` (Vite proxy sang `API_TARGET`, mặc định `http://localhost:8080`) |

## Workspace

Hệ thống có nhiều workspace. **Mỗi workspace bắt buộc gắn đúng một repo git qua SSH**; vào workspace nào chỉ thấy issue, run, PR của repo đó. Role của một người tính theo từng workspace.

SSH key thuộc về workspace (deploy key), agent dùng nó để clone, tạo branch, push và mở PR. Không dùng để đăng nhập người dùng.

| Method | Path | Body / Trả về | Ghi chú |
|---|---|---|---|
| GET | `/api/workspaces` | `Workspace[]` (kèm `stats`) | Màn danh sách |
| GET | `/api/workspaces/:id` | `ProjectConfig` | |
| POST | `/api/ssh-keys` | `GeneratedKey` `{keyId, type, fingerprint, publicKey}` | Server tạo cặp ed25519, giữ private key (mã hoá) |
| POST | `/api/repos/check` | `{repoUrl, keyId? , sshPrivateKey?}` → `RepoCheck` | `git ls-remote` + thử quyền ghi |
| POST | `/api/workspaces` | `CreateWorkspaceInput` → `Workspace` | Từ chối nếu URL không phải SSH, key sai, hoặc repo đã có workspace |
| DELETE | `/api/workspaces/:id` | | |

Quy tắc an toàn: private key chỉ đi từ trình duyệt lên server một lần (khi dán), server mã hoá khi lưu, **không bao giờ trả lại**. API chỉ trả `publicKey` và `fingerprint`.

## Trong một workspace

Mọi path dưới đây có tiền tố `/api/workspaces/:id`.

| Method | Path | Trả về / Body | Dùng cho |
|---|---|---|---|
| GET | `/issues` | `Issue[]` (label `status: *`, `type: *`, `needs: lead` trên repo của workspace) | My Tasks, Task & Bug, Overview |
| GET | `/issues/:n` | `Issue` | |
| GET | `/issues/events` | SSE khi danh sách issue đổi | Tự làm mới |
| GET | `/workflows/:wf` | JSON của `python -m src.registry export <wf>` | UI chuyển bằng `fromEngineExport()` rồi vẽ sơ đồ |
| GET | `/issues/:n/run` | `RunState` (checkpointer LangGraph) | Task Detail |
| GET | `/runs?active=1` | `RunState[]` | Overview |
| GET | `/project-runs` | `ProjectRun[]` (graph Dự án) | My Tasks của PM/BA/Lead |
| POST | `/issues/:n/run` | `{actor}` | Cổng trigger `dev_run` / `tester_run` |
| POST | `/issues/:n/gates/:nodeId` | `{decision: approve\|reject, actor, comment?}` | Cổng approval/checkpoint: `g2_dev_accept`, `g3_peer_review`, `g4_test_signoff`, `escalate`, `plan_checkpoint` |
| GET | `/issues/:n/run/events` | SSE `RunEvent`: `snapshot` hoặc `log` | Sơ đồ sống, log |
| POST / DELETE / GET | `/issues/:n/preview` | `PreviewSession` | Chạy thử project từ branch PR, hoặc nhánh mặc định sau merge |
| GET | `/issues/:n/preview/events` | SSE `PreviewSession` | |

## Khớp với engine (thread agent/skill)

- Node id theo `workflows/task.yaml`: `design_tests`, `dev_run`, `plan_change`, `plan_checkpoint`, `write_tests`, `implement`, `g2_dev_accept`, `open_pr`, `review_ai`, `g3_peer_review`, `merge`, `tester_run`, `run_tests`, `g4_test_signoff`, `log_bugs`, `close`, `escalate`, `done`, `blocked`.
- Gate có 3 mode: `trigger` (người bấm Run), `approval` (người duyệt), `checkpoint` (tự qua theo `auto_when`, không thì chờ người). UI chọn nút theo mode.
- `sets_status` (`todo`, `in_progress`, ...) được đổi sang nhãn hiển thị (`Todo`, `In progress`, ...).
- `RunState.nodeStates[id]`: `pending | running | waiting | done | failed`. Node chờ người có `status: waiting`, `currentNode`, `waitingFor` (GitHub login), `waitingNote`.
- `RunStep.subagents[]`: các sub-agent một agent sinh ra (tên, trạng thái, tóm tắt). Server đẩy `snapshot` mỗi khi sub-agent đổi trạng thái.
- Quyền: server kiểm tra `actor` đúng người được chờ (`waitingFor`).
