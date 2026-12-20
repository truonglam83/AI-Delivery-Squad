# Nhật ký quyết định

Các điều đã chốt với Tom, theo thứ tự thời gian. **Mục 8 (flow tự động bằng hội đồng debate) thay cho phần duyệt người ở mục 2, 3, 4**; các dòng bị thay có ghi chú ⟶ mục 8. Khi làm tiếp ở phiên sau, đọc file này trước để không bàn lại điều đã chốt. Quyết định sau thắng quyết định trước nếu mâu thuẫn.

Tài liệu đi kèm:
- [README.md](../README.md): tổng quan; chi tiết ở [WORKFLOW.md](WORKFLOW.md), [ARCHITECTURE.md](ARCHITECTURE.md), [GETTING_STARTED.md](GETTING_STARTED.md), [ROADMAP.md](ROADMAP.md).
- [docs/AGENTS_AND_SKILLS.md](AGENTS_AND_SKILLS.md): mô tả mọi agent và skill (sinh tự động bằng `python -m src.registry catalog`).
- [docs/ENGINE.md](ENGINE.md): engine là gì, còn thiếu gì, làm theo bước nào.
- [docs/SKILL_SYSTEM.md](SKILL_SYSTEM.md): cách khai báo agent, skill, workflow.
- Bản chốt flow có sơ đồ: https://claude.ai/artifact/NHa2XVfTsVPmwCL1n3MRtg
- Skill theo agent (bản hoàn chỉnh): https://claude.ai/artifact/MbBvPsXrmJ7QsrKwGN3wgv
- Cách src chạy và việc làm tiếp: https://claude.ai/artifact/G1JhUejArNVPBPg7vf8xYL

---

## 1. Nguyên tắc nền

1. **Agent tự làm mọi việc, con người chỉ duyệt** và bắt lỗi cơ bản ở các cổng H1 đến H10. ⟶ mục 8: người chỉ chốt khi hội đồng gọi và verify bằng chứng.
2. Agent được gọi **sub-agent** (ví dụ A8 review trước khi tạo MR). Sub-agent không có quyền rộng hơn agent cha.
3. **Agent khai báo bằng YAML** (`agents/`, `skills/`, `workflows/`), phần chạy viết bằng Python. Validator kiểm chéo mọi khai báo trước khi chạy.
4. **GitHub là nguồn sự thật.** Hướng xử lý, kết quả review, nhận xét ở mọi cổng, kết quả test, file xlsx đều được post thành comment lên issue hoặc MR. UI chỉ hiện tóm tắt, link và nút bấm.
5. Giữ LangGraph làm phần điều phối (xem mục 6).

## 2. Flow dự án (tài liệu tới issue)

1. Tài liệu → W1 đọc thành Markdown → A1 PM và A2 BA tranh luận → yêu cầu đã chốt → **H1 PM/BA duyệt** → A3 thiết kế, chia task → **H2 duyệt** → (⟶ mục 8: hội đồng yêu cầu, hội đồng kế hoạch; H1, H2 chỉ khi cần) → W2 tạo issue → W3 chia việc.
2. **Dev mặc định fullstack.** A3 chia task theo story, mỗi task một dev làm từ DB tới FE, không chia FE/BE, không có label `layer:`.
3. W3 chia đều theo điểm; mỗi task có sẵn reviewer và tester; **Lead chia theo task** (theo điểm), không cố định một người.
4. Label issue: `task` và `bug`. Nhánh gốc là `develop`.

## 3. Flow task (mỗi issue một luồng)

