> **Lưu ý (13/12/2026):** file này là kế hoạch ban đầu và đã cũ. Xem [README.md](README.md), [docs/DECISIONS.md](docs/DECISIONS.md), [docs/ENGINE.md](docs/ENGINE.md) và [docs/DYNAMIC_WORKFLOW.md](docs/DYNAMIC_WORKFLOW.md) (flow tự động, agent tự debate) cho thiết kế hiện tại.

# Cấu trúc Dự án & Quy trình Thực thi: AI Delivery Squad

Tài liệu này mô tả chi tiết toàn bộ cấu trúc thư mục, chức năng từng module, quy trình luân chuyển dữ liệu (State Workflow) và hướng dẫn các bước chạy hệ thống.

---

## 1. Cây thư mục tổng thể (Directory Tree)

```
AI-Delivery-Squad/
├── .env                      # Cấu hình API Keys & tham số chạy (không commit git)
├── .env.example              # File mẫu hướng dẫn điền biến môi trường
├── .gitignore                # Bỏ qua venv, cache, file tạm, output
├── requirements.txt          # Danh sách thư viện Python cần thiết
├── README.md                 # Tài liệu tổng quan kiến trúc hệ thống
├── PLAN.md                   # Kế hoạch chi tiết từng Phase triển khai
├── PROJECT_STRUCTURE.md      # Bản đặc tả cấu trúc & hướng dẫn vận hành (file này)
│
├── config/                   # Cấu hình tập trung & cấp phát LLM
│   ├── __init__.py
│   ├── settings.py           # Load & validate biến môi trường (.env, retry limit, nhiệt độ)
│   └── llm_router.py         # LLM Factory: Cấp model theo vai trò và xử lý Fallback Claude -> Gemini
│
├── rules/                    # Bộ quy chuẩn nghiệp vụ & kỹ thuật (Prompt Rules)
│   ├── pm_rules.md           # Hướng dẫn PM/BA bóc tách User Stories, In/Out Scope & Business Rules
│   ├── tech_lead_rules.md    # Hướng dẫn Tech Lead lập Draft Spec, RTM, BVA & Schema CSDL
│   ├── debate_rules.md       # Quy chuẩn tranh biện 3 bên (PM, Dev, Tech Lead) & RFC Consensus
│   ├── coding_standards.md   # Tiêu chuẩn kỹ thuật mã nguồn đa tầng (Clean Code, Types, Entity Mapping)
│   ├── testing_standards.md  # Tiêu chuẩn kiểm thử phần mềm chuyên biệt (ISTQB, BVA 3 điểm, DB Tests)
│   ├── database_standards.md # Tiêu chuẩn CSDL: Schema, DDL Constraints, Reversible Migrations (V.../U...)
│   └── review_checklist.md   # Tiêu chí chấm điểm 100 khắt khe & BLOCKER/NIT dành cho Reviewer
│
├── knowledge/                # Tri thức tĩnh cung cấp ngữ cảnh (RAG / Few-shot)
│   ├── architecture.md       # Cấu trúc kiến trúc mục tiêu (Clean Architecture, Service-Repo)
│   └── common_errors.md      # Tổng hợp các bug & anti-pattern thường gặp để phòng ngừa
│
├── src/                      # Mã nguồn cốt lõi của Engine
│   ├── __init__.py
│   ├── ingestor.py           # Ingestion thuần Python: parse text, .docx, .xlsx sang Markdown
│   ├── state.py              # Định nghĩa AgentState (TypedDict / Pydantic schema)
│   ├── utils/                # Các tiện ích bổ trợ
│   │   ├── __init__.py
│   │   └── rules_loader.py   # Helper đọc và cache các file Markdown trong rules/ và knowledge/
│   ├── nodes/                # Các node độc lập trong LangGraph
│   │   ├── __init__.py
│   │   ├── pm.py             # Node PM: Phân rã tài liệu thô thành PRD, User Stories & Business Rules
│   │   ├── planner.py        # Node Tech Lead: Soạn thảo Draft Solution & Task Breakdown
│   │   ├── debate.py         # Node Debate Room: Phản biện 3 bên & Chốt Approved Spec
│   │   ├── developer.py      # Node Developer: Sinh mã nguồn FE/BE, Unit Test & DB Migrations
│   │   └── reviewer.py       # Node Code Reviewer: Đánh giá có cấu trúc (Pydantic schema 100 điểm)
│   └── graph.py              # Xây dựng StateGraph, rẽ nhánh conditional_edges và compile workflow
│
├── frontend/                 # Giao diện Web tương tác bằng ReactJS + Vite
│   ├── src/                  # Components: AgentFlow, GlowingNodes, LiveLogs, InspectorDrawer
│   ├── package.json
│   └── index.html
│
├── server.py                 # Backend API (FastAPI) stream realtime events qua SSE/WebSocket
├── main.py                   # Điểm vào CLI dự phòng với Rich terminal UI
│
├── tests/                    # Bộ kiểm thử tự động cho hệ thống
│   ├── __init__.py
│   ├── test_ingestor.py      # Test parser đọc text, file docx mẫu, file xlsx mẫu
│   ├── test_router.py        # Test cơ chế fallback khi thiếu API key
│   └── test_graph.py         # Test luồng chạy đồ thị LangGraph (mock / dry run)
│
├── output/                   # Thư mục chứa mã nguồn & test hoàn thiện được sinh ra
└── venv/                     # Môi trường ảo Python
```

