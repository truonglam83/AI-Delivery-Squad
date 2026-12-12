# AI Delivery Squad (Orchestrator - Workers Engine)

Hệ thống tự động hóa quy trình phát triển phần mềm (Software Delivery Pipeline) toàn diện sử dụng kiến trúc **Multi-Agent Orchestration** với **LangGraph**. Hệ thống kết hợp thế mạnh suy luận, kiểm soát quy tắc khắt khe của **Claude Opus** làm Quản lý/Kiến trúc sư và tốc độ, chi phí tối ưu của **Gemini** làm Đội ngũ thực thi (Developers, QA Testers).

Hệ thống tích hợp sẵn **Deterministic Input Ingestion** (xử lý văn bản, Word, Excel hoàn toàn bằng thư viện Python thuần), **Model Router** linh hoạt (dễ dàng đổi key, đổi provider hoặc fallback 100% sang Gemini khi thiếu Claude), cơ chế **Rules Loader** nhận diện stack động, và quy trình tranh biện 3 bên **Debate Room (3-Amigos)** trước khi sinh code.

---

## 1. Mục tiêu & Đội ngũ Tác nhân (Squad Personas)

- **Mục tiêu:** Tự động hóa quy trình delivery từ tài liệu nghiệp vụ thô (gõ tay, PRD dạng Word `.docx`, hoặc ma trận User Story dạng Excel `.xlsx`) cho tới khi hoàn thiện code đa tầng (FE, BE, Database Migration), vượt qua kiểm thử tự động (ISTQB, BVA) và kiểm duyệt tiêu chuẩn khắt khe (100 điểm).
- **Mô hình vận hành (Enterprise Multi-Agent Squad):**
  1. **Deterministic Ingestor (Non-AI / Pure Python):** Trích xuất nội dung từ bàn phím, file `.docx` hoặc `.xlsx` thành văn bản Markdown chuẩn hóa mà không tốn token LLM, lưu vết bản đối soát đính kèm metadata.
  2. **Lead PM & Principal BA (`pm.py`):** Phân rã tài liệu thô thành PRD chi tiết, phân định rõ ranh giới In-Scope / Out-Scope, ma trận Business Rules và Business Acceptance Criteria.
  3. **Tech Lead Architect (`planner.py`):** Lập giải pháp kỹ thuật dự thảo (Draft Architecture, Data Model, API Specs), phân rã nhiệm vụ CSDL (`TASK-DB-XX`) cho Dev và kịch bản kiểm thử CSDL (`AC-DB-XX`) cho QA.
  4. **Debate Room - 3-Amigos Protocol (`debate.py`):** Hội đồng phản biện 3 bên (PM phản biện Scope, Dev phản biện Tính khả thi/ORM/Performance, Tech Lead giải trình) để chốt bản thiết kế chính thức **Approved Spec (Consensus)**.
  5. **Fullstack Developer & QA Engineer (`developer.py`):** Nhận Approved Spec, triển khai mã nguồn Frontend/Backend, script CSDL Reversible Migrations (`V...` và `U...`), và viết bộ test suite bao phủ 100% kịch bản.
  6. **Strict Code Reviewer (`reviewer.py`):** Đóng vai trò Cổng kiểm soát chất lượng (Quality Gate), chấm điểm theo thang 100 khắt khe, phân loại lỗi `[BLOCKER]` vs `[NIT]`, xuất kết quả JSON Pydantic có cấu trúc để điều khiển vòng lặp sửa lỗi tự động.

---

## 2. Kiến trúc các thành phần mở rộng

### 2.1. Multi-Format Input Ingestion (Deterministic Parsing)
Hệ thống hỗ trợ nạp yêu cầu đa dạng qua thư viện Python chuyên dụng, cam kết trích xuất chính xác 100% dữ liệu gốc:
- **Gõ trực tiếp (CLI Prompt / Plain Text):** Nhận chuỗi prompt hoặc file `.txt`, `.md`.
- **Microsoft Word (`.docx`):** Dùng `python-docx` duyệt trích xuất Heading (`#`, `##`), Paragraphs, Bullet points và toàn bộ Tables thành cấu trúc phân cấp Markdown.
- **Microsoft Excel (`.xlsx`):** Dùng `openpyxl` và `pandas` chuyển đổi bảng dữ liệu User Story, ma trận quyền hạn, hoặc API Matrix thành bảng Markdown.
- **Audit Logging:** Tự động lưu bản trích xuất Markdown có header metadata thời gian để phục vụ kiểm toán dữ liệu đầu vào.

