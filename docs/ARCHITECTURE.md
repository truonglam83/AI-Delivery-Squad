# Kiến trúc: agent, khai báo, cấu trúc thư mục, UI

## Agent và worker

| Mã | Tên | File | Việc chính | Quyền | Model |
|---|---|---|---|---|---|
| A1 | PM Agent | `agents/pm.yaml` | Phân tích phạm vi, phản biện, chốt yêu cầu | Đọc | Suy luận |
| A2 | BA Agent | `agents/ba.yaml` | Viết và sửa user story, AC | Đọc | Suy luận |
| A3 | Tech Lead Agent | `agents/tech_lead.yaml` | Thiết kế, chia task | Đọc | Suy luận |
| A4 | QA Designer | `agents/qa_designer.yaml` | Test case phủ mọi AC | Đọc | Thực thi |
| A5 | Solution Agent | `agents/solution.yaml` | Đề xuất hướng xử lý task cho Lead duyệt | Đọc | Suy luận |
| A6 | Test Writer | `agents/test_writer.yaml` | Test tự động trước khi code, test tái hiện bug | Ghi | Thực thi |
| A7 | Dev Agent | `agents/dev.yaml` | Code cho mọi test pass, sửa bug theo root cause | Ghi | Thực thi |
| A8 | Review Agent | `agents/reviewer.yaml` | Một lượt review AI trước khi tạo MR (gồm cả bảo mật và chất lượng test); soạn sẵn review ở mọi cổng người duyệt | Đọc | Verifier |
| A9 | QA Runner | `agents/qa_runner.yaml` | Chạy test case, chụp màn hình khoanh chỗ được test, viết bug, kiểm lại bug đã sửa | Đọc | Verifier |
| A11 | Debate Moderator | `agents/moderator.yaml` | Trọng tài độc lập của mọi hội đồng debate: kết luận đồng thuận, sửa tiếp hay gọi người | Đọc | Verifier |
| A10 | Skill Coach | `agents/skill_coach.yaml` | Gom lỗi lặp lại sau các lần chạy, đề xuất sửa skill cho H10 duyệt | Đọc | Suy luận |
| W1 | Ingestor | `agents/ingestor.yaml` | Đọc tài liệu thành Markdown | | Không dùng LLM |
| W2 | GitHub Sync | `agents/github_sync.yaml` | Issue, MR, merge, label trạng thái, bug, đóng issue | Ghi | Không dùng LLM |
| W3 | Assigner | `agents/assigner.yaml` | Chia đều task, chọn sẵn reviewer và tester | Ghi | Không dùng LLM |
| W4 | Test Report | `agents/test_reporter.yaml` | Xuất file xlsx test case kèm ảnh; gói bằng chứng cuối task cho người verify | Ghi | Không dùng LLM |
| W5 | Skill Regression | `agents/skill_regression.yaml` | Chạy skill cũ và mới trên ví dụ đã lưu trước H10 | Đọc | Không dùng LLM |

Model (tầng khai trong YAML agent, model thật trong `config/models.yaml`): **Suy luận** (thiết kế: Tech Lead, Solution) là Claude Opus; **Phân tích** (PM, BA) là Claude Sonnet; **Thực thi** là Claude Sonnet; **Verifier** là Claude Opus, đã chốt sẽ đổi sang họ model khác Thực thi (ví dụ Gemini Pro); **Nhẹ** là Claude Haiku, dùng cho skill soạn chữ khai `model: light` trong `skill.yaml` (nháp review ở cổng, soạn bug).

---

## Cách hệ thống được khai báo

Mọi agent, skill và workflow là file khai báo, có validator kiểm tra chéo. Chi tiết: [SKILL_SYSTEM.md](SKILL_SYSTEM.md).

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

## Cấu trúc thư mục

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
├── docs/              # tài liệu chi tiết: GETTING_STARTED, WORKFLOW, ARCHITECTURE, DECISIONS, ENGINE...
├── samples/           # tài liệu mẫu docx, xlsx
├── server/            # FastAPI: đăng nhập GitHub, dự án duy nhất (khai trong file cấu hình), gọi engine
├── web/               # UI theo role (bản thật gọi server, bản demo dùng mock)
└── tests/
```

---

## UI theo role

Thư mục [`web/`](../web/README.md) chứa UI của dự án đang chạy: My Tasks theo role, danh sách Task & Bug, Task Detail với sơ đồ workflow đang chạy tới agent nào, PM Overview, Duyệt evidence và Repo & thành viên. Chạy `cd web && npm install && npm run dev` (bản thật) hoặc `npm run dev:demo` (bản demo). Hợp đồng với backend ở [`docs/project-api.md`](project-api.md).

---

Quay lại [README](../README.md).
