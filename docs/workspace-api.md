# Workspace API (hợp đồng giữa `web/` và `server/`)

Nguyên tắc: **agent và sub-agent làm việc chính** (phân tích, viết code, review, test). Người chỉ bấm Run, duyệt ở các cổng và bắt lỗi cơ bản. UI vì vậy xoay quanh "việc cần bạn duyệt" và "agent đang làm tới đâu".

Workspace (`web/`) nói chuyện với backend qua `WorkspaceRegistry` và `WorkspaceApi` trong
[`web/src/api/types.ts`](../web/src/api/types.ts). Hai bản cài:

| Chế độ | Bật bằng | Ghi chú |
|---|---|---|
| `mock` (mặc định) | không cần gì | Engine giả lập LangGraph trong trình duyệt, 2 workspace mẫu, lưu localStorage |
| `http` | `VITE_API_MODE=http` | Gọi FastAPI ở `/api` (Vite proxy sang `API_TARGET`, mặc định `http://localhost:8080`) |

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
| POST | `/issues/:n/run` | `{actor}` | Cổng trigger `dev_run` / `tester_run` |
| POST | `/issues/:n/gates/:nodeId` | `{text, actor, decision?}` | Submit nhận xét. Backend đọc dòng đầu bằng `parse_decision` (`Approve`/`Duyệt`, `Change request`/`Yêu cầu sửa`, `Reject`/`Dừng`; Reject chỉ ở `escalate`), lưu toàn bộ text vào `GateDecision.comment`. Không có từ khoá thì trả 400 |
| PUT | `/issues/:n/reviewer` | `{reviewer, actor}` | Dev được assign đổi reviewer trước H6 |
| POST | `/issues/:n/gates/:nodeId/check` | `{actor}` → `{draft}` | Mọi cổng duyệt (assist `draft-gate-review` của reviewer A8, đầu vào `GateContext`, đầu ra `GateReviewDraft.text`): Review Assistant đọc nội dung cổng và viết nhận xét. Dòng đầu là `Approve` hoặc `Change request`. UI hiện nhận xét trong ô lớn, người đọc rồi bấm Submit: UI đọc từ khoá dòng đầu và gửi nguyên text tới `/gates/:nodeId` |
| GET | `/issues/:n/run/events` | SSE `RunEvent`: `snapshot` hoặc `log` | Sơ đồ sống, log |
| POST / DELETE / GET | `/issues/:n/preview` | `PreviewSession` | Chạy thử project từ branch PR, hoặc nhánh mặc định sau merge |
| GET | `/issues/:n/preview/events` | SSE `PreviewSession` | |

## Khớp với engine (thread agent/skill)

- Node id theo `workflows/task.yaml`: `design_tests`, `dev_run`, `propose_solution`, `g_solution_review`, `write_tests`, `implement`, `open_pr`, `g2_dev_accept`, `review_ai`, `request_review`, `g3_peer_review`, `merge`, `tester_run`, `run_tests`, `g4_test_signoff`, `log_bugs`, `close`, `escalate`, `done`, `blocked`.
- Luồng: Solution Agent đề xuất hướng xử lý, Lead duyệt ở H4 (mọi task); mở MR thì assign dev, dev duyệt ở H5; AI review xong mới add reviewer, reviewer duyệt và merge ở H6; merge xong status `Need test` và assign tester.
- Gate có 3 mode: `trigger` (người bấm Run), `approval` (người duyệt), `checkpoint` (tự qua theo `auto_when`, không thì chờ người). UI chọn nút theo mode.
- `sets_status` (`todo`, `in_progress`, ...) được đổi sang nhãn hiển thị (`Todo`, `In progress`, ...).
- `RunState.nodeStates[id]`: `pending | running | waiting | done | failed`. Node chờ người có `status: waiting`, `currentNode`, `waitingFor` (GitHub login), `waitingNote`.
- `RunState.review` (`ReviewPacket`): có khi run đang chờ ở cổng approval. Server dựng từ `shows:` của node: H4 `solution` (SolutionProposal: hướng xử lý, file sẽ đổi kèm lý do, impact, câu hỏi mở), H5 `implementation` + `pull_request` (lệnh test, AC → bằng chứng, link MR; diff xem trên GitHub/GitLab, UI không vẽ lại), H6 `review` + link MR (đạt/không đạt từng mục checklist, lỗi chặn, gợi ý không chặn; không chấm điểm), H7 `test_suite` (test case dạng spec để xem trước khi Run; H4 cũng hiện), H8 `test_run` (TestExecution từng case, `screenshots[]` là ảnh đã khoanh chỗ được test, hiện ở cột Evidence), H9 lịch sử vòng lặp. UI đặt khối này lên đầu trang task, log xuống cuối.
- **Nội dung nằm trên git.** Mọi kết quả node có `post_to` và mọi lần Submit ở cổng đều được engine post thành comment lên issue/MR (`PostedComment {node_id, target, number, comment_url, summary}`). Trang task trong workspace chỉ hiện `ReviewPacket.summary` (≤3 dòng), `ReviewPacket.links[]` (link tới comment/MR) và nút Check/Submit; không vẽ lại bảng chi tiết. `RunState.lastComment.commentUrl` là link comment của lần Submit gần nhất (H5 dùng để mở nhận xét của reviewer).
- Sau H8 Approve, node `export_report` (W4 Test Report) tạo artifact `test_report` có `url` tới file xlsx: sheet "Test case" (ID, AC, Tiêu đề, Kỹ thuật, Ưu tiên, Điều kiện, Các bước, Mong đợi, Thực tế, Kết quả, Bug, Log, Evidence có ảnh nhúng) và sheet "Tổng hợp". File mẫu: `/mnt/project-files/workspace-ui/testcase-mau-107.xlsx`.
- Nhận xét ở cổng có format chung: `Kết quả: Approve | Change request | Reject`, dòng trống, `Nội dung:` rồi chi tiết.
- `RunStep.subagents[]`: các sub-agent một agent sinh ra (tên, trạng thái, tóm tắt). Server đẩy `snapshot` mỗi khi sub-agent đổi trạng thái.
- Quyền: server kiểm tra `actor` đúng người được chờ (`waitingFor`).