### 2.2. Dynamic Model Router & Fallback Strategy
Hệ thống không hardcode model vào bất kỳ node nào. Lớp **LLM Router** (`config/llm_router.py`) chịu trách nhiệm cấp phát model theo vai trò:
- **Hỗ trợ Multi-Provider:** Chuyển đổi linh hoạt giữa Anthropic Claude, Google Gemini, OpenAI hoặc Local LLM.
- **Fallback Mode:** Khi không có `ANTHROPIC_API_KEY` hoặc bật `ENABLE_FALLBACK=true`:
  - *Orchestrator (PM, Tech Lead, Reviewer):* Tự động fallback sang `gemini-2.5-pro` (năng lực suy luận mạnh).
  - *Worker (Developer, QA Tester):* Dùng `gemini-3.8-flash` (tốc độ cao, chi phí rẻ).
- **Quản lý khóa tập trung:** Thay đổi model hoặc key chỉ qua một file `.env` hoặc `config/settings.py`.

### 2.3. Rules & Skills System (7 Bộ Quy chuẩn Doanh nghiệp)
Bộ quy tắc được tách rời khỏi mã nguồn Python, đặt tại thư mục `rules/` và được nạp tự động qua `rules_loader.py`:
1. `pm_rules.md`: Chuẩn phân tích nghiệp vụ, In/Out Scope, ma trận User Stories & Business Rules.
2. `tech_lead_rules.md`: Chuẩn thiết kế kỹ thuật, BDD Gherkin, BVA 3 điểm, phân phối task CSDL `TASK-DB-XX`.
3. `debate_rules.md`: Giao thức tranh biện 3 bên Technical RFC & Consensus Resolution.
4. `coding_standards.md`: Chuẩn mã nguồn Clean Code, Strict Typing, Entity Mapping, Reversible Migrations.
5. `testing_standards.md`: Chuẩn kiểm thử phần mềm ISTQB, Boundary Value Analysis, AAA pattern.
6. `database_standards.md`: Chuẩn CSDL ACID, Schema naming, Migration Up (`V...`) & Down (`U...`).
7. `review_checklist.md`: Tiêu chí chấm điểm 100 khắt khe, phân loại lỗi `[BLOCKER]` và `[NIT]`.

### 2.4. Knowledge Base Storage (Bộ nhớ tri thức)
- `knowledge/architecture.md`: Cấu trúc tổng thể của dự án đích (Clean Architecture, Service-Repository).
- `knowledge/common_errors.md`: Danh mục bẫy lỗi thường gặp (Float precision, SQL injection, timezone) để các Agent tự giác phòng ngừa.

---

## 3. Kiến trúc luồng trạng thái (State Graph Workflow)

Dữ liệu luân chuyển trong hệ thống thông qua `AgentState` được quản lý bởi **LangGraph StateGraph**.

### 3.1. Sơ đồ Luồng trạng thái tổng thể