1. A4 viết test case dạng spec từ AC trước khi code.
2. **H3** dev được assign bấm Run trên UI. ⟶ mục 8: mặc định tự chạy.
3. A5 **đề xuất hướng xử lý** (cách làm, file đụng tới, rủi ro; chỉ đọc code). Không gọi là "lập kế hoạch đổi code".
4. **H4 Lead duyệt hướng xử lý và test case cho mọi task** (đã chọn "Lead duyệt mọi task", không chỉ task lớn). ⟶ mục 8: hội đồng hướng xử lý chốt, Lead chỉ khi được gọi.
5. A6 viết test tự động, test phải **fail** trước khi có code (ghi rõ đỏ/xanh, bỏ cách "chấm 100 điểm").
6. A7 code tới khi mọi test pass, không được sửa test. A7 tự review (self-review), rồi A8 soát bảo mật và chất lượng test trước khi tạo MR.
7. W2 mở MR ghi `Refs #issue`, **assign dev đã code**, **add reviewer là dev khác người code**.
8. **Bỏ cổng H5.** Việc duyệt code gộp vào **H6** do dev reviewer làm. ⟶ mục 8: hội đồng code review chốt, H6 chỉ khi được gọi.
9. Approve → merge vào `develop` → issue sang **Need test**, assign tester → **H7** tester bấm Run (⟶ mục 8: tự chạy) → A9 chạy test case, chụp màn hình khoanh chỗ được test → **H8** tester xác nhận (⟶ mục 8: hội đồng kết quả test chốt, H8 chỉ khi được gọi).
10. Bug: A9 soạn bug report kèm ảnh, W2 log bug link issue gốc, A5 phân tích root cause rồi đề xuất lại, đi lại toàn bộ. Khi chạy lại, A9 kiểm từng bug đã sửa.
11. Done: W4 xuất xlsx test case, **cột Evidence nhúng ảnh**; W2 kiểm test pass hết rồi đóng bug và issue gốc.
12. **H9**: vòng code hoặc vòng bug quá 4 lần thì Lead quyết tiếp tục hay dừng (blocked).

## 4. Cách duyệt ở cổng

1. Người duyệt bấm **Check**, A8 soạn sẵn review; người đọc, sửa, bấm **Submit**. Giữ nguyên khi người được gọi; màn hình thêm lý do và biên bản debate (mục 8).
2. Format chung: dòng `Kết quả: Approve | Change request | Reject`, sau đó `Nội dung:` ghi góp ý. Reject chỉ dùng ở H9.
3. Comment và đề xuất post lên GitHub viết theo văn phong công sở IT, mở đầu **"Dear @…"**, kể cả đề xuất ở Todo.

## 5. Khi khách đổi tài liệu (version và change request)

1. PM tải tài liệu mới lên dự án; W1 đọc thành v2, v1 vẫn là baseline cho tới khi duyệt.
2. A1, A2 so sánh, lập change request; **H1** duyệt hết, một phần, hoặc hoãn.
3. A2 sửa story, A3 sửa thiết kế và task; W2 đặt baseline mới, ghi version lên issue.
4. Theo trạng thái issue: Todo → cập nhật test case và comment; In progress tới Testing → gắn label `doc-changed`, chạy flow `task_doc_change` (đánh giá ảnh hưởng, đề xuất lại, Lead duyệt lại); Done → **không mở lại**, tạo issue `change-request` mới link issue cũ; story bị bỏ → đóng issue có lý do hoặc tạo task gỡ tính năng.
5. Điểm kiểm version tự động ở H3, H4, H6 (trước merge) và Done.

## 6. Skill và cách cải thiện

1. Mỗi agent có bộ skill đầy đủ (50 skill, 15 agent). SKILL.md có 4 mục bắt buộc: Mục tiêu, Cách làm (Bước N), Đầu ra mẫu, Không được làm.
2. Mỗi skill có check: `schema`, `script` hoặc `llm`. Mức blocker thì chạy lại, major/minor thì ghi cho người duyệt thấy.
3. **Skill được cập nhật dần sau mỗi lần chạy thử**: A10 Skill Coach gom lỗi lặp lại, đề xuất bản sửa, W5 chạy regression trên ví dụ đã lưu, **H10** Lead duyệt. H10 nằm ngoài flow task nên không làm chậm task.

## 7. Engine và cách chạy thử (13/12/2026)

1. Cần **một project chạy thật** để kiểm và cải thiện skill, agent dần dần.
2. Engine chưa có. Hướng đã chọn: **LangGraph** đọc YAML dựng đồ thị, lưu state SQLite, dừng ở cổng và chạy tiếp khi người duyệt; **Claude Agent SDK** cho agent cần tool (A5, A6, A7, A9); Claude API cho skill chỉ trả JSON; verifier khác họ model (Gemini) gọi API trực tiếp; worker là Python thường.
3. **Agent team** của Claude Code đang thử nghiệm và chỉ chạy tương tác, nên "team" được mô phỏng bằng GitHub: issue là danh sách việc, comment là hộp thư. **Dynamic agent** là agent dựng lúc chạy từ YAML và được validator kiểm.
4. Đã chọn **làm engine bước 1 ngay** (đã xong, `python -m src.engine demo`): chạy flow với agent giả (lấy "Đầu ra mẫu" trong SKILL.md) và GitHub giả, có lệnh run/approve/status. Chi tiết các bước ở [ENGINE.md](ENGINE.md).
5. Chưa chốt: chạy thử đầu tiên ở đâu (đề xuất: repo private riêng với tài liệu mẫu trong `samples/`), model cụ thể cho từng vai, giới hạn chi phí mỗi task, engine chạy ở máy nào.
6. Tom chọn **làm server nối UI với engine trước** (trước khi gọi Claude thật và trước MCP). Đã có `server/` chạy với agent giả.
7. MCP: trước mắt chỉ GitHub. Đề xuất dùng MCP chính thức của GitHub cho issue/PR/code, cộng một MCP "project context" tự viết đọc wiki của repo (engine ghi kết quả đã duyệt lên wiki), gắn chung với `server/`. Chưa làm.

