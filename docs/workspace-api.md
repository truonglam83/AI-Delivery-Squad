# Workspace API (hợp đồng giữa `web/` và `server/`)

Nguyên tắc: **agent và sub-agent làm việc chính**, các hội đồng agent tự debate và tự chốt. Người bấm chạy flow dự án, chốt ở cổng khi hội đồng gọi, và verify gói bằng chứng. UI vì vậy xoay quanh "việc hội đồng cần bạn chốt" (kèm lý do) và "agent đang làm tới đâu".

Workspace (`web/`) nói chuyện với backend qua `WorkspaceRegistry` và `WorkspaceApi` trong
[`web/src/api/types.ts`](../web/src/api/types.ts). Hai bản cài:

| Chế độ | Bật bằng | Ghi chú |
|---|---|---|
| `http` (mặc định, bản thật) | `npm run dev` / `npm run build` | Gọi FastAPI ở `/api` (Vite proxy sang `API_TARGET`, mặc định `http://localhost:8080`). Bắt buộc đăng nhập GitHub khi server có OAuth |
| `mock` (bản demo) | `npm run dev:demo` / `npm run build:demo` | Engine giả lập LangGraph trong trình duyệt, 2 workspace mẫu, lưu localStorage |

## Đăng nhập

| Endpoint | Ý nghĩa |
|---|---|
| `GET /api/auth/config` | `{mode: "github" \| "demo"}` |
| `GET /api/auth/me` | Người đang đăng nhập `{login, name, avatarUrl}`, 401 nếu chưa |
| `GET /api/auth/github/login` | Chuyển sang GitHub OAuth (scope `read:user repo`) |
| `GET /api/auth/github/callback` | GitHub gọi lại; server đổi code lấy token, tạo phiên (cookie httpOnly `ads_sid`, 7 ngày) |
| `POST /api/auth/logout` | Xoá phiên |

Chế độ `github`: mọi `/api/*` khác cần phiên (401 nếu không), `GET /api/git/repos` trả repo thật của người dùng, và `actor` trong body bị bỏ qua, server dùng người đang đăng nhập. Token GitHub chỉ nằm ở server.

## Kết nối git và workspace

Không tạo workspace bằng tay. **PM kết nối git một lần cho cả hệ thống**:

- **API** (GitHub App cài vào org, hoặc access token) để liệt kê repo và biết ai là collaborator.
- **SSH key chung** (đặt trên một tài khoản máy có quyền ghi các repo) để agent clone, tạo branch, push, mở PR. Server thử `git ls-remote` và quyền push trên từng repo. Deploy key của GitHub chỉ gắn được một repo nên không dùng.

Mỗi người chỉ thấy repo mà mình là collaborator. Repo mà SSH key vào được thì PM bật thành workspace và gán role cho từng thành viên. **PM bật workspace là người tạo (`createdBy`) và chỉ người đó sửa được role.** Workspace cần ít nhất một PM và một Dev; thành viên phải là collaborator của repo. Role tính theo từng workspace.

| Method | Path | Body / Trả về | Ghi chú |
|---|---|---|---|
| GET | `/api/git/connection` | `GitConnection` hoặc 404 | Không bao giờ trả token, chỉ `tokenHint` |
| PUT | `/api/git/connection` | `ConnectInput` → `GitConnection` | Chỉ PM. Lưu xong tự đồng bộ repo |
| POST | `/api/ssh-keys` | `GeneratedKey` `{keyId, type, fingerprint, publicKey}` | Server tạo cặp ed25519, giữ private key (mã hoá) |
| POST | `/api/git/repos/sync` | `RepoEntry[]` | Lấy lại repo từ API, thử SSH từng repo |
| GET | `/api/git/repos?user=<login>` | `RepoEntry[]` | Repo người đó là collaborator, kèm `sshAccess`, `canWrite`, `workspaceId` |
| GET | `/api/workspaces?user=<login>` | `Workspace[]` (kèm `stats`) | Workspace của repo người đó có quyền |
| GET | `/api/workspaces/:id` | `Workspace` | |
| POST | `/api/workspaces` | `EnableRepoInput & {actor}` → `Workspace` | Chỉ PM. Từ chối nếu SSH chưa vào được, repo đã bật, thiếu PM/Dev, thành viên không phải collaborator |
| PUT | `/api/workspaces/:id/members` | `{members: Member[], actor}` → `Workspace` | Chỉ `createdBy`. Người không còn role nào ra khỏi team |
| DELETE | `/api/workspaces/:id` | | Chỉ `createdBy` |
| GET | `/api/people` | `Member[]` | |