```
                        [Đầu vào: CLI Prompt / .docx / .xlsx]
                                          │
                                          ▼
                ┌──────────────────────────────────────────────────┐
                │        STEP 1: Deterministic Ingestor            │ (Thư viện Python thuần)
                │              (src/ingestor.py)                   │ Trích xuất 100% dữ liệu gốc
                └─────────────────────────┬────────────────────────┘
                                          │
                                          ▼ state["raw_input"]
                ┌──────────────────────────────────────────────────┐
                │          STEP 2: Lead PM & Principal BA          │ <--- Đọc: rules/pm_rules.md
                │               (src/nodes/pm.py)                  │
                │  Phân rã Scope, User Stories, Business Rules, AC │
                └─────────────────────────┬────────────────────────┘
                                          │
                                          ▼ state["prd_and_stories"]
                ┌──────────────────────────────────────────────────┐
                │         STEP 3: Tech Lead Architect              │ <--- Đọc: rules/tech_lead_rules.md
                │             (src/nodes/planner.py)               │      rules/database_standards.md
                │ Lập Draft Spec, Data Model, TASK-DB, AC-DB QA    │      knowledge/architecture.md
                └─────────────────────────┬────────────────────────┘
                                          │
                                          ▼ state["draft_spec"]
                ┌──────────────────────────────────────────────────┐
                │     STEP 4: Debate Room (3-Amigos Protocol)      │ <--- Đọc: rules/debate_rules.md
                │             (src/nodes/debate.py)                │
                │ PM Critic + Dev Critic vs Tech Lead Refinement   │
                │     Chốt đồng thuận Consensus Approved Spec      │
                └─────────────────────────┬────────────────────────┘
                                          │
                                          ▼ state["approved_spec"]
                ┌──────────────────────────────────────────────────┐
                │      STEP 5: Fullstack Developer & QA            │ <--- Đọc: rules/coding_standards.md
                │            (src/nodes/developer.py)              │◄────────────┐ rules/testing_standards.md
                │  Sinh Frontend/Backend, Reversible Migrations    │             │ rules/database_standards.md
                │  (V.../U...), Unit Tests ISTQB & BVA 3 điểm     │             │
                └─────────────────────────┬────────────────────────┘             │
                                          │                                      │ [FAILED & retries < 3]
                                          ▼ state["source_code", "test_code",..] │ Feedback & Blockers
                ┌──────────────────────────────────────────────────┐             │
                │     STEP 6: Strict Code Reviewer (QA Gate)       │ <--- Đọc: rules/review_checklist.md
                │            (src/nodes/reviewer.py)               │─────────────┘
                │ Chấm thang 100đ, phân loại [BLOCKER] vs [NIT]    │
                │ Structured Output Pydantic (Pass/Fail)           │
                └─────────────────────────┬────────────────────────┘
                                          │
                                          │ [PASSED hoặc Vượt ngưỡng retry]
                                          ▼
                ┌──────────────────────────────────────────────────┐
                │      STEP 7: Artifact Export & Dashboard Logs    │
                │  Ghi output/ (implementation.py, test, report)   │
                │  Stream sự kiện thời gian thực tới Web UI / CLI  │
                └──────────────────────────────────────────────────┘
```

### 3.2. Chi tiết các Bước luân chuyển trạng thái (State Lifecycle)

1. **Bước 1 - Input Ingestion (`ingestor.py`):**
   - Đọc và làm sạch văn bản, tài liệu Word (`.docx`), hoặc bảng tính Excel (`.xlsx`).
   - Ghi dữ liệu Markdown vào `state["raw_input"]`.
2. **Bước 2 - Requirements & Business Analysis (`pm.py`):**
   - Đọc `raw_input` cùng `rules/pm_rules.md`.
   - Bóc tách In/Out Scope, User Stories Agile, ma trận Business Rules, Acceptance Criteria.
   - Ghi kết quả vào `state["prd_and_stories"]`.
3. **Bước 3 - Architectural Design & Task Breakdown (`planner.py`):**
   - Đọc `prd_and_stories` cùng `rules/tech_lead_rules.md` và `rules/database_standards.md`.
   - Thiết kế kiến trúc giải pháp dự thảo (Draft Architecture), mô hình dữ liệu (ERD/DDL), chia task CSDL `TASK-DB-XX` cho Dev và kịch bản `AC-DB-XX` cho QA.
   - Ghi kết quả vào `state["draft_spec"]`.
4. **Bước 4 - 3-Amigos Debate Room (`debate.py`):**
   - Đọc `prd_and_stories`, `draft_spec` cùng `rules/debate_rules.md`.
   - Vòng phản biện 3 bên: PM phản biện Scope/Business Rules, Dev phản biện Tính khả thi kỹ thuật/ORM/Hiệu năng, Tech Lead giải trình và hoàn thiện.
   - Chốt đồng thuận chính thức, ghi vào `state["debate_minutes"]` và `state["approved_spec"]`.
5. **Bước 5 - Fullstack Implementation & Testing (`developer.py`):**
   - Đọc `approved_spec`, `rules/coding_standards.md`, `rules/testing_standards.md`, `rules/database_standards.md`, và `review_feedback` (nếu là vòng sửa lỗi retry).
   - Triển khai toàn bộ mã nguồn FE/BE, Reversible Migrations (`V...` và `U...`), và bộ Unit Test bao phủ 100% kịch bản.
   - Ghi vào `state["source_code"]`, `state["test_code"]`, `state["db_migration_code"]`, tăng `state["iteration_count"] += 1`.
