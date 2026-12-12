# Workspace API (hợp đồng giữa `web/` và `server/`)

Workspace (`web/`) chỉ nói chuyện với backend qua interface `WorkspaceApi` trong
[`web/src/api/types.ts`](../web/src/api/types.ts). Hiện có hai bản cài:

| Chế độ | Bật bằng | Ghi chú |
|---|---|---|
| `mock` (mặc định) | không cần gì | Engine giả lập LangGraph ngay trong trình duyệt, dữ liệu mẫu lưu localStorage |
| `http` | `VITE_API_MODE=http` | Gọi FastAPI ở `/api` (Vite proxy sang `API_TARGET`, mặc định `http://localhost:8080`) |

## Endpoint server cần có

| Method | Path | Trả về / Body | Dùng cho |
|---|---|---|---|
| GET | `/api/project` | `ProjectConfig` (repo, members + roles, preview, loopLimit) từ `project.yaml` | Chọn người, role |
| GET | `/api/issues` | `Issue[]` (đọc từ GitHub, label `status: *`, `type: *`, `needs: lead`) | My Tasks, Task & Bug, Overview |
| GET | `/api/issues/:n` | `Issue` | |
| GET | `/api/issues/events` | SSE, mỗi khi danh sách issue đổi | Tự làm mới danh sách |
| GET | `/api/workflows/:id` | `WorkflowDef` dựng từ `workflows/<id>.yaml` | Vẽ sơ đồ Task Detail |
| GET | `/api/issues/:n/run` | `RunState` (từ checkpointer LangGraph) | Task Detail |
| GET | `/api/runs?active=1` | `RunState[]` đang chạy hoặc chờ người | Overview "Agent đang chạy" |
| GET | `/api/project-runs` | `ProjectRun[]` (graph Dự án: ingest, debate, G1, G1b) | My Tasks của PM/BA/Lead |
| POST | `/api/issues/:n/run` | `{actor}` | Nút Run (Dev Agent khi Todo/được yêu cầu sửa, QA Runner khi Ready for test) |
| POST | `/api/issues/:n/gates/:nodeId` | `{decision: approve\|reject, actor, comment?}` | Duyệt G2 / G3 / G4 (resume `interrupt()`) |
| GET | `/api/issues/:n/run/events` | SSE `RunEvent`: `snapshot` (RunState + Issue) hoặc `log` (một dòng) | Sơ đồ sống, log trực tiếp |
| POST / DELETE / GET | `/api/issues/:n/preview` | `PreviewSession` | Chạy thử project từ branch PR (hoặc `main` sau merge) |
| GET | `/api/issues/:n/preview/events` | SSE `PreviewSession` | Log chạy thử |

## Quy ước khớp với engine

- `WorkflowNode.id` trùng id node trong `workflows/task.yaml`; `agent` trùng tên file `agents/<agent>.yaml`.
- `RunState.nodeStates[id]`: `pending | running | waiting | done | failed`. Node đang chờ người có `status: waiting`, `currentNode`, `waitingFor` (GitHub login) và `waitingNote`.
- Mỗi lần một node bắt đầu hoặc kết thúc, server đẩy một `snapshot`. Log của agent đẩy dạng `log` với `nodeId` của node phát ra.
- Quyền: server kiểm tra `actor` là người được giao (dev cho Run Dev Agent và G2, reviewer cho G3, tester cho Run QA Runner và G4).
- Bản sao định nghĩa workflow hiện nằm ở `web/src/api/workflow.ts`. Khi có `/api/workflows/task`, bản đó chỉ còn dùng cho mock.
