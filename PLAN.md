> **Lưu ý (13/12/2026):** file này là kế hoạch ban đầu và đã cũ. Xem [README.md](README.md), [docs/DECISIONS.md](docs/DECISIONS.md), [docs/ENGINE.md](docs/ENGINE.md) và [docs/DYNAMIC_WORKFLOW.md](docs/DYNAMIC_WORKFLOW.md) (flow tự động, agent tự debate) cho thiết kế hiện tại. Từ 19/12/2026 hệ thống chỉ chạy **một dự án** (một repo, khai trong `ADS_PROJECT_FILE`), xem [docs/DECISIONS.md](docs/DECISIONS.md) mục 9.

# Master Execution Plan: AI Delivery Squad

Kế hoạch chi tiết từng bước xây dựng hệ thống **AI Delivery Squad (Orchestrator - Workers Engine)** sử dụng LangGraph, Claude Opus/Gemini Pro và Gemini Flash.

---

## Tổng quan tiến độ (Milestone Overview)

- [x] **Phase 0:** Khởi tạo môi trường & Cấu trúc dự án
- [x] **Phase 1:** Module Ingestion (Đọc Text, DOCX, XLSX thuần Python)
- [x] **Phase 2:** Cấu hình & Dynamic LLM Router (Fallback Mechanism)
- [ ] **Phase 3:** Xây dựng Rule Engine & Knowledge Base Mockup
- [ ] **Phase 4:** Định nghĩa Core State (`src/state.py`)
- [ ] **Phase 5:** Xây dựng các Node Agent (Planner, Developer, Reviewer)
- [ ] **Phase 6:** Lắp ráp StateGraph & Vòng lặp phản hồi (Loop & Quality Gate)
- [ ] **Phase 7:** FastAPI Streaming Server & ReactJS Web Dashboard (Visual Flow, Glowing Agents & Logs)
- [ ] **Phase 8:** Code Sandbox Execution & Git Tooling (Nâng cao)

---

## Chi tiết từng Phase & Checklist kiểm thử

### Phase 0: Khởi tạo môi trường & Cấu trúc dự án
*Mục tiêu:* Thiết lập workspace sạch, virtual environment và cấu trúc thư mục chuẩn.

- [x] Tạo virtualenv Python (`python3 -m venv venv`) và kích hoạt (Người dùng đã thực hiện thành công).
- [x] Tạo file `requirements.txt` gồm:
  - `langgraph`, `langchain-core`
  - `langchain-anthropic`, `langchain-google-genai`
  - `anthropic`, `google-genai`
  - `python-docx`, `openpyxl`, `pandas`, `tabulate`
  - `pydantic`, `python-dotenv`
- [x] Tạo file `.env.example`, `.env` và `.gitignore`.
- [x] Tạo cấu trúc thư mục: `config/`, `rules/`, `knowledge/`, `src/nodes/`, `tests/`.
- [x] Tạo tài liệu kiến trúc & cấu trúc chi tiết: `PROJECT_STRUCTURE.md`.

> **Checklist nghiệm thu Phase 0:**
> - [x] Chạy `pip install -r requirements.txt` không gặp xung đột dependency.
> - [x] Kiểm tra import thử nghiệm các package lõi thành công trong terminal.

---

### Phase 1: Module Input Ingestion (`src/ingestor.py`)
*Mục tiêu:* Đọc chính xác 100% nội dung từ text, Word, Excel mà KHÔNG dùng AI/LLM.

- [x] Xây dựng class `InputIngestor`:
  - [x] Phương thức `parse_text(content: str) -> str`: Làm sạch khoảng trắng thừa.
  - [x] Phương thức `parse_docx(file_path: Path) -> str`:
    - Duyệt `paragraphs`, giữ định dạng Heading `#`, `##`, bullet points.
    - Duyệt `tables`, chuyển đổi sang định dạng bảng Markdown.
  - [x] Phương thức `parse_xlsx(file_path: Path, sheet_name=None) -> str`:
    - Đọc tất cả các sheet hoặc sheet đầu tiên qua `pandas` / `openpyxl`.
    - Chuyển DataFrame thành Markdown Table (`df.to_markdown()`).
  - [x] Phương thức facade `ingest(input_source: str | Path) -> str`: Tự phát hiện file extension để gọi hàm parse tương ứng.
  - [x] Hỗ trợ `save_path` tự động ghi bản đối soát ra đĩa kèm header metadata.