6. **Bước 6 - Quality Gate & Structured Review (`reviewer.py`):**
   - Đọc `approved_spec`, `source_code`, `test_code`, `db_migration_code` cùng `rules/review_checklist.md`.
   - Chấm điểm thang 100, xác định `[BLOCKER]` vs `[NIT]`, trả về Structured Output Pydantic:
     - Nếu `status == "FAILED"` và `iteration_count < MAX_RETRIES`: Quay lại **Bước 5** kèm `state["review_feedback"]`.
     - Nếu `status == "FAILED"` và `iteration_count >= MAX_RETRIES`: Dừng an toàn (Escalate / Cần người can thiệp).
     - Nếu `status == "PASSED"`: Tiến hành sang **Bước 7**.
7. **Bước 7 - Artifact Export & Delivery Report (`output/`):**
   - Lưu trữ mã nguồn `implementation.py`, bộ test `test_implementation.py`, migration SQL, và báo cáo tổng kết `DELIVERY_REPORT.md` vào thư mục `output/`.

---

## 4. Cấu trúc thư mục dự án

```
AI-Delivery-Squad/
├── .env                      # Lưu trữ API Keys & cấu hình chạy (không commit git)
├── .env.example              # File mẫu biến môi trường
├── .gitignore                # Bỏ qua venv, cache, file tạm, output
├── requirements.txt          # Danh sách thư viện phụ thuộc
├── README.md                 # Bản đặc tả kiến trúc hệ thống (file này)
├── PLAN.md                   # Kế hoạch chi tiết từng Phase triển khai
├── PROJECT_STRUCTURE.md      # Đặc tả chi tiết cấu trúc & hướng dẫn vận hành
│
├── config/                   # Cấu hình tập trung & cấp phát LLM
│   ├── __init__.py
│   ├── settings.py           # Load & validate biến môi trường (.env, retry limit)
│   └── llm_router.py         # LLM Factory: Cấp model theo vai trò & Fallback Claude -> Gemini
│
├── rules/                    # Bộ 7 quy chuẩn doanh nghiệp khắt khe
│   ├── pm_rules.md           # Quy chuẩn PM/BA: Phân rã Scope, User Stories & Business Rules
│   ├── tech_lead_rules.md    # Quy chuẩn Tech Lead: Draft Spec, BDD Gherkin, Task DB & QA Scenarios
│   ├── debate_rules.md       # Quy chuẩn Debate Room: Phản biện 3 bên & Consensus Spec
│   ├── coding_standards.md   # Tiêu chuẩn kỹ thuật: Clean Code, Strict Types, Entity Mapping
│   ├── testing_standards.md  # Tiêu chuẩn kiểm thử: ISTQB, BVA 3 điểm, AAA pattern
│   ├── database_standards.md # Tiêu chuẩn CSDL: ACID, DDL Constraints, Reversible Migrations (V.../U...)
│   └── review_checklist.md   # Tiêu chí chấm điểm 100, phân loại [BLOCKER] vs [NIT]
│
├── knowledge/                # Tri thức tham chiếu chống hallucination
│   ├── architecture.md       # Kiến trúc tham chiếu mẫu (Clean Architecture, Service-Repo)
│   └── common_errors.md      # Bẫy lỗi thường gặp (Precision, SQL Injection, Timezone)
│
├── src/                      # Mã nguồn cốt lõi của Engine
│   ├── __init__.py
│   ├── ingestor.py           # Ingestion thuần Python: parse text, docx, xlsx sang Markdown
│   ├── state.py              # Định nghĩa AgentState (TypedDict / Pydantic schema)
│   ├── utils/
│   │   ├── __init__.py
│   │   └── rules_loader.py   # Loader tự động nạp & cache rules theo ngôn ngữ / CSDL
│   ├── nodes/                # 5 Node độc lập trong LangGraph
│   │   ├── __init__.py
│   │   ├── pm.py             # Node PM: Phân rã yêu cầu thành PRD & Business Rules
│   │   ├── planner.py        # Node Tech Lead: Soạn thảo Draft Solution & phân rã tasks
│   │   ├── debate.py         # Node Debate Room: Tranh biện 3 bên & chốt Approved Spec
│   │   ├── developer.py      # Node Fullstack Dev & QA: Sinh FE/BE code, test & DB migration
│   │   └── reviewer.py       # Node Code Reviewer: Đánh giá có cấu trúc theo thang 100đ
│   └── graph.py              # Đóng gói StateGraph, conditional_edges và compile workflow
│
├── frontend/                 # Giao diện Web tương tác ReactJS + Vite
│   ├── src/                  # Components: AgentFlow, GlowingNodes, LiveLogs, InspectorDrawer
│   ├── package.json
│   └── index.html
│
├── server.py                 # Backend API (FastAPI) stream realtime events qua SSE
├── main.py                   # CLI runner với Rich terminal UI
├── demo_ingest.py            # Script chạy thử nghiệm module Ingestor
├── demo_router.py            # Script kiểm tra cơ chế Router & Fallback
├── demo_rules.py             # Script kiểm tra nạp 7 bộ quy chuẩn
├── test_api_key.py           # Script kiểm tra kết nối API Key thực tế
│
├── tests/                    # Bộ kiểm thử tự động
│   ├── __init__.py
│   ├── test_ingestor.py      # Test parser đọc text, docx mẫu, xlsx mẫu (7/7 passed)
│   ├── test_router.py        # Test cơ chế fallback khi thiếu key (5/5 passed)
│   ├── test_rules_loader.py  # Test nạp rules và tiêm biến động (10/10 passed)
│   └── test_graph.py         # Test luồng chạy đồ thị LangGraph
│
├── samples/                  # Dữ liệu tài liệu kiểm thử mẫu
│   ├── yeu_cau_tinh_thue.docx # File Word mẫu có Heading và Table
│   └── user_stories.xlsx     # File Excel mẫu có nhiều dòng và cột
│
└── output/                   # Thư mục chứa artifacts đầu ra sau khi PASSED
```