## 8. Flow tự động bằng hội đồng debate (14/12/2026)

Quyết định này thắng các mục 3 và 4 ở chỗ mâu thuẫn. Chi tiết: [DYNAMIC_WORKFLOW.md](DYNAMIC_WORKFLOW.md).

1. Tom chốt hướng **tự động hoá hoàn toàn**: người bấm chạy → các agent tự debate để phân tích → ra kết quả cuối cho người review. Người chỉ nhúng tay khi debate xong mà cần người chốt chặn.
2. Mục đích: cách cũ chậm vì chờ review từng bước. Trao quyền cho agent; người chỉ **verify bằng chứng** (ảnh, JSON, file test case pass) và source.
3. Thêm node `debate` (hội đồng agent nói lần lượt theo góc nhìn, người đề xuất bảo vệ, trọng tài A11 Moderator độc lập chấm) ở 5 chỗ: yêu cầu, kế hoạch, hướng xử lý, code review, kết quả test. Thay vòng PM ⇄ BA cũ (`critique-requirements` đã bỏ).
4. H1, H2, H4, H6, H8 thành cổng `escalation`: debate đồng thuận thì tự qua. Luật gọi người do engine áp (`ProjectConfig.autonomy`): hết số vòng, tin cậy dưới ngưỡng, rủi ro cao, còn agent phản đối, hoặc cổng nằm trong `always_human`.
5. H3, H7 (bấm Run) mặc định tắt: task tự chạy ngay sau flow dự án, QA Runner tự chạy sau merge. Bật lại bằng `manual_task_start`, `manual_test_start`.
6. Bỏ cổng `dev_fix`: Change request ở H6 hoặc debate code "revise" thì Dev Agent tự sửa và push lên cùng MR.
7. Cuối task có **gói bằng chứng** (W4 `build-evidence-pack`) post lên issue; đủ thì tự đóng, thiếu thì gọi tester (`g_evidence`). Tool đóng issue vẫn kiểm test pass như cũ.
8. H9 giữ nguyên: vòng sửa quá giới hạn thì Lead quyết.
9. Change request khi khách đổi tài liệu cũng qua hội đồng (`debate_change`: BA, Tech Lead, QA dự bị, PM bảo vệ); H1 chỉ khi hội đồng gọi. Flow `task_doc_change` dùng hội đồng hướng xử lý như flow task.

## 9. Một dự án (19/12/2026)

Quyết định này thắng mọi chỗ nói về "nhiều workspace", "bật repo thành workspace" hay "kết nối git cấp hệ thống" ở tài liệu cũ.

1. Tom thu gọn phạm vi: **hệ thống chỉ chạy một dự án**, gắn với một repo GitHub. Bỏ trang danh sách và tạo workspace, ô chọn workspace trên thanh trên, trang kết nối git và SSH key chung. Các trang còn lại giữ nguyên như cũ.
2. Dự án khai trong file cấu hình `ADS_PROJECT_FILE` (tên, repo, thành viên). **Dự án mới thì dùng nguyên workflow**: sửa file dự án hoặc trỏ sang file khác, khởi động lại server. Workflow, agent, skill, rules và luật `autonomy` dùng chung, không cấu hình lại.
3. API gọn lại dưới `/api/project` (thay `/api/workspaces/:id`); bỏ các endpoint tạo, xoá workspace và liệt kê repo. Chi tiết: [project-api.md](project-api.md).
4. Token ghi repo: `GITHUB_TOKEN` nếu có, không thì token của PM đăng nhập đầu tiên (thay cho token của người bật workspace). PM sửa role ở trang Repo & thành viên, server lưu bản sửa.
5. Dữ liệu run mỗi repo ở file SQLite riêng, nên đổi dự án không lẫn dữ liệu.

## 10. Knowledge graph dự án (16/12/2026, cập nhật 19/12 theo mục 9)