> **Checklist nghiệm thu Phase 1:**
> - [x] Viết script test `tests/test_ingestor.py` (7/7 tests passed).
> - [x] Chạy thử với 1 file `.txt` -> Trả về chuỗi nguyên vẹn.
> - [x] Chạy thử với 1 file `.docx` mẫu có table -> Trả về Markdown đúng cấu trúc bảng (`samples/yeu_cau_tinh_thue.docx`).
> - [x] Chạy thử với 1 file `.xlsx` mẫu có nhiều cột -> Trả về bảng Markdown không bị lệch dữ liệu (`samples/user_stories.xlsx`).

---

### Phase 2: Configuration & Dynamic LLM Router (`config/`)
*Mục tiêu:* Trừu tượng hóa việc khởi tạo LLM, tự động fallback từ Claude sang Gemini khi thiếu key hoặc gặp sự cố.

- [x] Viết `config/settings.py`:
  - [x] Dùng `pydantic` và `python-dotenv` để load cấu hình.
  - [x] Khai báo provider mặc định (`ORCHESTRATOR_PROVIDER`, `WORKER_PROVIDER`).
  - [x] Khai báo retry limits (`MAX_REVIEW_RETRIES = 3`).
- [x] Viết `config/llm_router.py`:
  - [x] Hàm `get_orchestrator_model()`: Hỗ trợ Claude Opus và tự động fallback sang `gemini-2.5-pro`.
  - [x] Hàm `get_worker_model()`: Cấp `gemini-3.8-flash` tốc độ cao cho Worker.
  - [x] Hỗ trợ config temperature độc lập từng node.
  - [x] Hàm `get_model_info()` phục vụ dashboard log.

> **Checklist nghiệm thu Phase 2:**
> - [x] Test case 1: Cung cấp 2 key -> Cấp Claude cho Orchestrator, Gemini cho Worker.
> - [x] Test case 2: Thiếu key Claude -> Tự động fallback sang `gemini-2.5-pro` (5/5 tests passed).
> - [x] Kiểm tra kết nối API Key thực tế: Gọi thành công tới Google AI Studio (`gemini-3.8-flash`).

---

### Phase 3: Rule Engine & Knowledge Base Loader (Fullstack 3 Tầng & Enterprise Standards)
*Mục tiêu:* Tách biệt toàn bộ quy tắc và tri thức thành các file tài liệu doanh nghiệp khắt khe, hỗ trợ đa ngôn ngữ (`TARGET_LANGUAGES`), quản trị CSDL (`DATABASE_ENGINE`, `MIGRATION_TOOL`) và quy trình đa vai trò (PM $\rightarrow$ Tech Lead $\rightarrow$ Debate Room $\rightarrow$ Dev $\rightarrow$ QA $\rightarrow$ Reviewer).

