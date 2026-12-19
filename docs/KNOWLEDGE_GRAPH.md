# Knowledge graph dự án (`src/kg/`)

Mỗi dự án đều có docs, yêu cầu, task, API, bảng DB. Để dạng file thì mỗi lần agent (hay người) cần tra là phải
đọc lại cả file: chậm, tốn token, khó tìm quan hệ ("đổi REQ-001 thì task nào bị chạm?"). Knowledge graph đọc các
nguồn đó **một lần**, lưu vào **database** thành node và cạnh, rồi cho agent hỏi qua MCP: lấy vài node thay vì cả file.

File markdown vẫn là nguồn gốc (review, diff trên git như cũ). Graph chỉ là lớp index, build lại tự động khi nguồn đổi.

## Đưa dự án vào là graph tự dựng, tuần tự

Áp dụng cho **dự án đang chạy và mọi workflow của nó** (project, task, change_request...), không cần chạy lệnh tay.
Hệ thống chạy một dự án (khai trong `ADS_PROJECT_FILE`, xem [DECISIONS.md](DECISIONS.md) mục 9); có dự án mới thì đổi
file dự án, graph tự dựng lại từ đầu theo cùng các bước dưới đây. Engine chạy
workflow bằng `stream` và sau **mỗi bước** gọi `KnowledgeSync.on_step` (`src/kg/sync.py`):

1. Lúc bắt đầu: index repo của dự án (`ADS_REPO_DIR` hoặc bản clone server tạo cho repo trong file dự án).
2. Sau mỗi bước: state mới của run vào graph ngay. Gộp tài liệu → section tài liệu khách; phân tích phạm vi → REQ;
   story → US, AC, BR; thiết kế → API, bảng, component; chia task → TASK; tạo issue, phân công → issue, người;
   mỗi run task → TC, BUG.
3. Incremental theo sha nên bước không đổi state thì không tốn gì. Index lỗi chỉ ghi log, không làm dừng flow.
4. Agent viết code (Agent SDK) nhận `SQUAD_KG_DB`, `SQUAD_KG_PROJECT` của dự án đang chạy, nên `kg_*` hỏi đúng graph.

DB nằm cạnh DB engine: `.runs/engine.sqlite` → `.runs/knowledge.sqlite`; server bản thật `project-<owner>-<repo>.sqlite` →
`project-<owner>-<repo>-knowledge.sqlite`. Mỗi repo một file, nên đổi dự án không lẫn graph.
Tắt bằng `Engine(..., knowledge=False)`. `python -m src.engine status <run>` in thêm một dòng graph đã có gì.

![Đưa dự án vào: mỗi bước của workflow ghi vào knowledge graph](img/knowledge-graph-onboarding.png)

## Kiến trúc

![Flow knowledge graph: nguồn → trích → SQLite → agent, HTML, CLI](img/knowledge-graph-flow.png)

## 1. Flow

```mermaid
flowchart LR
    subgraph N[1. Nguồn]
      D[Docs repo<br/>docs, rules, knowledge, SKILL.md]
      R[Registry<br/>agents, skills, workflows, tools]
      C[Code Python]
      K[Tài liệu khách<br/>docx, xlsx qua ingestor]
      A[Artifact engine<br/>REQ, US, AC, TASK, TC, BUG, API, bảng]
      G[graphify graph.json<br/>tuỳ chọn]
    end
    X[2. Extractor<br/>parse thuần, không LLM<br/>EXTRACTED / INFERRED]
    DB[(3. SQLite<br/>kg_nodes, kg_edges,<br/>kg_sources, kg_fts)]
    subgraph U[4. Dùng]
      M[Agent qua MCP<br/>kg_search, kg_explain, kg_read,<br/>kg_impact, kg_path]
      H[Trang graph HTML]
      L[CLI cho người]
    end
    D & R & C & K & A --> X -->|upsert theo nguồn| DB
    G -.->|nạp thẳng| DB
    DB --> M & H & L
    X -. sha đổi mới index lại .-> X
```

1. **Nguồn**: docs và registry của repo, code Python, tài liệu khách (qua `src/ingestor.py`), và artifact engine sinh
   ra ở mỗi run (ScopeAnalysis, StoryBacklog, TaskPlan, ApiContract, DataModel, TestSuite, BugReportSet, IssueSet,
   AssignmentPlan, TechSpec...).
