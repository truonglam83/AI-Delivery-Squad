# Cài đặt và chạy

Có hai cách chạy. **Demo** để xem giao diện và flow, không cần token, không tốn tiền. **Thật** thì khai repo và thành viên trong file dự án, đăng nhập GitHub, agent Claude làm việc và ghi issue, branch, PR lên repo.

Cài một lần:

```bash
pip install -r requirements.txt
cd web && npm install && cd ..
cp .env.example .env
```

### Chạy nhanh bằng một file

Trên Mac, double-click **`run.command`** trong Finder. Lần đầu nếu macOS chặn, chuột phải → Open. Hoặc mở terminal và gõ `./run.sh`.

File này tự cài thư viện Python (`.venv`) và web nếu còn thiếu, bật server và web cùng lúc, rồi mở trình duyệt. Muốn tắt thì bấm Ctrl+C hoặc đóng cửa sổ terminal.

| Lệnh | Chạy gì |
|---|---|
| `./run.sh` (hoặc `run.command`) | Tự chọn: `.env` có `GITHUB_CLIENT_ID` thì chạy **real**, không có thì chạy **demo** (giống hệt bản demo trên Claude) |
| `./run.sh demo` (hoặc `run-demo.command`) | Như A1: chỉ web, dữ liệu giả |
| `./run.sh local` | Như A2: server và web, agent giả, không cần GitHub, kể cả khi `.env` đã điền. Không có dữ liệu mẫu, người dùng thử khác bản demo |
| `./run.sh real` | Như B: chạy `preflight` trước, rồi bật server và web theo `.env` |

Cần cài sẵn Node.js, Python 3.11 trở lên và git (`brew install node python@3.12`).

### A. Demo

**A1. Chỉ giao diện** (mock trong trình duyệt, không cần server):

```bash
cd web && npm run dev:demo          # http://localhost:5173
```

Chọn người ở ô "Bản demo · đăng nhập với" trên thanh trên để thử từng role. `npm run build:demo` ra bản tĩnh ở `web/dist-demo/`.

**A2. Giao diện + engine Python với agent giả** (không đăng nhập, không ghi repo thật):

```bash
uvicorn server.app:app --port 8080   # terminal 1, để .env trống phần GitHub, ADS_RUNNER=fake-happy
cd web && npm run dev                # terminal 2, http://localhost:5173
```

Server tự tạo dự án mẫu "Tinh thue TNCN (demo)" và chạy sẵn flow dự án; với agent giả, mọi hội đồng đồng thuận nên các issue tự chạy tới H11 và chờ Lead duyệt evidence (trang **Duyệt evidence**). Mở một issue để xem sơ đồ, biên bản debate và gói bằng chứng. Chế độ này dữ liệu nằm chung `.runs/server.sqlite`, đổi file dự án thì xoá file đó trước. Muốn thử thao tác của người: đặt `manual_task_start: true` hoặc thêm cổng vào `autonomy.always_human` trong `config/project.demo.yaml`. Lệnh không cần UI: `python -m src.engine demo`.

### B. Chạy thật

**B1. Chuẩn bị (một lần):**

1. **OAuth App GitHub** (để mọi người đăng nhập): GitHub → Settings → Developer settings → OAuth Apps → New. Homepage `http://localhost:5173`, Callback `http://localhost:5173/api/auth/github/callback`. Lấy Client ID, tạo Client secret.
2. **Claude:** `ant auth login` (hoặc đặt `ANTHROPIC_API_KEY`).
3. Điền `.env`:

```bash
GITHUB_CLIENT_ID="..."
GITHUB_CLIENT_SECRET="..."
ADS_PUBLIC_URL="http://localhost:5173"
ADS_RUNNER="claude"
ADS_BUDGET_USD="15"        # trần chi phí mỗi run
ADS_PROJECT_FILE="config/project.yaml"   # chép từ project.example.yaml: tên, repo, thành viên
```

4. Kiểm tra trước, không tốn token: `python -m src.engine preflight`. Ước tính chi phí: `python -m src.engine estimate --docs <tài liệu...>`.

**B2. Chạy:**

```bash
uvicorn server.app:app --port 8080   # terminal 1
cd web && npm run dev                # terminal 2, mở http://localhost:5173
```

**B3. Dùng:**

