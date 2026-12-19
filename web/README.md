# UI (web)

Giao diện cho AI Delivery Squad. Agent làm việc và tự debate để chốt; người chỉ chốt khi hội đồng leo thang, và Lead duyệt evidence cuối task (trang Duyệt evidence) (xem [docs/DYNAMIC_WORKFLOW.md](../docs/DYNAMIC_WORKFLOW.md)).

- **Một dự án**, gắn với một repo GitHub, khai trong file cấu hình của server (`ADS_PROJECT_FILE`). Không có trang tạo hay chọn repo/workspace.
- Các trang: **My Tasks** (việc cần bạn chốt, agent đang làm), **Task & Bug**, **Task Detail** (sơ đồ workflow sống, sub-agent, log, timeline, artifact, chạy thử project), **PM Overview**, **Duyệt evidence** (Lead), **Repo & thành viên**.

## Chạy

Có hai bản:

| Bản | Lệnh | Đăng nhập | Dữ liệu |
|---|---|---|---|
| **Thật** | `npm run dev` / `npm run build` | Bắt buộc đăng nhập GitHub, rồi vào thẳng dự án | Server `server/` (cần chạy `uvicorn server.app:app --port 8080`) |
| **Demo** | `npm run dev:demo` / `npm run build:demo` (ra `dist-demo/`) | Không, chọn người ở thanh trên | Mock trong trình duyệt, không cần server |

```bash
cd web
npm install
npm run dev:demo     # bản demo: http://localhost:5173, mock API + dữ liệu mẫu
npm run dev          # bản thật: cần server và OAuth App GitHub (xem dưới)
```

### Đăng nhập GitHub (bản thật)

1. Tạo OAuth App trên GitHub (Settings → Developer settings → OAuth Apps). Callback URL: `http://localhost:5173/api/auth/github/callback` (hoặc `<ADS_PUBLIC_URL>/api/auth/github/callback`).
2. Chạy server với `GITHUB_CLIENT_ID`, `GITHUB_CLIENT_SECRET`, `ADS_PUBLIC_URL` (mặc định `http://localhost:5173`) và `ADS_PROJECT_FILE` (file dự án: tên, repo, thành viên theo GitHub login).
3. Mở web: chưa đăng nhập thì chỉ thấy trang đăng nhập. Đăng nhập xong vào thẳng dự án đang chạy.
4. PM đăng nhập lần đầu: server giữ token của PM để agent ghi repo (hoặc đặt `GITHUB_TOKEN`). PM sửa role ở trang **Repo & thành viên**.
5. Thành viên, hoặc collaborator của repo trên GitHub, đăng nhập bằng GitHub của họ là vào được dự án. Người thao tác ở mọi cổng luôn là người đang đăng nhập.
6. PM vào My Tasks, tải tài liệu yêu cầu ở mục **Tài liệu và yêu cầu** và bấm **Chạy flow dự án**: hội đồng agent debate yêu cầu, Tech Lead chia task, hội đồng debate kế hoạch, rồi tạo issue trên GitHub, giao dev và cho task tự chạy. H1, H2 chỉ dừng chờ người khi hội đồng leo thang.
7. Agent giả không ghi gì lên repo thật. Chỉ khi chạy Claude thật (`ADS_RUNNER=claude`) engine mới ghi issue, PR lên repo bằng token của PM (hoặc `GITHUB_TOKEN`).
8. Dự án mới: sửa file dự án (hoặc trỏ `ADS_PROJECT_FILE` sang file khác) rồi khởi động lại server. Workflow giữ nguyên.

Server chưa có `GITHUB_CLIENT_ID` thì chạy chế độ thử không đăng nhập (UI hiện thanh cảnh báo).

### Bản demo

Dùng ô **Đăng nhập với** trên thanh trên để đổi người và role (Dev, Tester, Lead, PM). Nút **Reset dữ liệu mẫu** đưa mọi thứ về ban đầu.

Bản demo có một dự án mẫu (Tính thuế TNCN, repo `demo-org/tax-calculator`). PM sửa role ở trang **Repo & thành viên**.

Bản demo chạy đúng flow mặc định: task và test tự chạy, hội đồng debate tự chốt, chỉ dừng ở chỗ có label `need: confirm`. Mock coi task từ 5 point là rủi ro cao nên hội đồng hướng xử lý gọi Lead chốt (H4) một lần.

Demo từ đầu tới cuối trong dự án Tính thuế, đăng nhập `Tom` (PM, Lead):
1. My Tasks → **Chạy thử với tài liệu mẫu**. Flow dự án tự đi: đọc tài liệu → hội đồng debate yêu cầu → Tech Lead chia task → hội đồng debate kế hoạch → tạo 3 issue.
2. Ba task tự chạy ngay (không ai bấm Run). Task 2 và 3 point đi thẳng tới H11: hướng xử lý, code, review, MR, hội đồng code review, chờ CI rồi merge, QA Runner, hội đồng kết quả test, evidence đẩy lên git. Vào **Duyệt evidence**, approve để Done.
3. Task 5 point dừng ở H4 với label `need: confirm`. Mở task: khối **Agent cần bạn chốt** có câu hỏi, lý do, điểm còn bất đồng và nhận xét soạn sẵn. Sửa nhận xét nếu cần, bấm **Chốt hướng xử lý**: task tự chạy tiếp tới H11.
4. Dòng tài liệu `user_stories.xlsx` đang chờ PM chốt G1 (hội đồng leo thang): chốt xong flow dự án chạy tiếp và tạo thêm issue.

Dữ liệu mẫu có sẵn vài task đang chờ người (#113 ở H4, #109 ở H6, #104 và #105 chờ Lead duyệt evidence) và vài task tự chạy khi mở trang. Nút **Reset dữ liệu mẫu** đưa mọi thứ về ban đầu.

## Nối backend ở địa chỉ khác

```bash
API_TARGET=http://localhost:8080 npm run dev
```

Hợp đồng API: [`docs/project-api.md`](../docs/project-api.md). Kiểu dữ liệu: `src/api/types.ts`.

## Cấu trúc

```
src/api/types.ts          hợp đồng dữ liệu + interface SystemApi (dự án, role) và ProjectApi (trong dự án)
src/api/workflow.ts       bản sao workflows/task.yaml v2 cho UI (nhãn, toạ độ, mock)
src/api/mock/             mock engine (giả lập LangGraph: node, hội đồng debate, cổng escalation, SSE) + dữ liệu mẫu
src/api/httpClient.ts     client gọi FastAPI
src/pages/                MyTasks, Issues, TaskDetail, Overview, EvidenceReview, Settings (Repo & thành viên)
src/components/           WorkflowDiagram, Panels (log, timeline, artifact, chạy thử), bảng task
```
