# Workspace (web)

Giao diện theo role cho AI Delivery Squad: **My Tasks**, **Task & Bug**, **Task Detail** (sơ đồ workflow sống, log, timeline, artifact, chạy thử project) và **PM Overview**.

## Chạy

```bash
cd web
npm install
npm run dev          # http://localhost:5173, dùng mock API + dữ liệu mẫu
```

Dùng ô **Đăng nhập với** trên thanh trên để đổi người và role (Dev, Tester, Lead, PM). Nút **Reset dữ liệu mẫu** đưa mọi thứ về ban đầu.

Thử nhanh một vòng: đăng nhập `An · Dev` → mở #113 → **Run Dev Agent** → **Accept code** → đổi sang `Bình` → **Approve PR** → đổi sang `Dũng · Tester` → **Run QA Runner** → **Pass hết** hoặc **Xác nhận bug** (tạo Bug issue mới, issue gốc chờ bug Done).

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
