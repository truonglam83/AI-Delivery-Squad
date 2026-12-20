# Lộ trình

- [x] Đọc tài liệu (text, docx, xlsx), LLM router có fallback, rules loader.
- [x] Hệ thống khai báo agent, skill, workflow, contract và validator kiểm tra chéo.
- [x] Flow dự án và flow task theo bản chốt: H1 đến H9, Need test, Lead duyệt hướng xử lý, sub-agent review trước khi tạo MR, MR có sẵn reviewer khác người code, bỏ H5.
- [x] **Flow tự động**: 6 hội đồng debate (yêu cầu, kế hoạch, hướng xử lý, code, test, change request), cổng chỉ hỏi người khi cần, gói bằng chứng cuối task. Xem [DYNAMIC_WORKFLOW.md](DYNAMIC_WORKFLOW.md).
- [x] Khai báo version tài liệu và change request (workflow `change_request`, `task_doc_change`, worker gắn cờ issue).
- [x] Bộ skill đầy đủ cho mọi agent (50 skill) kèm check, và vòng cải thiện skill A10, W5, H10.
- [x] **Engine bước 1**: LangGraph chạy workflow YAML với agent giả, dừng ở cổng, duyệt bằng lệnh. Thử: `python -m src.engine demo`. Xem [ENGINE.md](ENGINE.md).
- [x] **Server nối UI với engine** (agent giả): `uvicorn server.app:app --port 8080` và `npm run dev`. Xem mục 6c của [ENGINE.md](ENGINE.md).
- [x] Chuẩn bị chạy thật: runner Claude, trần chi phí, lệnh `estimate` và `preflight`, GitHub thật, Agent SDK + MCP cho agent viết code, duyệt H1, H2 trên UI. Xem mục 6d của [ENGINE.md](ENGINE.md).
- [x] Đăng nhập GitHub, dự án thật (repo và role trong file dự án, collaborator vào chung), thao tác git (label, branch, issue, PR, merge, bug), PM tải tài liệu chạy flow dự án, loading khi chờ agent.
- [x] **Knowledge graph dự án**: docs, registry, code, artifact engine lưu SQLite, agent hỏi qua `kg_search`, `kg_explain`, `kg_read`, `kg_impact`, `kg_path`. Xem [KNOWLEDGE_GRAPH.md](KNOWLEDGE_GRAPH.md).
- [ ] Chạy thật lần đầu trên repo thử.
- [x] UI theo role chạy trên mock API (xem [ARCHITECTURE.md](ARCHITECTURE.md), mục UI theo role).
- [x] **Thu gọn về một dự án** (19/12/2026): bỏ nhiều workspace, nhiều repo và trang tạo/chọn repo; dự án mới thì đổi file cấu hình, dùng nguyên workflow. Xem [DECISIONS.md](DECISIONS.md) mục 9.

---

Quay lại [README](../README.md).