---

## 2. Chi tiết chức năng từng thư mục

### `config/`
* **Nhiệm vụ:** Đảm bảo toàn bộ hệ thống đọc cấu hình từ một nguồn duy nhất.
* **Thành phần:**
  * `settings.py`: Đọc các biến từ `.env`, gán giá trị mặc định, kiểm tra hợp lệ.
  * `llm_router.py`: Quyết định node nào dùng model nào. Nếu có `ANTHROPIC_API_KEY` thì Tech Lead & Reviewer dùng Claude Opus; nếu không có (hoặc bật `ENABLE_FALLBACK=true`), tự động chuyển sang `gemini-2.5-pro` mà không làm crash ứng dụng. Developer luôn dùng `gemini-2.5-flash` để tối ưu chi phí và tốc độ.

### `rules/`
* **Nhiệm vụ:** Tách biệt logic lập trình với các quy tắc nghiệp vụ/kỹ thuật.
* **Lợi ích:** Khi cần thay đổi coding style hoặc thêm tiêu chí review, chỉ cần sửa file Markdown tại đây mà không cần sửa code Python.
* **Thành phần:**
  * `tech_lead_rules.md`: Bắt buộc lập kế hoạch theo Given/When/Then, liệt kê edge cases.
  * `coding_standards.md`: Yêu cầu kiểu dữ liệu (typing), xử lý ngoại lệ rõ ràng, log chuẩn.
  * `review_checklist.md`: Thang điểm 100, tiêu chí từ chối code (thiếu test, hardcode credentials, sai spec).

### `knowledge/`
* **Nhiệm vụ:** Cung cấp "bộ nhớ tri thức" về dự án đích cho AI để chống hallucination.
* **Thành phần:**
  * `architecture.md`: Hướng dẫn cấu trúc dự án mẫu, cách đặt tên file/class.
  * `common_errors.md`: Những lỗi thư viện hay gặp để Agent tránh lặp lại.

### `src/`
* **Nhiệm vụ:** Chứa toàn bộ logic xử lý pipeline.
  * `ingestor.py`: Đảm nhiệm khâu đầu vào bằng thư viện thuần (`python-docx`, `openpyxl`, `pandas`), đảm bảo giữ nguyên bảng biểu và phân cấp tiêu đề mà không mất token LLM.
  * `state.py`: Hợp đồng dữ liệu (`AgentState`) truyền qua các node.
  * `src/nodes/`: Mỗi file là một hàm xử lý độc lập tương ứng với một vai trò trong nhóm phát triển.
  * `graph.py`: Đóng gói đồ thị, quy định điều kiện rẽ nhánh (quay lại dev nếu review fail, tối đa 3 lần).

### `output/`
* **Nhiệm vụ:** Lưu lại kết quả sau khi quy trình hoàn thành đạt chuẩn (`PASSED`):
  * `implementation.py` (Mã nguồn đã qua kiểm duyệt).
  * `test_implementation.py` (Bộ test đi kèm).
  * `DELIVERY_REPORT.md` (Báo cáo tóm tắt kế hoạch, kết quả review, điểm số).

---

## 3. Quy trình thực thi (Step-by-Step Execution Flow)

