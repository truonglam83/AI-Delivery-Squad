# UI (web)

Giao diện cho AI Delivery Squad. Agent làm việc và tự debate để chốt; người chỉ chốt khi hội đồng leo thang, và Lead duyệt evidence cuối task (trang Duyệt evidence) (xem [docs/DYNAMIC_WORKFLOW.md](../docs/DYNAMIC_WORKFLOW.md)).

- **Một dự án một lúc**, gắn với một repo GitHub. Chưa có dự án thì hiện trang **Mở dự án** (chọn repo, gán role). Có dự án mới thì kết thúc dự án cũ ở trang **Dự án** rồi mở dự án mới: cùng workflow.
- Các trang: **My Tasks** (việc cần bạn chốt, agent đang làm), **Task & Bug**, **Task Detail** (sơ đồ workflow sống, sub-agent, log, timeline, artifact, chạy thử project), **PM Overview**, **Duyệt evidence** (Lead), **Dự án** (repo, role, kết thúc dự án).

## Chạy

Có hai bản:

| Bản | Lệnh | Đăng nhập | Dữ liệu |
|---|---|---|---|
| **Thật** | `npm run dev` / `npm run build` | Bắt buộc đăng nhập GitHub, rồi vào dự án đang chạy (hoặc mở dự án nếu chưa có) | Server `server/` (cần chạy `uvicorn server.app:app --port 8080`) |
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
3. Mở web: chưa đăng nhập thì chỉ thấy trang đăng nhập. Đăng nhập xong vào thẳng dự án đang chạy.
4. Chưa có dự án: trang **Mở dự án** liệt kê repo bạn có quyền. Chọn repo có quyền ghi, đặt tên, gán role cho collaborator, bấm **Mở dự án**. Bạn thành PM và là người duy nhất sửa role, kết thúc dự án. Dự án lưu ở server (SQLite).
5. Người khác là collaborator của repo trên GitHub, đăng nhập bằng GitHub của họ là vào được dự án. Người thao tác ở mọi cổng luôn là người đang đăng nhập.
6. PM vào My Tasks, tải tài liệu yêu cầu ở mục **Tài liệu và yêu cầu** và bấm **Chạy flow dự án**: hội đồng agent debate yêu cầu, Tech Lead chia task, hội đồng debate kế hoạch, rồi tạo issue trên GitHub, giao dev và cho task tự chạy. H1, H2 chỉ dừng chờ người khi hội đồng leo thang.
7. Agent giả không ghi gì lên repo thật. Chỉ khi chạy Claude thật (`ADS_RUNNER=claude`) engine mới ghi issue, PR lên repo bằng token của người mở dự án.
8. Dự án mới: trang **Dự án** → **Kết thúc dự án** (chỉ người mở dự án), rồi mở dự án mới từ repo khác. Issue, branch, PR cũ trên GitHub giữ nguyên.

Server chưa có `GITHUB_CLIENT_ID` thì chạy chế độ thử không đăng nhập (UI hiện thanh cảnh báo).

### Bản demo

Dùng ô **Đăng nhập với** trên thanh trên để đổi người và role (Dev, Tester, Lead, PM). Nút **Reset dữ liệu mẫu** đưa mọi thứ về ban đầu.

Bản demo có sẵn một dự án mẫu (Tính thuế TNCN, repo `demo-org/tax-calculator`). Muốn thử mở dự án mới: đăng nhập `Tom`, vào trang **Dự án** → **Kết thúc dự án**, rồi chọn một repo mẫu khác (`demo-org/hr-portal`, `demo-org/warehouse`), gán role, mở dự án và bấm **Chạy thử với tài liệu mẫu**: cùng workflow chạy lại từ đầu.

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
src/api/types.ts          hợp đồng dữ liệu + interface SystemApi (dự án đang chạy) và ProjectApi (trong dự án)
src/api/workflow.ts       bản sao workflows/task.yaml v2 cho UI (nhãn, toạ độ, mock)
src/api/mock/             mock engine (giả lập LangGraph: node, hội đồng debate, cổng escalation, SSE) + dữ liệu mẫu
src/api/httpClient.ts     client gọi FastAPI
src/pages/                NewProject (mở dự án), MyTasks, Issues, TaskDetail, Overview, EvidenceReview, Settings (trang Dự án)
src/components/           WorkflowDiagram, Panels (log, timeline, artifact, chạy thử), bảng task
```