Chi tiết: [KNOWLEDGE_GRAPH.md](KNOWLEDGE_GRAPH.md).

1. Tom đề xuất: docs để dạng file thì tra lại phải đọc file, lâu và tốn token. Đọc file → **database** → graph để tìm nhanh.
2. Markdown vẫn là nguồn gốc; graph là lớp index build lại tự động (incremental theo sha từng nguồn).
3. Lưu **SQLite** cạnh DB engine (`.runs/knowledge.sqlite`, server bản thật `project-<owner>-<repo>-knowledge.sqlite`), có FTS5 bỏ dấu tiếng Việt. Mỗi repo một file theo mục 9. Chưa dùng Neo4j; khi cần nhiều máy dùng chung thì chuyển Postgres giữ nguyên bảng.
4. Trích không dùng LLM (markdown, YAML, AST, artifact theo ID chuẩn). Cạnh gắn `EXTRACTED`/`INFERRED` như graphify; có lệnh nạp `graph.json` của graphify.
5. Agent nào cũng có 5 tool chỉ đọc `kg_search`, `kg_explain`, `kg_read`, `kg_impact`, `kg_path`. Đo trên 8 câu hỏi mẫu: 124k → 7k token (−94%).
6. Tom chốt: **đưa dự án vào là làm tuần tự**, không chạy tay. Engine index sau từng bước của mọi workflow (repo của dự án lúc bắt đầu, rồi tài liệu, REQ, US/AC, thiết kế, TASK, issue, TC/BUG). Theo mục 9 hệ thống chỉ chạy một dự án; dự án mới (đổi file dự án) thì graph dựng lại từ đầu bằng đúng các bước đó. Lỗi index không dừng flow.
7. Chưa làm: vector search, trích bằng LLM cho tài liệu khách, tab graph trên UI.

## 11. Merge sau H11, test trên develop mới nhất (20/12/2026)

Quyết định này thắng mục 7 và mọi chỗ nói "merge sau H6" hay "bug mở MR mới" ở tài liệu cũ.

1. Tom đổi flow: H6 (reviewer chốt) **không merge nữa**. MR chỉ merge vào `develop` sau khi Lead duyệt evidence ở H11, và chỉ khi CI xanh.
2. Rule chạy test: trước khi test, W2 kéo `develop` mới nhất vào branch của task ngay trên GitHub (skill `sync-branch`), rồi QA Runner pull branch đó để chạy. Xung đột thì Dev Agent tự gộp, không rebase, không force-push.
3. Rule debate kết quả test: trước debate (và trước merge), W2 kiểm branch có tụt `develop` không (`check-branch-fresh`). Tụt thì task bị trả về: engine post comment **Change request** lên MR (cùng format kết quả cổng), quay lại bước cập nhật MR (`sync_pr`), hội đồng review lại MR rồi test lại.
4. Tom nói cả "develop" và "main": nhánh gốc là `ADS_BASE_BRANCH` (mặc định `develop`), vì task tách từ develop và MR vào develop; main chỉ nhận release từ develop.
5. Vì task chưa merge lúc test, bug sửa **trên cùng MR** của task. Task đã merge từ flow cũ thì vẫn mở MR mới cho bug.
6. Trạng thái thêm chuyển `testing → in_review` (branch tụt develop: cập nhật MR, review và test lại).

## 12. Giảm chi phí cho tài khoản 100 USD (20/12/2026)

1. Skill soạn chữ chạy **Claude Haiku** (tầng `light`, khai `model: light` trong `skill.yaml`, ghi đè tầng của agent): `draft-gate-review` (nháp review ở cổng), `draft-bug-report` (soạn bug). Trọng tài debate vẫn ở tầng verifier vì quyết định đi tiếp hay gọi người.
2. **PM và BA dùng Sonnet** (tầng `analysis`). Opus chỉ còn cho thiết kế (Tech Lead, Solution) và Verifier.
3. **Review AI trước MR còn một lượt** (`review_ai`, tự soát luôn bảo mật và chất lượng test), bỏ `self_review`, `review_security`, `review_tests` khỏi workflow task. Sau đó là hội đồng debate code và reviewer người ở H6, Leader duyệt ở H11. Skill cũ vẫn giữ trong `skills/` nếu cần bật lại.
4. **Hội đồng tối đa 3 agent chính**, agent thêm để dự bị (trọng tài mời khi cần). Validator chặn hội đồng quá 3 ghế chính. **Tối đa 2 vòng** (`debate_max_rounds: 2`).