---

## 5. Cấu hình biến môi trường (`.env`)

```env
# Nhà cung cấp mặc định cho từng vai trò (Hỗ trợ: "anthropic", "google")
ORCHESTRATOR_PROVIDER="anthropic"
WORKER_PROVIDER="google"

# API Keys
ANTHROPIC_API_KEY="sk-ant-..."
GEMINI_API_KEY="AIzaSy..."

# Model Names
ANTHROPIC_MODEL="claude-3-opus-20240229"
GEMINI_PRO_MODEL="gemini-2.5-pro"
GEMINI_FLASH_MODEL="gemini-3.8-flash"

# Target Tech Stack & Database
TARGET_LANGUAGES='["typescript", "python"]'
DATABASE_ENGINE="postgresql"
MIGRATION_TOOL="flyway"

# Vòng lặp sửa lỗi tối đa
MAX_REVIEW_RETRIES=3

# Fallback Settings: Tự động đổi sang Gemini nếu không có Claude API Key
ENABLE_FALLBACK=true
```

---

## 6. Lộ trình triển khai (Master Roadmap)

- [x] **Phase 0:** Khởi tạo môi trường, dependencies, tài liệu kiến trúc & cấu trúc dự án.
- [x] **Phase 1 (Input Ingestion):** Xây dựng `src/ingestor.py` đọc text, `.docx`, `.xlsx` thuần Python (7/7 tests passed).
- [x] **Phase 2 (Dynamic LLM Router):** Xây dựng `config/llm_router.py` hỗ trợ fallback linh hoạt (5/5 tests passed).
- [x] **Phase 3 (Enterprise Rules Engine):** Xây dựng bộ 7 quy chuẩn khắt khe, `rules_loader.py` nhận diện stack động (10/10 tests passed).
- [ ] **Phase 4 (Core State Definition):** Định nghĩa `AgentState` trong `src/state.py` tương thích hoàn toàn với LangGraph.
- [ ] **Phase 5 (5 Node Agents):** Xây dựng `pm.py`, `planner.py`, `debate.py`, `developer.py`, `reviewer.py` với Structured Output.
- [ ] **Phase 6 (LangGraph StateGraph):** Ghép nối luồng 5 nodes, thiết lập conditional edges và vòng lặp phản hồi tự động sửa lỗi.
- [ ] **Phase 7 (FastAPI & ReactJS Web UI):** Xây dựng Dashboard hiển thị Agent phát sáng theo thời gian thực (SSE), kéo thả upload tài liệu, và xem logs/artifacts.
- [ ] **Phase 8 (Code Sandbox & Execution):** Tự động chạy Unit Test thực tế qua sandbox subprocess trước khi bàn giao.


---

## Workspace (UI theo role)

Thư mục [`web/`](web/README.md) chứa Workspace: My Tasks theo role, danh sách Task & Bug, Task Detail với sơ đồ workflow đang chạy tới agent nào, PM Overview và nút chạy thử project. Chạy `cd web && npm install && npm run dev`. Hiện dùng mock API; hợp đồng với backend ở [`docs/workspace-api.md`](docs/workspace-api.md).