- [x] Thêm biến `TARGET_LANGUAGES` (list) và `DATABASE_ENGINE`, `MIGRATION_TOOL` vào `.env`.
- [x] Xây dựng `rules/pm_rules.md`: Chuẩn **Lead PM & Principal BA** (Phân rã In/Out Scope, User Stories Agile, Ma trận Business Rules, Business AC) kèm Checklist Evidence (`PM-SC-01` $\rightarrow$ `PM-TRC-05`).
- [x] Xây dựng `rules/tech_lead_rules.md`: Chuẩn **Google BDD Gherkin + BVA + Tiếp nhận PRD + Phân tích & Phân phối Task CSDL (`TASK-DB-XX`) cho Dev + Kịch bản (`AC-DB-XX`) cho QA** kèm Checklist Evidence (`TL-DB-07`, `TL-DB-08`).
- [x] Xây dựng `rules/debate_rules.md`: Chuẩn **Technical RFC & 3-Amigos Debate Protocol** (PM phản biện Scope/Business Rules, Dev phản biện Tính khả thi/ORM/Performance, Tech Lead giải trình và chốt Approved Spec) kèm Checklist Evidence (`DEB-PM-01` $\rightarrow$ `DEB-CON-04`).
- [x] Xây dựng `rules/coding_standards.md`: Chuẩn kỹ thuật mã nguồn thuần túy đa tầng (Clean Code, Strict Types, Entity Mapping, Reversible Migrations, bắt buộc thực thi trọn vẹn `TASK-DB-XX` từ Tech Lead).
- [x] Xây dựng `rules/testing_standards.md`: Chuẩn kiểm thử phần mềm chuyên biệt (ISTQB, BVA 3 điểm, AAA pattern, bắt buộc bao phủ 100% kịch bản `AC-DB-XX` của Tech Lead, Zero weak assertions).
- [x] Xây dựng `rules/database_standards.md`: Chuẩn kiến trúc CSDL doanh nghiệp (ACID, Plural naming, PK `id`, DECIMAL cho tiền tệ, Reversible Migrations V.../U..., B-Tree Indexes).
- [x] Xây dựng `rules/review_checklist.md`: Cổng kiểm soát chất lượng **100 điểm**, phân loại lỗi **`[BLOCKER]` vs `[NIT]`**, bắt buộc Evidence cho 100% tiêu chí (chấm điểm `REV-DB-05` 15 điểm cho CSDL).
- [x] Xây dựng `knowledge/architecture.md` & `knowledge/common_errors.md`: Kiến trúc tham chiếu và các bẫy lỗi số thực/tài chính.
- [x] Xây dựng `src/utils/rules_loader.py`: Tự động nhận diện `TARGET_LANGUAGES` và `DATABASE_ENGINE` để sinh header chỉ dẫn động và cache bộ nhớ cho toàn bộ các Agent.

> **Checklist nghiệm thu Phase 3:**
> - [ ] Chạy `pytest tests/test_rules_loader.py -v` (10/10 tests passed).
> - [ ] Chạy `python demo_rules.py` hiển thị trực quan thông số ngôn ngữ, CSDL và các bảng checklist của 7 vai trò.

---

### Phase 4: Core State Definition (`src/state.py`)
*Mục tiêu:* Thiết kế Data Contract để dữ liệu luân chuyển an toàn giữa các Node trong LangGraph (hỗ trợ quy trình PM $\rightarrow$ Tech Lead $\rightarrow$ Debate $\rightarrow$ Dev $\rightarrow$ Reviewer).

- [ ] Sử dụng `TypedDict` hoặc `pydantic.BaseModel` định nghĩa `AgentState`:
  - [ ] `raw_input: str` (Tài liệu gốc từ Ingestor)
  - [ ] `prd_and_stories: str` (Tài liệu PRD, In/Out Scope, User Stories & Business Rules do PM lập)
  - [ ] `draft_spec: str` (Kế hoạch kỹ thuật & schema spec dự thảo từ Tech Lead)
  - [ ] `debate_minutes: str` (Biên bản tranh biện phản biện 3 bên và nghị quyết đồng thuận)
  - [ ] `approved_spec: str` (Bản thiết kế kỹ thuật chính thức được duyệt để Dev & QA thực thi)
  - [ ] `source_code: str` (Mã nguồn Frontend & Backend do Developer viết)
  - [ ] `test_code: str` (Bộ test suite đa tầng do QA/Dev viết)
  - [ ] `db_migration_code: str` (Script SQL Up `V...` và Down `U...` migration)
  - [ ] `target_languages: list[str]` (Danh sách ngôn ngữ stack của dự án)
  - [ ] `database_engine: str` (Hệ quản trị CSDL mục tiêu)
  - [ ] `review_status: Literal["PASSED", "FAILED", "PENDING"]`
  - [ ] `review_feedback: str` (Góp ý của Reviewer nếu FAILED)
  - [ ] `iteration_count: int` (Số vòng lặp retry hiện tại)
  - [ ] `final_summary: str` (Báo cáo tổng kết sau khi pass hoặc abort)

