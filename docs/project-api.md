# Project API (hợp đồng giữa `web/` và `server/`)

**Một dự án một lúc.** Hệ thống chỉ chạy một dự án (một repo GitHub) tại một thời điểm. Có dự án mới thì người mở dự án cũ bấm **Kết thúc dự án**, rồi chọn repo mới: agent chạy lại **nguyên workflow** (`workflows/project.yaml`, `workflows/task.yaml`, cùng agent, skill, luật `autonomy` trong `config/project.example.yaml`), chỉ khác repo, thành viên và tài liệu.

Nguyên tắc: **agent và sub-agent làm việc chính**, các hội đồng agent tự debate và tự chốt. Người bấm chạy flow dự án, chốt ở cổng khi hội đồng gọi, và verify gói bằng chứng. UI vì vậy xoay quanh "việc hội đồng cần bạn chốt" (kèm lý do) và "agent đang làm tới đâu".

UI (`web/`) nói chuyện với backend qua `SystemApi` và `ProjectApi` trong
[`web/src/api/types.ts`](../web/src/api/types.ts). Hai bản cài:

| Chế độ | Bật bằng | Ghi chú |
|---|---|---|
| `http` (mặc định, bản thật) | `npm run dev` / `npm run build` | Gọi FastAPI ở `/api` (Vite proxy sang `API_TARGET`, mặc định `http://localhost:8080`). Bắt buộc đăng nhập GitHub khi server có OAuth |
| `mock` (bản demo) | `npm run dev:demo` / `npm run build:demo` | Engine giả lập LangGraph trong trình duyệt, một dự án mẫu (Tính thuế TNCN), lưu localStorage |

## Đăng nhập

| Endpoint | Ý nghĩa |
|---|---|
| `GET /api/auth/config` | `{mode: "github" \| "demo"}` |
| `GET /api/auth/me` | Người đang đăng nhập `{login, name, avatarUrl}`, 401 nếu chưa |
| `GET /api/auth/github/login` | Chuyển sang GitHub OAuth (scope `read:user repo`) |
| `GET /api/auth/github/callback` | GitHub gọi lại; server đổi code lấy token, tạo phiên (cookie httpOnly `ads_sid`, 7 ngày) |
| `POST /api/auth/logout` | Xoá phiên |

Chế độ `github`: mọi `/api/*` khác cần phiên (401 nếu không), và `actor` trong body bị bỏ qua, server dùng người đang đăng nhập. Token GitHub chỉ nằm ở server.

## Mở, sửa, kết thúc dự án

Người mở dự án cần **quyền ghi repo**, trở thành người tạo (`createdBy`, luôn có role PM) và là người duy nhất sửa role, kết thúc dự án. Dự án cần ít nhất một Dev. Người vào được dự án: thành viên, người tạo, hoặc collaborator của repo trên GitHub (role trống thì chỉ xem). Agent ghi lên repo bằng token của người mở dự án.

| Method | Path | Body / Trả về | Ghi chú |
|---|---|---|---|
| GET | `/api/project` | `ProjectInfo` (kèm `stats`, `preview`, `loopLimit`) hoặc `null` | `null` = chưa có dự án, UI hiện trang **Mở dự án**. 403 nếu không có quyền trên repo của dự án |
| GET | `/api/git/repos?refresh=1` | `RepoEntry[]` (`canWrite`) | Repo người đăng nhập có quyền, để chọn khi mở dự án. Nhớ 2 phút, `refresh=1` đọc lại |
| GET | `/api/git/repos/:owner/:name/collaborators` | `string[]` | Collaborator của repo đã chọn, để gán role |
| POST | `/api/project` | `NewProjectInput & {actor}` → `ProjectInfo` | 409 nếu đang có dự án. Server tạo label hệ thống và branch `develop` trên repo (khi chạy thật) |
| PUT | `/api/project/members` | `{members: Member[], actor}` → `ProjectInfo` | Chỉ `createdBy`. Người không còn role nào ra khỏi team |
| DELETE | `/api/project` | 204 | Chỉ `createdBy`. 409 khi agent đang chạy. Issue, branch, PR trên GitHub giữ nguyên; dự án chuyển vào `project_history`, dữ liệu run giữ ở `.runs/project-<id>.sqlite` |
| GET | `/api/people` | `Member[]` | Thành viên dự án (bản thật luôn có người đang đăng nhập) |

Chế độ local (chưa bật đăng nhập GitHub, `./run.sh local`): dự án mẫu lấy từ `config/project.demo.yaml`, không mở hay kết thúc dự án được (501).

Mỗi lần mở dự án có `id` mới (kể cả mở lại cùng repo, thêm hậu tố `-2`, `-3`), nên dữ liệu run của dự án mới không lẫn dự án cũ.

## Trong dự án

Mọi path dưới đây có tiền tố `/api/project`.

| Method | Path | Trả về / Body | Dùng cho |
|---|---|---|---|
| GET | `/issues` | `Issue[]` (label `status: *`, `type: *`, `needs: lead` trên repo của dự án) | My Tasks, Task & Bug, Overview |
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
