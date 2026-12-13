# Workspace (web)

Giao diện cho AI Delivery Squad. Agent và sub-agent làm việc chính, người chỉ bấm Run, duyệt ở các cổng và bắt lỗi cơ bản.

- **Workspace**: nhiều workspace, mỗi workspace bắt buộc gắn một repo git qua SSH (deploy key). Vào workspace nào chỉ thấy task của repo đó.
- Trong workspace: **My Tasks** (việc cần bạn duyệt, agent đang làm), **Task & Bug**, **Task Detail** (sơ đồ workflow sống, sub-agent, log, timeline, artifact, chạy thử project), **PM Overview**, **Repo & thành viên**.

## Chạy

Có hai bản:

| Bản | Lệnh | Đăng nhập | Dữ liệu |
|---|---|---|---|
| **Thật** | `npm run dev` / `npm run build` | Bắt buộc đăng nhập GitHub, rồi hiện các repo bạn có quyền | Server `server/` (cần chạy `uvicorn server.app:app --port 8080`) |
| **Demo** | `npm run dev:demo` / `npm run build:demo` (ra `dist-demo/`) | Không, chọn người ở thanh trên | Mock trong trình duyệt, không cần server |

```bash
cd web
npm install
npm run dev:demo     # bản demo: http://localhost:5173, mock API + dữ liệu mẫu
npm run dev          # bản thật: cần server và OAuth App GitHub (xem dưới)
```

### Đăng nhập GitHub (bản thật)

1. Tạo OAuth App trên GitHub (Settings → Developer settings → OAuth Apps). Callback URL: `http://localhost:5173/api/auth/github/callback` (hoặc `<ADS_PUBLIC_URL>/api/auth/github/callback`).
2. Chạy server với `GITHUB_CLIENT_ID`, `GITHUB_CLIENT_SECRET`, và `ADS_PUBLIC_URL` (mặc định `http://localhost:5173`).
3. Mở web: chưa đăng nhập thì chỉ thấy trang đăng nhập. Đăng nhập xong thấy trang Workspace: workspace đã có, và các repo bạn có quyền.
4. Chưa có workspace: bấm **Bật workspace** ở repo bạn có quyền ghi, gán role cho collaborator. Bạn thành PM và là người duy nhất sửa role, tắt workspace. Workspace lưu ở server (SQLite), mỗi repo chỉ bật được một lần.
5. Người khác là collaborator của repo trên GitHub, đăng nhập bằng GitHub của họ, sẽ thấy workspace đó. Người thao tác ở mọi cổng luôn là người đang đăng nhập.
6. PM mở workspace, tải tài liệu yêu cầu ở mục **Tài liệu và yêu cầu** và bấm **Chạy flow dự án**: agent debate yêu cầu, chờ H1, Tech Lead chia task, chờ H2, rồi tạo issue trên GitHub và giao dev.
7. Agent giả không ghi gì lên repo thật. Chỉ khi chạy Claude thật (`ADS_RUNNER=claude`) engine mới ghi issue, PR lên repo bằng token của người bật workspace.

Server chưa có `GITHUB_CLIENT_ID` thì chạy chế độ thử không đăng nhập (UI hiện thanh cảnh báo).

### Bản demo

Dùng ô **Đăng nhập với** trên thanh trên để đổi người và role (Dev, Tester, Lead, PM). Nút **Reset dữ liệu mẫu** đưa mọi thứ về ban đầu.

Workspace không tạo bằng tay: PM kết nối git một lần (GitHub App hoặc token để liệt kê repo, SSH key chung để agent clone và push), rồi mỗi người chỉ thấy repo mình là collaborator. Repo nào SSH key vào được thì PM bấm **Bật workspace** và gán role từng thành viên; chỉ PM tạo workspace mới sửa được role (trang **Repo & thành viên**). Bản mock đã kết nối sẵn org `demo-org`, có 2 workspace mẫu (Tính thuế TNCN, Cổng nhân sự) và vài repo chưa bật.

Thử nhanh một vòng trong workspace Tính thuế: đăng nhập `An` → mở #113 → **Run Dev Agent** → **Accept code** → đổi sang `Bình` → **Approve PR** → đổi sang `Dũng · Tester` → **Run QA Runner** → **Pass hết** hoặc **Xác nhận bug** (tạo Bug issue mới, issue gốc chờ bug Done).

## Nối backend ở địa chỉ khác

```bash
API_TARGET=http://localhost:8080 npm run dev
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
