# Project API (hợp đồng giữa `web/` và `server/`)

**Một dự án.** Hệ thống chỉ chạy một dự án (một repo GitHub), khai trong file cấu hình của server `ADS_PROJECT_FILE` (tên, repo, thành viên theo GitHub login). Không có trang hay endpoint tạo, chọn repo/workspace. Dự án mới thì sửa file dự án (hoặc trỏ sang file khác) rồi khởi động lại server: agent chạy **nguyên workflow** (`workflows/project.yaml`, `workflows/task.yaml`, cùng agent, skill, luật `autonomy`).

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

## Dự án và thành viên

Người vào được dự án: thành viên trong file dự án (hoặc bản PM đã sửa), hoặc collaborator của repo trên GitHub (role trống thì chỉ xem). Agent ghi repo bằng `GITHUB_TOKEN` nếu có, không thì bằng token của PM đăng nhập đầu tiên; lần đó server cũng tạo label hệ thống và branch `develop`.

| Method | Path | Body / Trả về | Ghi chú |
|---|---|---|---|
| GET | `/api/project` | `ProjectInfo` (kèm `stats`, `preview`, `loopLimit`) | 403 nếu không có quyền trên repo; 503 khi chạy thật mà chưa có token (chờ PM đăng nhập) |
| PUT | `/api/project/members` | `{members: Member[], actor}` → `ProjectInfo` | Chỉ PM. Cần ít nhất một PM và một Dev. Lưu ở server, ghi đè danh sách trong file |
| GET | `/api/people` | `Member[]` | Thành viên dự án (bản thật luôn có người đang đăng nhập) |

Chế độ local (chưa bật đăng nhập GitHub, `./run.sh local`): dự án mẫu `config/project.demo.yaml`, không sửa role (501).

Bản thật: dữ liệu run của mỗi repo nằm ở `.runs/project-<owner>-<repo>.sqlite` (tài liệu tải lên ở `.runs/docs/<owner>-<repo>/`, bản clone ở `.runs/repos/<owner>-<repo>/`), nên đổi sang dự án mới không lẫn dữ liệu cũ. Chế độ local dùng chung `.runs/server.sqlite`: đổi file dự án thì xoá file này trước khi chạy lại.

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
| POST | `/project-runs` | `{files: [{name, contentBase64}], actor}` → `{runId}` | Chỉ PM: tải tài liệu (md, txt, docx, xlsx, pdf, csv, tối đa 10 MB/file) và chạy flow dự án |
| GET | `/project-runs/:runId/data/:key` | Một kết quả của run dự án (`requirements`, `spec`, `tasks`...) | Xem kết quả khi duyệt H1, H2 |
| POST | `/project-runs/:runId/gates/:gate` | `{decision: approve\|change_request\|reject, actor, comment?}` | H1 (`g1_requirements`), H2 (`g1b_plan`), `budget_limit`, `skill_failed` |
| POST | `/issues/:n/run` | `{actor}` | Cổng trigger `dev_run` / `tester_run` (chỉ khi dự án bật `manual_task_start` / `manual_test_start`) |
| POST | `/issues/:n/gates/:nodeId` | `{decision: approve\|reject, actor, comment?}` | Cổng escalation/checkpoint/approval khi đang chờ người: `g_solution_review`, `g3_peer_review`, `g4_test_signoff`, `g_evidence`, `escalate` |
| PUT | `/issues/:n/reviewer` | `{reviewer, actor}` | Dev được assign đổi reviewer trước H6. Server chưa làm (501), chỉ bản demo có |
| GET | `/issues/:n/run/events` | SSE `RunEvent`: `snapshot` hoặc `log` | Sơ đồ sống, log |
| POST / DELETE / GET | `/issues/:n/preview` | `PreviewSession` | Chạy thử project từ branch PR, hoặc nhánh mặc định sau merge. Server chưa làm (404/501), chỉ bản demo có |
| GET | `/issues/:n/preview/events` | SSE `PreviewSession` | |

## Khớp với engine (thread agent/skill)

- Node id theo `workflows/task.yaml`: `design_tests`, `dev_run`, `propose_solution`, `debate_solution`, `g_solution_review`, `design_regression`, `write_tests`, `implement`, `self_review`, `review_security`, `review_tests`, `review_ai`, `open_pr`, `debate_code`, `g3_peer_review`, `merge`, `tester_run`, `run_tests`, `verify_fixes`, `debate_test`, `g4_test_signoff`, `draft_bugs`, `log_bugs`, `analyze_root_cause`, `export_report`, `build_evidence`, `g_evidence`, `close`, `escalate`, `done`. Không có node `blocked`: vượt vòng thì dừng ở H9 (`escalate`) với label `blocked` trên GitHub.
- Luồng: task tự chạy. Solution Agent đề xuất hướng xử lý, hội đồng `debate_solution` chốt (H4 chỉ khi gọi Lead); code, AI review, mở MR kèm reviewer; hội đồng `debate_code` chốt (H6 chỉ khi gọi reviewer); merge xong status `Need test`, QA Runner tự chạy; hội đồng `debate_test` chốt (H8 chỉ khi gọi tester); gói bằng chứng, `g_evidence` chỉ dừng khi thiếu.
- Gate có 4 mode: `trigger` (người bấm Run, tự qua khi cờ manual tắt), `approval` (người duyệt), `checkpoint` (tự qua theo `auto_when`, không thì chờ người), `escalation` (tự qua khi hội đồng debate đồng thuận, không thì chờ người). UI chọn nút theo mode.
- Node `type: debate` export với `kind: debate`, `panel` (agent, lens, reserve, when), `judge`. Khi chờ người ở cổng escalation, `waitingNote` có lý do hội đồng gọi người; `ProjectRun.escalation` là danh sách lý do.
- `sets_status` (`todo`, `in_progress`, ...) được đổi sang nhãn hiển thị (`Todo`, `In progress`, ...).
- `RunState.nodeStates[id]`: `pending | running | waiting | done | failed`. Node chờ người có `status: waiting`, `currentNode`, `waitingFor` (GitHub login), `waitingNote`.
- **Label `need: confirm`.** Engine gắn label này lên issue khi task dừng ở cổng người (không tính nút bấm Run) và gỡ khi người đã chốt. API trả `Issue.needsConfirm` và `RunState.confirm` = `{gate, question, reasons[], points[{id, target, claim, severity, suggestion}], summary, recommendation, draft}`. UI chỉ hiện khối "Agent cần bạn chốt" (sửa `draft` rồi gửi kèm quyết định) khi có `confirm`; không có thì agent tự chạy, không hiện nút.
- `RunStep.subagents[]`: các sub-agent một agent sinh ra (tên, trạng thái, tóm tắt). Server đẩy `snapshot` mỗi khi sub-agent đổi trạng thái.
- Quyền: server kiểm tra `actor` đúng người được chờ (`waitingFor`).