> **Checklist nghiệm thu Phase 4:**
> - [ ] State schema parse và validate dữ liệu hợp lệ, tương thích với LangGraph runtime.

---

### Phase 5: Xây dựng các Node Agent (`src/nodes/`)
*Mục tiêu:* Xây dựng logic độc lập cho từng vai trò trong đội ngũ delivery chuẩn Enterprise.

- [ ] **Node 1: PM / Business Analyst (`src/nodes/pm.py`)**
  - Đọc `raw_input`, `rules/pm_rules.md`.
  - Bóc tách User Stories, ranh giới In/Out Scope, ma trận Business Rules và Business ACs.
  - Cập nhật state: `prd_and_stories`.
- [ ] **Node 2: Tech Lead Planner (`src/nodes/planner.py`)**
  - Đọc `prd_and_stories`, `rules/tech_lead_rules.md`, `rules/database_standards.md`, `knowledge/architecture.md`.
  - Sinh giải pháp kỹ thuật dự thảo (Draft Architecture, Data Model, API Specs, Task Breakdown `TASK-DB-XX`, QA Scenarios `AC-DB-XX`).
  - Cập nhật state: `draft_spec`.
- [ ] **Node 3: Debate Room (`src/nodes/debate.py`)**
  - Đọc `prd_and_stories`, `draft_spec`, `rules/debate_rules.md`.
  - Chạy vòng phản biện: PM Critic (Check Scope/Business Rules) + Dev Critic (Check Feasibility/ORM/Performance) $\rightarrow$ Tech Lead Refinement.
  - Chốt trạng thái `CONSENSUS_APPROVED`.
  - Cập nhật state: `debate_minutes`, `approved_spec`.
- [ ] **Node 4: Developer (`src/nodes/developer.py`)**
  - Đọc `approved_spec`, `rules/coding_standards.md`, `rules/testing_standards.md`, `rules/database_standards.md`, và `review_feedback` (nếu là vòng retry).
  - Triển khai toàn bộ `TASK-DB-XX`, Frontend, Backend, Unit Test và SQL migration scripts (`V...` và `U...`).
  - Cập nhật state: `source_code`, `test_code`, `db_migration_code`, tăng `iteration_count += 1`.
- [ ] **Node 5: Code Reviewer (`src/nodes/reviewer.py`)**
  - Đọc `approved_spec`, `source_code`, `test_code`, `db_migration_code`, `rules/review_checklist.md`, `rules/database_standards.md`.
  - Ép chuẩn đầu ra có cấu trúc (Structured Output Pydantic):
    - `status: "PASSED" | "FAILED"`
    - `score: int` (thang 100, kiểm tra cả FE, BE và DB)
    - `blockers: list[str]`
    - `nits: list[str]`
    - `actionable_feedback: str`
  - Cập nhật state: `review_status`, `review_feedback`.

> **Checklist nghiệm thu Phase 5:**
> - [ ] Test đơn lẻ từng node với mock data đầu vào, kiểm tra LLM trả lời đúng cấu trúc schema mong muốn.

---

### Phase 6: Lắp ráp StateGraph & Vòng lặp phản hồi (`src/graph.py`)
*Mục tiêu:* Thiết lập đồ thị trạng thái có chu trình kiểm soát với điều kiện rẽ nhánh.

- [ ] Khởi tạo `StateGraph(AgentState)`.
- [ ] Đăng ký các nodes: `planner`, `developer`, `reviewer`.
- [ ] Thiết lập luồng cơ bản:
  - `START -> planner -> developer -> reviewer`
- [ ] Thiết lập `conditional_edges` sau node `reviewer`:
  - Nếu `review_status == "PASSED"` -> chuyển sang node kết thúc `END`.
  - Nếu `review_status == "FAILED"` và `iteration_count < MAX_RETRIES` -> quay lại `developer`.
  - Nếu `review_status == "FAILED"` và `iteration_count >= MAX_RETRIES` -> chuyển sang `END` kèm cờ báo lỗi cần người can thiệp (Abort/Escalate).