```
[Bắt đầu]
   │
   ├─► STEP 1: Input Ingestion (src/ingestor.py)
   │   └─ Trích xuất input từ: Prompt CLI | File .docx | File .xlsx
   │   └─ Kết quả: Chuỗi Markdown chuẩn hóa -> Gán vào state["raw_input"]
   │
   ├─► STEP 2: Requirements Analysis (src/nodes/pm.py)
   │   └─ Đọc: state["raw_input"] + rules/pm_rules.md
   │   └─ Hành động: Bóc tách In/Out Scope, Agile User Stories, Ma trận Business Rules, Business AC
   │   └─ Kết quả: Gán vào state["prd_and_stories"]
   │
   ├─► STEP 3: Tech Lead Draft Spec (src/nodes/planner.py)
   │   └─ Đọc: state["prd_and_stories"] + rules/tech_lead_rules.md + rules/database_standards.md
   │   └─ Hành động: Lập Draft Spec, Data Model (DDL), phân phối TASK-DB-XX cho Dev & AC-DB-XX cho QA
   │   └─ Kết quả: Gán vào state["draft_spec"]
   │
   ├─► STEP 4: Debate Room & Consensus (src/nodes/debate.py)
   │   └─ Đọc: state["prd_and_stories"] + state["draft_spec"] + rules/debate_rules.md
   │   └─ Hành động: PM Critic (Check Scope) + Dev Critic (Check Feasibility) -> Tech Lead Refinement
   │   └─ Kết quả: Gán state["debate_minutes"] và chốt state["approved_spec"]
   │
   ├─► STEP 5: Developer Implementation (src/nodes/developer.py) ◄──────────────┐
   │   └─ Đọc: state["approved_spec"] + rules/coding_standards.md               │
   │           + rules/testing_standards.md + rules/database_standards.md       │
   │   └─ Đọc thêm: state["review_feedback"] (nếu là vòng sửa lỗi)              │ (FAILED &
   │   └─ Hành động: Viết FE/BE, Reversible Migrations (V.../U...), Unit Test   │  retries < 3)
   │   └─ Kết quả: Gán state["source_code"], state["test_code"],                 │
   │               state["db_migration_code"], iteration_count += 1             │
   │                                                                            │
   ├─► STEP 6: Quality Gate & Review (src/nodes/reviewer.py)                    │
   │   └─ Đọc: source_code + test_code + db_migration_code + approved_spec      │
   │           + rules/review_checklist.md                                      │
   │   └─ Hành động: Chấm điểm 100đ, phân loại [BLOCKER] vs [NIT]               │
   │   └─ Kết quả: state["review_status"] = "PASSED" | "FAILED"                 │
   │               state["review_feedback"] = "Chi tiết điểm và lỗi cần sửa..." │
   │                                                                            │
   ├─► Phân nhánh điều kiện (src/graph.py)                                      │
   │   ├─ Nếu FAILED và retries < 3 ───────────────────────────────────────────┘
   │   ├─ Nếu FAILED và retries >= 3 ─► Abort / Báo cáo cần can thiệp thủ công (Escalate)
   │   └─ Nếu PASSED ─────────────────► Tiến hành xuất Artifacts
   │
   └─► STEP 7: Artifact Export & Delivery Report (main.py / server.py)
       └─ Ghi mã nguồn, test, script migration SQL ra thư mục output/
       └─ Tạo DELIVERY_REPORT.md và stream logs thời gian thực tới Web UI / Terminal
```

---

## 4. Hướng dẫn chạy hệ thống (Run Commands)

Sau khi hoàn thiện code, người dùng có thể kích hoạt hệ thống linh hoạt theo các trường hợp:

### Trường hợp 1: Nhập yêu cầu trực tiếp qua dòng lệnh (Prompt)
```bash
python main.py --prompt "Viết module Python tính phí giao hàng dựa trên khoảng cách km và khối lượng kg kèm test pytest"
```

### Trường hợp 2: Đọc yêu cầu từ tài liệu Word PRD (`.docx`)
```bash
python main.py --file docs/prd_shipping_service.docx --output-dir ./output
```

### Trường hợp 3: Đọc danh sách User Story / API Matrix từ Excel (`.xlsx`)
```bash
python main.py --file docs/user_stories.xlsx --sheet "Sprint_1"
```

### Trường hợp 4: Chạy kiểm thử tự động toàn bộ engine
```bash
pytest tests/ -v
```