Quy tắc an toàn: private key và token chỉ đi từ trình duyệt lên server một lần, server mã hoá khi lưu, **không bao giờ trả lại**. API chỉ trả `publicKey`, `fingerprint`, `tokenHint`.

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
| POST | `/issues/:n/run` | `{actor}` | Cổng trigger `dev_run` / `tester_run` (chỉ khi dự án bật `manual_task_start` / `manual_test_start`) |
| POST | `/issues/:n/gates/:nodeId` | `{decision: approve\|reject, actor, comment?}` | Cổng escalation/checkpoint/approval khi đang chờ người: `g_solution_review`, `g3_peer_review`, `g4_test_signoff`, `g_evidence`, `escalate` |
| PUT | `/issues/:n/reviewer` | `{reviewer, actor}` | Dev được assign đổi reviewer trước H6 |
| GET | `/issues/:n/run/events` | SSE `RunEvent`: `snapshot` hoặc `log` | Sơ đồ sống, log |
| POST / DELETE / GET | `/issues/:n/preview` | `PreviewSession` | Chạy thử project từ branch PR, hoặc nhánh mặc định sau merge |
| GET | `/issues/:n/preview/events` | SSE `PreviewSession` | |

## Khớp với engine (thread agent/skill)

- Node id theo `workflows/task.yaml`: `design_tests`, `dev_run`, `propose_solution`, `debate_solution`, `g_solution_review`, `design_regression`, `write_tests`, `implement`, `self_review`, `review_security`, `review_tests`, `review_ai`, `open_pr`, `debate_code`, `g3_peer_review`, `merge`, `tester_run`, `run_tests`, `verify_fixes`, `debate_test`, `g4_test_signoff`, `draft_bugs`, `log_bugs`, `analyze_root_cause`, `export_report`, `build_evidence`, `g_evidence`, `close`, `escalate`, `done`, `blocked`.
- Luồng: task tự chạy. Solution Agent đề xuất hướng xử lý, hội đồng `debate_solution` chốt (H4 chỉ khi gọi Lead); code, AI review, mở MR kèm reviewer; hội đồng `debate_code` chốt (H6 chỉ khi gọi reviewer); merge xong status `Need test`, QA Runner tự chạy; hội đồng `debate_test` chốt (H8 chỉ khi gọi tester); gói bằng chứng, `g_evidence` chỉ dừng khi thiếu.
- Gate có 4 mode: `trigger` (người bấm Run, tự qua khi cờ manual tắt), `approval` (người duyệt), `checkpoint` (tự qua theo `auto_when`, không thì chờ người), `escalation` (tự qua khi hội đồng debate đồng thuận, không thì chờ người). UI chọn nút theo mode.
- Node `type: debate` export với `kind: debate`, `panel` (agent, lens, reserve, when), `judge`. Khi chờ người ở cổng escalation, `waitingNote` có lý do hội đồng gọi người; `ProjectRun.escalation` là danh sách lý do.
- `sets_status` (`todo`, `in_progress`, ...) được đổi sang nhãn hiển thị (`Todo`, `In progress`, ...).
- `RunState.nodeStates[id]`: `pending | running | waiting | done | failed`. Node chờ người có `status: waiting`, `currentNode`, `waitingFor` (GitHub login), `waitingNote`.
- **Label `need: confirm`.** Engine gắn label này lên issue khi task dừng ở cổng người (không tính nút bấm Run) và gỡ khi người đã chốt. API trả `Issue.needsConfirm` và `RunState.confirm` = `{gate, question, reasons[], points[{id, target, claim, severity, suggestion}], summary, recommendation, draft}`. UI chỉ hiện khối "Agent cần bạn chốt" (sửa `draft` rồi gửi kèm quyết định) khi có `confirm`; không có thì agent tự chạy, không hiện nút.
- `RunStep.subagents[]`: các sub-agent một agent sinh ra (tên, trạng thái, tóm tắt). Server đẩy `snapshot` mỗi khi sub-agent đổi trạng thái.
- Quyền: server kiểm tra `actor` đúng người được chờ (`waitingFor`).