- [ ] Compile workflow: `app = graph.compile()`.

> **Checklist nghiệm thu Phase 6:**
> - [ ] Kiểm tra luồng happy path (Reviewer PASSED ngay vòng 1) kết thúc đúng.
> - [ ] Kiểm tra luồng retry: Giả lập Reviewer FAILED ở vòng 1, Developer sửa lại và PASSED ở vòng 2.
> - [ ] Kiểm tra luồng max retry: Vượt quá 3 lần fail sẽ ngắt an toàn, không bị lặp vô tận.

---

### Phase 7: FastAPI Streaming Server & ReactJS Web Dashboard
*Mục tiêu:* Xây dựng giao diện web tương tác chuyên nghiệp bằng ReactJS, hiển thị luồng Agent sáng theo thời gian thực, upload file và xem artifacts/logs chi tiết.

- [ ] **Backend Streaming API (`server.py`):**
  - Xây dựng FastAPI app kết nối với `src/graph.py`.
  - Stream sự kiện theo thời gian thực (SSE / Server-Sent Events hoặc WebSocket) từ `graph.astream_events()`.
  - Hỗ trợ upload file `.docx`, `.xlsx`, `.txt` hoặc nhận prompt text.
- [ ] **Frontend ReactJS Dashboard (`frontend/`):**
  - Khởi tạo React + Vite với giao diện hiện đại (Dark theme, glassmorphism, sleek modern UI).
  - **Input Panel:** Form nhập prompt và kéo thả upload file Word/Excel.
  - **Interactive Agent Flow Diagram:**
    - Hiển thị 4 nodes: `Ingestor` -> `Tech Lead` -> `Developer` <-> `Reviewer`.
    - **Active Glowing State:** Agent nào đang thực thi sẽ sáng rực (Pulse / Glow animation).
    - **Hover Popover / Tooltip:** Rê chuột vào từng Agent để xem Model, vai trò, trạng thái, thời gian chạy.
  - **Inspection Panels (Drawer / Tabs):**
    - Click vào node để xem nội dung trung gian: Spec & AC (Tech Lead), Source Code & Unit Test (Dev), Bảng điểm & Feedback (Reviewer).
  - **Realtime Log Stream Console:** Hiển thị log chi tiết từng step chạy giống GitHub Actions.
- [ ] **CLI Runner bổ trợ (`main.py`):** Vẫn duy trì CLI runner dùng `rich` cho ai muốn chạy thẳng từ terminal.

> **Checklist nghiệm thu Phase 7:**
> - [ ] Kéo thả file `.docx` hoặc `.xlsx` lên Web UI và ấn "Bắt đầu Squad".
> - [ ] Luồng Agent hiển thị trực quan, agent nào chạy thì sáng lên đúng nhịp.
> - [ ] Rê chuột và click vào từng agent xem được đầy đủ thông tin spec, code, review scorecard.
> - [ ] Tải được code và test hoàn thiện về máy.

---

## Bảng theo dõi tiến độ tổng thể

| Hạng mục | Trạng thái | Người phụ trách | Ghi chú |
| :--- | :---: | :---: | :--- |
| Khởi tạo dự án & dependencies | ✅ Hoàn thành | Bạn & Gemini | venv, packages, structure, docs |
| `src/ingestor.py` | ✅ Hoàn thành | Bạn & Gemini | Hỗ trợ text, docx, xlsx, metadata audit |
| `config/llm_router.py` | ✅ Hoàn thành | Bạn & Gemini | Xử lý fallback & kết nối thành công |
| `src/state.py` | ⏳ Chưa làm | Bạn & Gemini | Pydantic Schema |
| Nodes (Planner/Dev/Reviewer) | ⏳ Chưa làm | Bạn & Gemini | Prompt + Structured Output |
| `src/graph.py` | ⏳ Chưa làm | Bạn & Gemini | LangGraph State Loop |
| Phase 7: FastAPI & ReactJS UI | ⏳ Chưa làm | Bạn & Gemini | Web Dashboard + CLI Runner |