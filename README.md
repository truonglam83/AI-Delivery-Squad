# AI Delivery Squad (Orchestrator - Workers Engine)

Hệ thống tự động hóa quy trình phát triển phần mềm (Software Delivery Pipeline) sử dụng kiến trúc **Multi-Agent Orchestration** với **LangGraph**. Hệ thống kết hợp thế mạnh suy luận, kiểm soát quy tắc của **Claude Opus** làm Quản lý/Kiến trúc sư và tốc độ, chi phí tối ưu của **Gemini** làm Đội ngũ thực thi (Developers/Testers).

Hệ thống tích hợp sẵn **Deterministic Input Ingestion** (xử lý văn bản, Word, Excel hoàn toàn bằng thư viện Python thuần), **Model Router** linh hoạt (dễ dàng đổi key, đổi provider hoặc fallback 100% sang Gemini khi thiếu Claude), cùng cơ chế tách biệt **Rules/Skills** và **Knowledge Base**.

---

## 1. Mục tiêu & Ý tưởng cốt lõi

- **Mục tiêu:** Tự động hóa quy trình delivery từ yêu cầu nghiệp vụ thô (gõ tay, tài liệu PRD dạng Word hoặc ma trận User Story dạng Excel) cho tới khi hoàn thiện code, vượt qua kiểm thử tự động và sẵn sàng tích hợp.
- **Mô hình vận hành (Orchestrator - Workers):**
  - **Input Ingestor (Non-AI / Pure Python):** Trích xuất nội dung từ bàn phím, file `.docx` hoặc `.xlsx` thành văn bản Markdown chuẩn hóa mà không tốn token LLM.
  - **Tech Lead / Reviewer (Mặc định: Claude Opus):** Phân rã requirement, lập Acceptance Criteria (AC), kiểm soát quy tắc kiến trúc và thực hiện Code Review.
  - **Developer / Tester (Mặc định: Gemini Flash/Pro):** Nhận task, đọc Knowledge Base, sinh mã nguồn, viết Unit Test và tự sửa lỗi theo phản hồi.

---

## 2. Kiến trúc các thành phần mở rộng

### 2.1. Multi-Format Input Ingestion (Deterministic Parsing)

Hệ thống hỗ trợ nạp yêu cầu đa dạng thông qua thư viện Python chuyên dụng, cam kết trích xuất chính xác 100% dữ liệu gốc:

- **Gõ trực tiếp (CLI Prompt / Plain Text):** Nhận text thô qua dòng lệnh hoặc file `.txt`, `.md`.
- **Microsoft Word (`.docx`):** Sử dụng `python-docx` để duyệt trích xuất toàn bộ Heading, Paragraphs, Bullet points và Tables thành cấu trúc phân cấp Markdown.
- **Microsoft Excel (`.xlsx`):** Sử dụng `openpyxl` / `pandas` để đọc các Worksheets, chuyển đổi bảng dữ liệu User Story / API Matrix thành định dạng bảng Markdown có cấu trúc.

### 2.2. Dynamic Model Router & Fallback Strategy

Hệ thống không gắn chặt cứng (hardcode) model vào bất kỳ node nào. Một lớp **LLM Factory / Router** chịu trách nhiệm cấp phát model dựa trên cấu hình:

- **Hỗ trợ Multi-Provider:** Chuyển đổi linh hoạt giữa Anthropic, Google GenAI, OpenAI hoặc Local LLM.
- **Fallback Mode (Không cần Claude):** Khi không có `ANTHROPIC_API_KEY` hoặc muốn tiết kiệm chi phí, hệ thống tự động fallback:
  - Tech Lead / Reviewer: Chuyển sang `gemini-2.5-pro` (đủ mạnh về suy luận).
  - Developer / Tester: Dùng `gemini-2.5-flash` (tốc độ cao, chi phí rẻ).
- **Quản lý khóa tập trung:** Thay đổi model hoặc key chỉ qua một file `.env` hoặc `config/settings.py`.

### 2.3. Rules & Skills System (Tách biệt logic và quy tắc)

Bộ quy tắc không viết cứng trong code mà được lưu trữ dưới dạng tài liệu Markdown độc lập:

- **Coding Conventions:** Quy chuẩn đặt tên, cấu trúc thư mục, clean code.
- **Architectural Rules:** Các mẫu thiết kế bắt buộc (Repository Pattern, DTO validation, Error handling).
- **Review Checklist:** Tiêu chuẩn chấm điểm nghiêm ngặt mà Tech Lead dùng để duyệt hoặc từ chối code.

### 2.4. Knowledge Base Storage (Bộ nhớ tri thức)

Cung cấp ngữ cảnh cho các agent không bị hallucination:

