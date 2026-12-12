# Workspace (web)

Giao diện cho AI Delivery Squad. Agent và sub-agent làm việc chính, người chỉ bấm Run, duyệt ở các cổng và bắt lỗi cơ bản.

- **Workspace**: nhiều workspace, mỗi workspace bắt buộc gắn một repo git qua SSH (deploy key). Vào workspace nào chỉ thấy task của repo đó.
- Trong workspace: **My Tasks** (việc cần bạn duyệt, agent đang làm), **Task & Bug**, **Task Detail** (sơ đồ workflow sống, sub-agent, log, timeline, artifact, chạy thử project), **PM Overview**, **Repo & thành viên**.

## Chạy

```bash
cd web
npm install
npm run dev          # http://localhost:5173, dùng mock API + dữ liệu mẫu
```

Dùng ô **Đăng nhập với** trên thanh trên để đổi người và role (Dev, Tester, Lead, PM). Nút **Reset dữ liệu mẫu** đưa mọi thứ về ban đầu.

Workspace không tạo bằng tay: PM kết nối git một lần (GitHub App hoặc token để liệt kê repo, SSH key chung để agent clone và push), rồi mỗi người chỉ thấy repo mình là collaborator. Repo nào SSH key vào được thì PM bấm **Bật workspace** và gán role từng thành viên; chỉ PM tạo workspace mới sửa được role (trang **Repo & thành viên**). Bản mock đã kết nối sẵn org `demo-org`, có 2 workspace mẫu (Tính thuế TNCN, Cổng nhân sự) và vài repo chưa bật.

Thử nhanh một vòng trong workspace Tính thuế: đăng nhập `An` → mở #113 → **Run Dev Agent** → **Accept code** → đổi sang `Bình` → **Approve PR** → đổi sang `Dũng · Tester` → **Run QA Runner** → **Pass hết** hoặc **Xác nhận bug** (tạo Bug issue mới, issue gốc chờ bug Done).

## Nối backend thật

```bash
VITE_API_MODE=http API_TARGET=http://localhost:8080 npm run dev
```

Hợp đồng API: [`docs/workspace-api.md`](../docs/workspace-api.md). Kiểu dữ liệu: `src/api/types.ts`.

## Cấu trúc

```
src/api/types.ts          hợp đồng dữ liệu + interface WorkspaceApi
src/api/workflow.ts       bản sao workflows/task.yaml cho UI
src/api/mock/             mock engine (giả lập LangGraph: node, interrupt ở cổng, SSE) + dữ liệu mẫu
src/api/httpClient.ts     client gọi FastAPI
src/pages/                MyTasks, Issues, TaskDetail, Overview
src/components/           WorkflowDiagram, Panels (log, timeline, artifact, chạy thử), bảng task
```