1. Mở web → **Đăng nhập bằng GitHub**.
2. Dự án lấy từ file `ADS_PROJECT_FILE` (repo, thành viên và role theo GitHub login). PM đăng nhập lần đầu thì server giữ token của PM để agent ghi repo (hoặc đặt sẵn `GITHUB_TOKEN`), tạo label hệ thống, branch `develop` nếu chưa có, và clone repo. PM sửa role ở trang **Repo & thành viên**.
3. Người khác là thành viên hoặc collaborator của repo đăng nhập GitHub của họ là vào thẳng dự án.
4. PM vào **My Tasks** → **Tài liệu và yêu cầu** → chọn file → **Chạy flow dự án**. Hội đồng agent debate yêu cầu → Tech Lead thiết kế, chia task → hội đồng debate kế hoạch → issue được tạo trên GitHub, giao dev. PM chỉ chốt H1, Lead chỉ chốt H2 khi hội đồng gọi.
5. Task tự chạy: branch `task/TASK-xxx` được tạo và push, agent đề xuất hướng xử lý, hội đồng debate, viết test, code, kéo `develop` mới nhất vào branch, mở PR vào `develop`, hội đồng code review, kéo `develop` mới nhất lần nữa rồi QA Runner chạy test trên branch đó, hội đồng kết quả test, evidence đẩy lên git, Lead duyệt, chờ CI xanh rồi **mới merge**, đóng issue. Có bug thì tạo issue bug và sửa trên cùng MR. Branch tụt `develop` lúc chốt test hay lúc merge thì task bị trả về (comment Change request trên MR) để cập nhật MR và test lại. Người chỉ có việc khi task gắn label `need: confirm`: họ được **mention trên GitHub** và thấy việc ở **My Tasks** (Lead thêm trang **Duyệt evidence**).

Mỗi bước gọi agent hiện vòng xoay, agent chạy nền nên đóng trang cũng không sao.

**Dự án mới:** hệ thống chỉ chạy **một dự án**. Có dự án mới thì chép `config/project.example.yaml` thành file mới (tên, repo, thành viên), trỏ `ADS_PROJECT_FILE` sang đó rồi khởi động lại server. Dự án mới dùng nguyên workflow, agent, skill và luật `autonomy`; dữ liệu run mỗi repo nằm ở file riêng nên không lẫn với dự án cũ.

| Biến | Demo | Thật |
|---|---|---|
| `GITHUB_CLIENT_ID`, `GITHUB_CLIENT_SECRET` | trống | bắt buộc |
| `ADS_PROJECT_FILE` | trống (dùng `config/project.demo.yaml`) | bắt buộc: file dự án có repo và thành viên thật |
| `GITHUB_TOKEN` | trống | không bắt buộc: trống thì dùng token của PM đăng nhập đầu tiên |
| `ADS_RUNNER` | `fake-happy` | `claude` |
| `ADS_BUDGET_USD` | trống | bắt buộc |
| `ADS_TEST_COMMAND` | trống | lệnh chạy test của repo dự án (vd `pytest -q`, `npm test`) để agent viết code tự chạy test |
| web | `npm run dev:demo` (A1) hoặc `npm run dev` (A2) | `npm run dev` |

## Cấu hình (`.env`)

Xem `.env.example` và phần trên. Biến cho server và chạy thật: `GITHUB_CLIENT_ID`, `GITHUB_CLIENT_SECRET`, `ADS_PUBLIC_URL`, `ADS_PROJECT_FILE`, `GITHUB_TOKEN` (không bắt buộc), `ADS_RUNNER`, `ADS_BUDGET_USD`, `ADS_TEST_COMMAND`, `ADS_BASE_BRANCH`. Biến của router cũ: `ORCHESTRATOR_PROVIDER`, `WORKER_PROVIDER`, `ANTHROPIC_API_KEY`, `GEMINI_API_KEY`, tên model, `TARGET_LANGUAGES`, `DATABASE_ENGINE`, `MIGRATION_TOOL`, `ENABLE_FALLBACK`. Tên dự án, repo, thành viên và role khai trong file dự án (`ADS_PROJECT_FILE`, chép từ `config/project.example.yaml`; chế độ demo/local dùng `config/project.demo.yaml`).

---

Quay lại [README](../README.md).