2. **Trích** (`src/kg/extract.py`): không gọi LLM, chạy vài giây cho cả repo.
   - Markdown → node `doc` cho file, `section` cho mỗi heading (giữ file:dòng và đoạn văn), cạnh `contains`, `links_to`.
   - YAML → `agent`, `skill`, `tool`, `workflow`, `step`; cạnh `has_skill`, `can_use`, `follows_rule`, `uses_tool`,
     `consumes`, `produces`, `runs`, `run_by`, `next`.
   - Code → `code`, `class`, `function`, `contract`; cạnh `defines`, `imports`, `defined_in`.
   - Artifact → mọi phần tử có ID chuẩn (REQ-001, US-001, AC-001, BR-001, TASK-001, TC-001, BUG-001, RISK-01) thành node,
     các field `requirement_ids`, `story_ids`, `ac_ids`, `depends_on`, `case_id`... thành cạnh `refines`, `implements`,
     `covers`, `depends_on`, `found_by`. Endpoint API và bảng DB thành node `api`, `entity`; issue và người phụ trách
     thành `issue`, `person`.
   - Mỗi cạnh có độ tin cậy như graphify: `EXTRACTED` (ghi rõ trong nguồn) hoặc `INFERRED` (tên skill, contract, ID,
     đường dẫn API, tên bảng được nhắc trong đoạn văn → cạnh `mentions`).
3. **Database** (`src/kg/store.py`): SQLite, cùng kiểu với `.runs/engine.sqlite`, không cần dựng server.
   Cột `project` là nhãn dự án (tên trong file dự án; riêng repo squad này dùng nhãn `squad`).

   | Bảng | Nội dung |
   |---|---|
   | `kg_nodes` | id, kind, name, summary, body (đoạn gốc), source, line_start, line_end, origin |
   | `kg_edges` | src, dst, rel, confidence, origin |
   | `kg_sources` | origin (file hoặc run) → sha: chạy lại chỉ index nguồn đổi, gỡ nguồn đã xoá |
   | `kg_fts` | FTS5 trên name/summary/body đã bỏ dấu tiếng Việt, xếp hạng bm25 |

4. **Dùng**: agent hỏi qua MCP, người xem trang HTML hoặc dùng CLI.

## 2. Agent dùng thế nào

Mọi agent có thêm 5 tool chỉ đọc (khai báo ở `mcp/server.py`, cho phép ở `src/mcp_gateway/connect.py`):

| Tool | Làm gì |
|---|---|
| `kg_search(query, kind?)` | Tìm node theo từ khoá, gõ có dấu hay không dấu đều được. Trả id, loại, tóm tắt, file:dòng |
| `kg_explain(node)` | Node và mọi quan hệ ra/vào |
| `kg_read(node)` | Đọc đúng đoạn gốc (một section, một hàm, một artifact), không đọc cả file |
| `kg_impact(node)` | Đổi node này thì gì bị ảnh hưởng: story, AC, task, test case, API, đoạn tài liệu nhắc tới |
| `kg_path(a, b)` | Đường quan hệ ngắn nhất, ví dụ BUG-001 nối tới REQ-001 thế nào |

Lần đầu gọi mà DB chưa có dữ liệu của dự án, server tự index worktree. DB và dự án đọc từ `SQUAD_KG_DB`
(mặc định `.runs/knowledge.sqlite`) và `SQUAD_KG_PROJECT` (mặc định `squad`).

Ví dụ thật trên repo này:

```
$ python -m src.kg explain skill:analyze-scope
- skill:analyze-scope [skill] Phân tích phạm vi — PM đọc tài liệu, chốt mục tiêu, ... (skills/analyze-scope/skill.yaml:1-29)
Quan hệ (7 ra, 5 vào):
  --consumes--> contract:DocumentBundle
  --follows_rule--> rule:pm_rules
  --produces--> contract:ScopeAnalysis
  --uses_tool--> tool:docs.read
  <--has_skill-- agent:pm (PM Agent)
  <--runs-- step:project/analyze_scope
  ...
```

Trên artifact mẫu của dự án tính thuế:

```
$ python -m src.kg --project demo-thue impact REQ-001
Nếu đổi requirement:REQ-001, 7 node có thể bị ảnh hưởng:
acceptance (3): AC-001, AC-002, AC-003 (has qua story:US-001)
task (2): TASK-001 Bảng tax_brackets và migration, TASK-002 API tính thuế lũy tiến (implements qua story:US-001)
story (1): US-001 (refines)
api (1): POST /api/tax/calculate (covers qua acceptance:AC-002)
```

