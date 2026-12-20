# AI Delivery Squad

Hệ thống agent tự động hoá việc giao phần mềm, từ tài liệu khách hàng tới issue Done trên GitHub. **Agent làm việc chính, con người chỉ duyệt và bắt lỗi cơ bản.**

Bản chốt flow và agent (có sơ đồ): [AI Delivery Squad: Bản chốt flow và agent](https://claude.ai/artifact/NHa2XVfTsVPmwCL1n3MRtg). README này tóm tắt bản chốt đó và trỏ vào code.

> **Flow tự động (14/12/2026):** người bấm chạy một lần, **hội đồng agent tự debate** để chốt yêu cầu, kế hoạch, hướng xử lý, code và kết quả test; người chỉ được gọi khi debate không tự chốt được. Cuối mỗi task, evidence (ảnh, JSON, file test case, link MR) được đẩy lên git và **Lead review rồi approve thì task mới Done**: đầu ra cuối luôn là người. Xem mục 2 và [docs/DYNAMIC_WORKFLOW.md](docs/DYNAMIC_WORKFLOW.md).

> **Một dự án (19/12/2026):** hệ thống chỉ chạy một dự án, gắn với một repo, khai trong file cấu hình (`ADS_PROJECT_FILE`). Không có trang tạo hay chọn repo/workspace. Dự án mới thì đổi file cấu hình: cùng workflow, cùng agent và skill.

**Đọc tiếp:**
- [docs/DYNAMIC_WORKFLOW.md](docs/DYNAMIC_WORKFLOW.md): flow tự động bằng hội đồng debate, luật khi nào gọi người, gói bằng chứng.
- [docs/DECISIONS.md](docs/DECISIONS.md): mọi quyết định đã chốt, theo thứ tự. Đọc trước khi làm tiếp.
- [docs/AGENTS_AND_SKILLS.md](docs/AGENTS_AND_SKILLS.md): mô tả từng agent và skill, sinh từ YAML bằng `python -m src.registry catalog > docs/AGENTS_AND_SKILLS.md`.
- [docs/ENGINE.md](docs/ENGINE.md): engine là gì, cách chạy, thao tác git khi chạy thật.
- [docs/SKILL_SYSTEM.md](docs/SKILL_SYSTEM.md): cách khai báo agent, skill, workflow.
- [docs/SHARED_KIT.md](docs/SHARED_KIT.md): bộ đồ nghề dùng chung `src/kit/` (prompt cache theo khối, JSON gọn, bản đồ repo) để đỡ tốn token.
- [docs/KNOWLEDGE_GRAPH.md](docs/KNOWLEDGE_GRAPH.md): knowledge graph dự án `src/kg/`: docs, code, REQ/US/TASK... lưu SQLite, agent tra qua MCP thay vì đọc cả file.

---

> **Quy tắc branch:** mọi task tách từ `develop`, PR về `develop`; mỗi ngày CI tự release `develop` vào `main`. Chi tiết: [docs/BRANCHING.md](docs/BRANCHING.md).

## Chạy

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

---

## 1. Nguyên tắc nền

- **Agent làm việc chính.** Phân tích, viết yêu cầu, thiết kế, chia task, viết test, code, review, chạy test và log bug đều do agent làm.
- **Agent tự debate, người chỉ chốt khi cần.** Mỗi kết quả quan trọng qua một hội đồng agent và trọng tài độc lập. Đồng thuận thì tự đi tiếp; các cổng H1, H2, H4, H6, H8 chỉ hỏi người khi hội đồng không tự chốt được (luật `autonomy` của dự án). Cuối task Lead review evidence trên git và approve ở H11 (luôn là người). H9 vẫn luôn là người quyết.
- **Agent có thể chia việc cho sub-agent.** Ví dụ QA Runner chạy song song từng test case. Quyền của sub-agent không được rộng hơn agent cha.
- **Kiểm tra độc lập.** Agent kiểm tra (A8 Review, A9 QA Runner) chỉ được đọc và chạy model khác với Dev Agent. Người review luôn khác người code.
- **Done do tool chốt.** Issue chỉ đóng khi lần chạy test gần nhất pass hết, không dựa vào lời agent.
- **Agent chỉ thao tác qua MCP.** Agent AI đọc rules, skills và gọi tool (repo, git, GitHub) qua MCP server `mcp/`. Server chỉ mở đúng tool trong `tools_allowed` của agent, chặn push lên `main`/`develop` và ghi log mọi lần gọi. Workflow không đổi: MCP là cách agent làm việc *bên trong* mỗi bước, không phải một bước mới. Chi tiết: [mcp/README.md](mcp/README.md).

---

## 2. Flow

Flow tự động: **người bấm chạy một lần, hội đồng agent tự debate và tự chốt; người chỉ được gọi khi cần, và Lead duyệt evidence cuối mỗi task.** Chi tiết luật và code: [docs/DYNAMIC_WORKFLOW.md](docs/DYNAMIC_WORKFLOW.md).

Mỗi **hội đồng debate** gồm các agent phản biện theo góc nhìn riêng, agent đề xuất bảo vệ, và trọng tài độc lập A11 chấm. Đồng thuận thì flow tự đi tiếp. Revise thì agent đề xuất tự sửa rồi debate lại. Escalate thì tới cổng người, kèm lý do.

### 2.1. Giai đoạn dự án (chạy một lần cho mỗi version tài liệu)

| # | Bước | Ai làm | Người |
|---|---|---|---|
| 1 | Tải tài liệu, bấm chạy flow dự án | PM | **Bấm một lần** |
| 2 | Đọc tài liệu (docx, xlsx, md, txt) thành Markdown, phân tích phạm vi, trích BR, viết user story và AC | W1, A1, A2 | |
| 3 | **Hội đồng yêu cầu**: PM (phạm vi), QA Designer (test được), Tech Lead (khả thi), BA bảo vệ | debate | |
| 4 | Gộp bộ yêu cầu, kèm điểm còn mở | A1 | |
| 5 | H1 · PM chốt yêu cầu | escalation | Chỉ khi hội đồng gọi |
| 6 | Data dictionary, thiết kế, data model, API, chia task | A2, A3 | |
| 7 | **Hội đồng kế hoạch**: Dev (khả thi), PM (phạm vi), QA (test được), Review bảo mật dự bị, Tech Lead bảo vệ | debate | |
| 8 | H2 · Lead chốt kế hoạch | escalation | Chỉ khi hội đồng gọi |
| 9 | Lập release, tạo issue, chia việc; **task tự chạy** | A1, W2, W3 | |

### 2.2. Giai đoạn task (mỗi issue một luồng, tự chạy)

Sơ đồ khối (UI vẽ đúng các khối này: khối ⚖ là hội đồng debate, bấm vào để đọc biên bản; khối vàng là chỗ có thể dừng chờ người):

```mermaid
flowchart LR
    classDef debate fill:#ece8fc,stroke:#4b33b8,color:#4b33b8
    classDef human fill:#fff3d6,stroke:#b77900,color:#6b4a00
    classDef agent fill:#e4f4e8,stroke:#1d8a3a,color:#156b2c
    S[Bắt đầu<br/>test case, H3 tự chạy]:::agent --> C[Checkpoint<br/>A5 đề xuất hướng xử lý]:::agent
    C --> D1{{⚖ Debate hướng xử lý}}:::debate
    D1 -- cần sửa --> C
    D1 -- đồng thuận --> T[Viết test → Code → Review]:::agent
    D1 -. gọi người .-> H4[H4 · Lead chốt]:::human --> T
    T --> SP[Kéo develop mới nhất<br/>vào branch]:::agent --> MR[Mở / cập nhật MR]:::agent --> D2{{⚖ Debate code}}:::debate
    SP -- xung đột --> T
    D2 -- cần sửa --> T
    D2 -. gọi người .-> H6[H6 · Reviewer chốt]:::human
    D2 -- đồng thuận --> ST[Kéo develop mới nhất<br/>assign tester]:::agent
    H6 --> ST
    ST -- xung đột --> T
    ST --> RT[QA Runner chạy test<br/>trên branch đã bằng develop]:::agent --> F1{Branch tụt develop?}:::agent
    F1 -- tụt: Change request trên MR --> SP
    F1 -- bằng --> D3{{⚖ Debate kết quả test}}:::debate
    D3 -. gọi người .-> H8[H8 · Tester chốt]:::human
    D3 -- pass --> EV[Evidence: xlsx, ảnh, JSON<br/>đẩy lên git, gửi link]:::agent
    H8 --> EV
    D3 -- bug thật --> BUG[Log bug issue<br/>sửa trên cùng MR]:::agent -- chạy lại từ đầu --> S
    EV --> H11[H11 · Lead duyệt evidence]:::human -- approve --> F2{Branch tụt develop?}:::agent
    F2 -- tụt: Change request trên MR --> SP
    F2 -- bằng --> CI[Chờ CI xanh rồi merge]:::agent --> DONE([Done: đóng bug, rồi issue gốc]):::agent
    CI -- CI đỏ --> T
    H11 -- change request: test lại, bug thì log bug --> RT
```

![Sơ đồ workflow task trên UI: khối debate màu tím, task đang dừng ở H6](docs/img/workflow-task.png)

Bấm khối ⚖ để đọc biên bản hội đồng (từng vòng, agent đồng ý hay phản đối, điểm nêu ra, trọng tài kết luận):

![Biên bản hội đồng debate code](docs/img/debate-minutes.png)

Lead duyệt evidence nhiều task một lượt; PM Overview đo hiệu quả tự động hoá:

![Trang Duyệt evidence của Lead](docs/img/evidence-review.png)
![Hiệu quả tự động hoá](docs/img/automation-metrics.png)


| # | Bước | Ai làm | Trạng thái issue | Người |
|---|---|---|---|---|
| 1 | Viết test case từ AC | A4 QA Designer | Todo | |
| 2 | H3 · Task tự chạy (`manual_task_start: true` để dev bấm Run như cũ) ● kiểm version | engine | | Không |
| 3 | Đề xuất hướng xử lý: cách làm, file đụng tới, rủi ro (chỉ đọc code) | A5 Solution Agent | In progress | |
| 4 | **Hội đồng hướng xử lý**: Tech Lead, QA Designer, Review (chỉ khi impact cao), Solution bảo vệ | debate | | |
| 5 | H4 · Lead chốt hướng xử lý ● kiểm version | escalation | | Chỉ khi hội đồng gọi |
| 6 | Case hồi quy, viết test tự động (phải fail trước), code tới khi pass (không sửa test), self-review, soát bảo mật và chất lượng test, AI review | A4, A6, A7, A8 | | |
| 7 | Kéo `develop` mới nhất vào branch (xung đột thì A7 tự gộp), mở hoặc cập nhật MR (`Refs #issue`), assign dev, add reviewer khác người code | W2 GitHub Sync | In review | |
| 8 | **Hội đồng code review**: Tech Lead, Review Agent, QA dự bị, Dev Agent bảo vệ. Revise thì A7 tự sửa và push lên cùng MR | debate | | |
| 9 | H6 · Reviewer chốt MR ● kiểm version | escalation | | Chỉ khi hội đồng gọi |
| 10 | **Chưa merge.** Kéo `develop` mới nhất vào branch, assign tester (xung đột thì A7 tự gộp) | W2 | Need test | |
| 11 | H7 · QA tự chạy (`manual_test_start: true` để tester bấm Run) | engine | | Không |
| 12 | Pull branch, chạy test case, chụp màn hình khoanh chỗ được test, kiểm lại bug đã sửa. Rồi kiểm branch còn bằng `develop`: tụt thì Change request trên MR, quay lại bước 7 | A9 QA Runner, W2 | Testing | |
| 13 | **Hội đồng kết quả test**: QA Runner; có case fail thì thêm Dev và QA Designer cãi lỗi ở code hay ở test case | debate | | |
| 14 | H8 · Tester chốt kết quả test. Đồng thuận "bug thật" thì tự log bug issue, sửa trên cùng MR của task (chưa merge), MR link tới bug | escalation | | Chỉ khi hội đồng gọi |
| 15 | Xuất xlsx test case (cột Evidence nhúng ảnh) | W4 | | |
| 16 | **Evidence**: MR, commit, test tự động, AC → test, ảnh, xlsx, kết luận debate, `evidence.json`; đẩy lên branch `evidence/<TASK-ID>`, link post lên issue | W4 | | |
| 17 | **H11 · Lead duyệt evidence**: mở link trên git, approve thì merge; thiếu thì chạy lại test | approval | | **Luôn luôn** |
| 17b | Kiểm branch còn bằng `develop` (tụt thì trả về bước 7), **chờ CI xanh rồi merge vào `develop`**. CI đỏ: Dev Agent sửa trên cùng MR | W2 | | |
| 18 | Chốt Done: tool kiểm test pass hết, đóng bug trước, issue gốc sau cùng ● kiểm version | W2 | Done | |

**Khi người được gọi (H1, H2, H4, H6, H8, H9, H11):** issue gắn label `need: confirm` và người cần chốt được **mention trên GitHub**. Màn hình hiện lý do hội đồng gọi người và biên bản debate. A8 soạn sẵn nội dung review. Người sửa rồi bấm **Submit** theo format chung: dòng `Kết quả: Approve | Change request | Reject` (Reject chỉ ở H9), sau đó `Nội dung:`. Change request mở một lượt debate mới, hội đồng nghe góp ý của người.

**Luật gọi người** (`autonomy` trong cấu hình dự án): hết `debate_max_rounds` vòng vẫn còn điểm chặn; độ tin cậy dưới `min_confidence` (0.7); rủi ro thuộc `escalate_risk` (high); còn agent phản đối ở vòng cuối; trọng tài đề nghị; hoặc cổng nằm trong `always_human`.

**GitHub là nguồn sự thật:** hướng xử lý, biên bản từng hội đồng, kết quả review, quyết định ở cổng, kết quả test, file xlsx và gói bằng chứng đều được post thành comment lên issue hoặc MR (`post_to` trên node, code ở `src/workers/github_comments.py`).

**Vòng sửa:**
- Hội đồng kết luận revise: agent đề xuất tự sửa (A2, A3, A5 hoặc A7) rồi debate lại, không cần người.
- AI review thấy lỗi chặn trước khi tạo MR: A7 sửa tiếp.
- Hội đồng test kết luận bug thật: W2 log bug link issue gốc, A5 phân tích root cause, đề xuất lại, đi lại toàn bộ.
- **H9:** vòng code hoặc vòng bug quá giới hạn thì issue gắn label `blocked` (đỏ) trên GitHub và chờ Lead. Lead cho chạy tiếp hoặc đổi hướng thì agent làm lại từ Checkpoint và gỡ label; muốn bỏ task thì Lead đóng issue. Flow không có node Blocked. Luôn là người.

### 2.3. Khi khách cập nhật tài liệu giữa chừng

Tài liệu mới chỉ có hiệu lực sau khi PM hoặc BA duyệt change request. Ví dụ đang làm theo v1, khách gửi bản mới thành v2:

1. **PM tải tài liệu mới lên dự án.** W1 đọc thành v2, lưu song song, v1 vẫn là baseline.
2. A1, A2 so v2 với v1, lập **change request**: story thêm, sửa, bỏ, và task nào bị ảnh hưởng. **Hội đồng change request** (BA, Tech Lead, QA dự bị, PM bảo vệ) debate.
3. **H1 · PM hoặc BA chốt change request** khi hội đồng gọi người (khách đổi phạm vi thường là quyết định kinh doanh): duyệt hết, duyệt một phần, hoặc hoãn (giữ v1).
4. A2 sửa user story và AC, A3 sửa thiết kế và danh sách task theo v2.
5. W2 đặt v2 làm baseline, ghi version lên mọi issue, gắn cờ "đổi tài liệu" cho task bị ảnh hưởng.

Task có cờ xử lý theo trạng thái, task khác chạy tiếp:

| Trạng thái | Xử lý |
|---|---|
| Story mới | A3 chia task, W2 tạo issue, W3 chia việc, đi flow task từ đầu |
| Todo | A4 cập nhật test case, W2 ghi v2 lên issue |
| In progress → Testing | Dừng luồng, A5 đề xuất lại theo v2, hội đồng hướng xử lý debate lại, Lead chỉ chốt ở H4 khi hội đồng gọi. Code cũ giữ trên branch để dùng lại |
| Done | Không mở lại. W2 tạo task change request mới link issue cũ |
| Story bị bỏ | Chưa Done: W2 đóng issue, ghi lý do. Đã Done: tạo task gỡ tính năng |

**Điểm kiểm version** (tool tự kiểm, không cần người) nằm ở H3, H4, H6 và Done. Issue có cờ thì dừng; nhờ vậy code theo bản cũ không bị merge và issue theo bản cũ không bị đóng.

---

## 3. Agent và worker

| Mã | Tên | File | Việc chính | Quyền | Model |
|---|---|---|---|---|---|
| A1 | PM Agent | `agents/pm.yaml` | Phân tích phạm vi, phản biện, chốt yêu cầu | Đọc | Suy luận |
| A2 | BA Agent | `agents/ba.yaml` | Viết và sửa user story, AC | Đọc | Suy luận |
| A3 | Tech Lead Agent | `agents/tech_lead.yaml` | Thiết kế, chia task | Đọc | Suy luận |
| A4 | QA Designer | `agents/qa_designer.yaml` | Test case phủ mọi AC | Đọc | Thực thi |
| A5 | Solution Agent | `agents/solution.yaml` | Đề xuất hướng xử lý task cho Lead duyệt | Đọc | Suy luận |
| A6 | Test Writer | `agents/test_writer.yaml` | Test tự động trước khi code, test tái hiện bug | Ghi | Thực thi |
| A7 | Dev Agent | `agents/dev.yaml` | Code cho mọi test pass, sửa bug theo root cause | Ghi | Thực thi |
| A8 | Review Agent | `agents/reviewer.yaml` | Sub-agent review trước khi tạo MR (kèm soát bảo mật và chất lượng test); soạn sẵn review ở mọi cổng người duyệt | Đọc | Verifier |
| A9 | QA Runner | `agents/qa_runner.yaml` | Chạy test case, chụp màn hình khoanh chỗ được test, viết bug, kiểm lại bug đã sửa | Đọc | Verifier |
| A11 | Debate Moderator | `agents/moderator.yaml` | Trọng tài độc lập của mọi hội đồng debate: kết luận đồng thuận, sửa tiếp hay gọi người | Đọc | Verifier |
| A10 | Skill Coach | `agents/skill_coach.yaml` | Gom lỗi lặp lại sau các lần chạy, đề xuất sửa skill cho H10 duyệt | Đọc | Suy luận |
| W1 | Ingestor | `agents/ingestor.yaml` | Đọc tài liệu thành Markdown | | Không dùng LLM |
| W2 | GitHub Sync | `agents/github_sync.yaml` | Issue, MR, merge, label trạng thái, bug, đóng issue | Ghi | Không dùng LLM |
| W3 | Assigner | `agents/assigner.yaml` | Chia đều task, chọn sẵn reviewer và tester | Ghi | Không dùng LLM |
| W4 | Test Report | `agents/test_reporter.yaml` | Xuất file xlsx test case kèm ảnh; gói bằng chứng cuối task cho người verify | Ghi | Không dùng LLM |
| W5 | Skill Regression | `agents/skill_regression.yaml` | Chạy skill cũ và mới trên ví dụ đã lưu trước H10 | Đọc | Không dùng LLM |

Model: Suy luận là Claude Opus; Thực thi là Claude Sonnet hoặc Gemini Flash; Verifier là model khác họ với Thực thi (ví dụ Gemini Pro). Đổi trong YAML của từng agent và `config/llm_router.py`.

---

## 4. Cách hệ thống được khai báo

Mọi agent, skill và workflow là file khai báo, có validator kiểm tra chéo. Chi tiết: [docs/SKILL_SYSTEM.md](docs/SKILL_SYSTEM.md).

| Lớp | Ở đâu | Là gì |
|---|---|---|
| Contract | `src/contracts/artifacts.py` | Pydantic model cho mọi thứ trao tay giữa các bước, cấm field lạ |
| Skill | `skills/<id>/skill.yaml` + `SKILL.md` | Một việc cụ thể: input, output, các bước, check bắt buộc |
| Agent | `agents/*.yaml` | Ai làm: quyền đọc/ghi, model, skill và tool được dùng |
| Workflow | `workflows/project.yaml`, `workflows/task.yaml`, `workflows/change_request.yaml`, `workflows/task_doc_change.yaml`, `workflows/skill_coach.yaml` | Thứ tự node, cổng người duyệt, vòng lặp có giới hạn |
| Trạng thái | `workflows/statuses.yaml` | Todo, In progress, In review, Need test, Testing, Done và chuyển trạng thái hợp lệ |
| Tool | `config/tools.yaml` | Tool và loại tác động (đọc/ghi) |
| MCP | `mcp/server.py`, `src/mcp_gateway/` | Cổng agent gọi tool: cấp quyền theo `tools_allowed`, chặn đường dẫn và nhánh cấm, ghi log `logs/mcp_audit.jsonl` |
| Check | `src/checks/` | Script kiểm output của skill |
| Worker | `src/workers/` | Code thường cho W1, W2, W3 |
| Rule, tri thức | `rules/`, `knowledge/` | Quy chuẩn và tri thức nạp vào prompt |

Lệnh:

```bash
python -m src.registry validate            # kiểm tra toàn bộ khai báo
python -m src.registry mermaid task        # xuất sơ đồ workflow
python -m src.registry prompt dev implement-task   # xem prompt một agent nhận
python -m pytest tests/test_registry.py tests/test_contracts.py tests/test_ingestor.py tests/test_rules_loader.py
```

---

## 5. Cấu trúc thư mục

```
AI-Delivery-Squad/
├── agents/            # 10 agent AI + 5 worker (YAML)
├── skills/            # 50 skill, mỗi skill có skill.yaml + SKILL.md
├── workflows/         # project, task, task_doc_change, change_request, skill_coach, statuses
├── config/            # file dự án (project.example.yaml, project.demo.yaml), tools.yaml, models.yaml, llm_router.py, settings.py
├── rules/             # quy chuẩn PM, tech lead, code, test, DB, review
├── knowledge/         # kiến trúc tham chiếu, lỗi thường gặp
├── mcp/               # MCP server: agent đọc rules/skills và gọi tool qua đây
├── src/
│   ├── contracts/     # Pydantic contract
│   ├── registry/      # loader, validator, export, prompt builder, CLI
│   ├── checks/        # script kiểm output skill
│   ├── workers/       # ingest, assign, github_ops, github_comments, skill_regression
│   ├── engine/        # chạy workflow bằng LangGraph, runner Claude, Agent SDK, preflight; xem docs/ENGINE.md
│   ├── kit/           # phần dùng chung để đỡ tốn token: prompt theo khối, JSON gọn, bản đồ repo; xem docs/SHARED_KIT.md
│   ├── kg/            # knowledge graph dự án: docs, code, artifact -> SQLite, tool kg_* cho agent; xem docs/KNOWLEDGE_GRAPH.md
│   ├── mcp_gateway/   # lõi MCP: quyền, log, thực thi tool, cấu hình Agent SDK
│   ├── ingestor.py    # đọc text, docx, xlsx
│   └── utils/         # rules_loader
├── docs/              # DECISIONS, AGENTS_AND_SKILLS, ENGINE, SKILL_SYSTEM, project-api
├── samples/           # tài liệu mẫu docx, xlsx
├── server/            # FastAPI: đăng nhập GitHub, dự án duy nhất (khai trong file cấu hình), gọi engine
├── web/               # UI theo role (bản thật gọi server, bản demo dùng mock)
└── tests/
```

---

## 6. Cấu hình (`.env`)

Xem `.env.example` và mục **Chạy** ở đầu README. Biến cho server và chạy thật: `GITHUB_CLIENT_ID`, `GITHUB_CLIENT_SECRET`, `ADS_PUBLIC_URL`, `ADS_PROJECT_FILE`, `GITHUB_TOKEN` (không bắt buộc), `ADS_RUNNER`, `ADS_BUDGET_USD`, `ADS_TEST_COMMAND`, `ADS_BASE_BRANCH`. Biến của router cũ: `ORCHESTRATOR_PROVIDER`, `WORKER_PROVIDER`, `ANTHROPIC_API_KEY`, `GEMINI_API_KEY`, tên model, `TARGET_LANGUAGES`, `DATABASE_ENGINE`, `MIGRATION_TOOL`, `ENABLE_FALLBACK`. Tên dự án, repo, thành viên và role khai trong file dự án (`ADS_PROJECT_FILE`, chép từ `config/project.example.yaml`; chế độ demo/local dùng `config/project.demo.yaml`).

---

## 7. Lộ trình

- [x] Đọc tài liệu (text, docx, xlsx), LLM router có fallback, rules loader.
- [x] Hệ thống khai báo agent, skill, workflow, contract và validator kiểm tra chéo.
- [x] Flow dự án và flow task theo bản chốt: H1 đến H9, Need test, Lead duyệt hướng xử lý, sub-agent review trước khi tạo MR, MR có sẵn reviewer khác người code, bỏ H5.
- [x] **Flow tự động**: 6 hội đồng debate (yêu cầu, kế hoạch, hướng xử lý, code, test, change request), cổng chỉ hỏi người khi cần, gói bằng chứng cuối task. Xem [docs/DYNAMIC_WORKFLOW.md](docs/DYNAMIC_WORKFLOW.md).
- [x] Khai báo version tài liệu và change request (workflow `change_request`, `task_doc_change`, worker gắn cờ issue).
- [x] Bộ skill đầy đủ cho mọi agent (50 skill) kèm check, và vòng cải thiện skill A10, W5, H10.
- [x] **Engine bước 1**: LangGraph chạy workflow YAML với agent giả, dừng ở cổng, duyệt bằng lệnh. Thử: `python -m src.engine demo`. Xem [docs/ENGINE.md](docs/ENGINE.md).
- [x] **Server nối UI với engine** (agent giả): `uvicorn server.app:app --port 8080` và `npm run dev`. Xem mục 6c của [docs/ENGINE.md](docs/ENGINE.md).
- [x] Chuẩn bị chạy thật: runner Claude, trần chi phí, lệnh `estimate` và `preflight`, GitHub thật, Agent SDK + MCP cho agent viết code, duyệt H1, H2 trên UI. Xem mục 6d của [docs/ENGINE.md](docs/ENGINE.md).
- [x] Đăng nhập GitHub, dự án thật (repo và role trong file dự án, collaborator vào chung), thao tác git (label, branch, issue, PR, merge, bug), PM tải tài liệu chạy flow dự án, loading khi chờ agent.
- [x] **Knowledge graph dự án**: docs, registry, code, artifact engine lưu SQLite, agent hỏi qua `kg_search`, `kg_explain`, `kg_read`, `kg_impact`, `kg_path`. Xem [docs/KNOWLEDGE_GRAPH.md](docs/KNOWLEDGE_GRAPH.md).
- [ ] Chạy thật lần đầu trên repo thử.
- [x] UI theo role chạy trên mock API (xem mục 8).
- [x] **Thu gọn về một dự án** (19/12/2026): bỏ nhiều workspace, nhiều repo và trang tạo/chọn repo; dự án mới thì đổi file cấu hình, dùng nguyên workflow. Xem [docs/DECISIONS.md](docs/DECISIONS.md) mục 9.

---

## 8. UI theo role

Thư mục [`web/`](web/README.md) chứa UI của dự án đang chạy: My Tasks theo role, danh sách Task & Bug, Task Detail với sơ đồ workflow đang chạy tới agent nào, PM Overview, Duyệt evidence và Repo & thành viên. Chạy `cd web && npm install && npm run dev` (bản thật) hoặc `npm run dev:demo` (bản demo). Hợp đồng với backend ở [`docs/project-api.md`](docs/project-api.md).