- **Cấp độ 1 (File-based Context - PoC):** Thư mục `knowledge/` chứa tài liệu API, schema database, project template dạng Markdown/JSON. Agent đọc trực tiếp tài liệu này trước khi code.
- **Cấp độ 2 (Vector Database - Phase tiếp theo):** Sử dụng ChromaDB/FAISS để lưu trữ và truy vấn ngữ cảnh (RAG) khi repo phần mềm lớn dần.

---

## 3. Kiến trúc luồng trạng thái (State Graph Workflow)

```
 [Đầu vào: CLI Prompt / .docx / .xlsx]
                   │
                   ▼
  ┌─────────────────────────────────┐
  │      src/ingestor.py (Python)   │ (Dùng python-docx, openpyxl, pandas)
  │  Trích xuất & chuẩn hóa sang MD │ (Không dùng AI)
  └────────────────┬────────────────┘
                   │
                   ▼
         ┌───────────────────────────┐
         │     Node 1: Tech Lead     │ <--- Đọc: Rules & Architecture Specs
         │ (Claude Opus / Gemini Pro)│
         └─────────────┬─────────────┘
                       │
                       ▼
    ┌──────────────────────────────────────┐
    │          Node 2: Developer           │ <--- Đọc: Knowledge Base & Docs
    │       (Gemini Flash / Coder)         │◄────────────┐
    └──────────────────┬───────────────────┘             │
                       │                                 │
                       ▼                                 │ [FAILED & retries < 3]
         ┌───────────────────────────┐                   │
         │   Node 3: Code Reviewer   │ <--- Đọc: Review Checklist
         │ (Claude Opus / Gemini Pro)│───────────────────┘
         └─────────────┬─────────────┘
                       │
                       │ [PASSED hoặc vượt ngưỡng retry]
                       ▼
          [Xuất Artifacts / Tạo PR]
```

---

## 4. Cấu trúc thư mục dự án

```
ai-delivery-squad/
├── .env                  # Lưu trữ API Keys & cấu hình model
├── README.md             # Bản đặc tả thiết kế hệ thống
├── requirements.txt      # Thư viện phụ thuộc (LangGraph, docx, openpyxl...)
│
├── config/               # Cấu hình hệ thống & Rules
│   ├── settings.py       # Đọc .env, định cấu hình fallback và retry limit
│   └── llm_router.py     # LLM Factory: Cấp instance model theo vai trò
│
├── rules/                # Bộ quy chuẩn áp dụng cho quy trình (Rules & Skills)
│   ├── tech_lead_rules.md    # Rule lập kế hoạch và định nghĩa AC
│   ├── coding_standards.md   # Tiêu chuẩn code dành cho Coder
│   └── review_checklist.md   # Checklist bắt buộc khi Review code
│
├── knowledge/            # Tri thức dùng chung cho các Agent (Knowledge Base)
│   ├── architecture.md   # Cấu trúc tổng thể của project đích
│   └── common_errors.md  # Các lỗi thường gặp cần tránh
│
├── src/
│   ├── __init__.py
│   ├── ingestor.py       # Parser thuần Python: đọc text, docx, xlsx sang Markdown
│   ├── state.py          # Định nghĩa cấu trúc AgentState (Pydantic / TypedDict)
│   ├── nodes/
│   │   ├── __init__.py
│   │   ├── planner.py    # Node Tech Lead: Lập spec & AC
│   │   ├── developer.py  # Node Developer: Sinh code & test
│   │   └── reviewer.py   # Node Reviewer: Đánh giá theo checklist
│   └── graph.py          # Ghép nối LangGraph và điều kiện rẽ nhánh
│
└── main.py               # Entry point nhận input (file path hoặc prompt)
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
GEMINI_FLASH_MODEL="gemini-2.5-flash"

# Fallback Settings: Tự động đổi sang Gemini nếu không có Claude API Key
ENABLE_FALLBACK=true
```

---

## 6. Lộ trình triển khai (Roadmap)

- [x] Thiết kế kiến trúc tổng thể, Ingestor, Rule Engine và Knowledge Base specs.
- [ ] **Giai đoạn 1 (Input Ingestor & Router):** Viết `src/ingestor.py` đọc docx/xlsx và `config/llm_router.py` hỗ trợ fallback.
- [ ] **Giai đoạn 2 (State & Pipeline LangGraph):** Thiết lập `src/state.py`, nạp rules từ Markdown vào prompt từng node, ghép nối đồ thị 3 node hoàn chỉnh.
- [ ] **Giai đoạn 3 (Reviewer Structured Output):** Chuẩn hóa output review dạng JSON Pydantic để tự động hóa vòng lặp retry.
- [ ] **Giai đoạn 4 (Code Sandbox & Execution):** Tự chạy Unit Test thực tế qua subprocess trước khi đưa vào đánh giá logic.