## 3. Lệnh

```bash
python -m src.kg build                    # index docs, registry, code của repo (incremental, bỏ qua tests/)
python -m src.kg docs <thư mục>           # index tài liệu khách (docx, xlsx, md, txt)
python -m src.kg runs                     # index artifact của mọi run trong .runs/engine.sqlite
python -m src.kg artifacts state.json     # index artifact từ file JSON (tên state -> contract)
python -m src.kg graphify graph.json      # nạp graph.json do graphify sinh ra
python -m src.kg search "debate leo thang" [--kind skill]
python -m src.kg explain|read|impact <id hoặc tên>
python -m src.kg path BUG-001 REQ-001
python -m src.kg stats                    # số node, cạnh, node trung tâm
python -m src.kg html --out .runs/knowledge.html   # trang graph tương tác (vis-network)
python -m src.kg measure                  # đo token: đọc file so với hỏi graph
```

Mặc định lệnh dùng nhãn dự án trong `ADS_PROJECT_FILE` (không có thì `squad`, chính repo này). `--project <nhãn>` để
chọn nhãn khác, `--db <file>` để trỏ sang DB graph của server (vd `.runs/project-acme-tinh-thue-knowledge.sqlite`; chế độ local là `.runs/server-knowledge.sqlite`).

## 4. Tiết kiệm token đo được

`python -m src.kg measure` trên repo này (ngày 16/12/2026). Cách cũ: tìm file chứa đủ từ khoá rồi đọc cả file (tối đa
5 file). Cách mới: `kg_search` + `kg_explain` + `kg_read` node đầu. Ước lượng 3,5 ký tự/token, không gọi API.

| Câu hỏi | Cách cũ (đọc file) | Knowledge graph | Tiết kiệm |
|---|---:|---:|---:|
| debate hướng xử lý leo thang người | 28,282 (3 file) | 1,104 | 96% |
| git_push chặn nhánh develop | 1,410 (1 file) | 761 | 46% |
| skill nào tạo TaskPlan | 28,245 (3 file) | 1,006 | 96% |
| quy tắc đặt tên nhánh feature | 6,461 (2 file) | 1,026 | 84% |
| AutonomyPolicy min_confidence | 2,817 (1 file) | 728 | 74% |
| repo_map cache theo commit | 3,258 (2 file) | 627 | 81% |
| agent reviewer được dùng tool nào | 41,267 (5 file) | 841 | 98% |
| migration reversible | 12,416 (5 file) | 934 | 92% |
| **Tổng** | **124,156** | **7,027** | **94%** |

Đây là cận trên của phần tiết kiệm: agent đôi khi cần gọi thêm `kg_read` vài node nữa khi node đầu chưa đúng.
Tìm kiếm là từ khoá (FTS5) cộng ưu tiên thực thể trùng tên, nên câu hỏi kiểu quan hệ ("skill nào tạo X") nên đi
`kg_search X` rồi `kg_explain`.

## 5. Khi nào build lại

- Dự án chạy qua engine: tự động sau mỗi bước (mục đầu tài liệu), không cần làm gì.
- Repo squad này (docs, skill, agent): `python -m src.kg build` sau khi merge. Chỉ file đổi được index lại (so sha);
  đổi tên skill, contract thì các file markdown nhắc tới cũng được index lại.
- Nạp tay khi cần: `python -m src.kg runs` (run cũ trong DB engine), `python -m src.kg docs <thư mục>` (tài liệu ngoài engine).
- Đổi cách trích trong `extract.py` thì tăng `EXTRACTOR_VERSION` trong `build.py` để mọi nguồn được index lại.

## 6. Chưa làm (bước sau)

- **Vector search** cho câu hỏi theo ý nghĩa (không trùng từ khoá). Đường đơn giản: thêm cột embedding vào
  `kg_nodes` bằng `sqlite-vec`, hoặc chuyển Postgres + pgvector khi nhiều máy dùng chung.
- **Trích bằng LLM** cho tài liệu khách (thực thể nghiệp vụ, quy tắc ẩn trong văn bản), cạnh đánh dấu `INFERRED`.
  Hiện tài liệu khách mới tách theo heading.
- **Tab graph trên UI**: server trả `kg_nodes`/`kg_edges` của dự án qua `/api/project`, web vẽ bằng Cytoscape.js. Hiện có trang
  HTML xuất tĩnh.
