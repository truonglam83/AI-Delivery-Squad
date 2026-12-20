# Flow và nguyên tắc vận hành

Bản đầy đủ của flow tóm tắt trong README. Luật debate, luật gọi người và gói bằng chứng chi tiết hơn: [DYNAMIC_WORKFLOW.md](DYNAMIC_WORKFLOW.md).

## Nguyên tắc nền

- **Agent làm việc chính.** Phân tích, viết yêu cầu, thiết kế, chia task, viết test, code, review, chạy test và log bug đều do agent làm.
- **Agent tự debate, người chỉ chốt khi cần.** Mỗi kết quả quan trọng qua một hội đồng agent và trọng tài độc lập. Đồng thuận thì tự đi tiếp; các cổng H1, H2, H4, H6, H8 chỉ hỏi người khi hội đồng không tự chốt được (luật `autonomy` của dự án). Cuối task Lead review evidence trên git và approve ở H11 (luôn là người). H9 vẫn luôn là người quyết.
- **Agent có thể chia việc cho sub-agent.** Ví dụ QA Runner chạy song song từng test case. Quyền của sub-agent không được rộng hơn agent cha.
- **Kiểm tra độc lập.** Agent kiểm tra (A8 Review, A9 QA Runner) chỉ được đọc và chạy model khác với Dev Agent. Người review luôn khác người code.
- **Done do tool chốt.** Issue chỉ đóng khi lần chạy test gần nhất pass hết, không dựa vào lời agent.
- **Agent chỉ thao tác qua MCP.** Agent AI đọc rules, skills và gọi tool (repo, git, GitHub) qua MCP server `mcp/`. Server chỉ mở đúng tool trong `tools_allowed` của agent, chặn push lên `main`/`develop` và ghi log mọi lần gọi. Workflow không đổi: MCP là cách agent làm việc *bên trong* mỗi bước, không phải một bước mới. Chi tiết: [mcp/README.md](../mcp/README.md).

---

## Flow

Flow tự động: **người bấm chạy một lần, hội đồng agent tự debate và tự chốt; người chỉ được gọi khi cần, và Lead duyệt evidence cuối mỗi task.** Chi tiết luật và code: [DYNAMIC_WORKFLOW.md](DYNAMIC_WORKFLOW.md).

Mỗi **hội đồng debate** gồm các agent phản biện theo góc nhìn riêng, agent đề xuất bảo vệ, và trọng tài độc lập A11 chấm. Đồng thuận thì flow tự đi tiếp. Revise thì agent đề xuất tự sửa rồi debate lại. Escalate thì tới cổng người, kèm lý do.

### Giai đoạn dự án (chạy một lần cho mỗi version tài liệu)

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

### Giai đoạn task (mỗi issue một luồng, tự chạy)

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

![Sơ đồ workflow task trên UI: khối debate màu tím, task đang dừng ở H6](img/workflow-task.png)

Bấm khối ⚖ để đọc biên bản hội đồng (từng vòng, agent đồng ý hay phản đối, điểm nêu ra, trọng tài kết luận):

![Biên bản hội đồng debate code](img/debate-minutes.png)

Lead duyệt evidence nhiều task một lượt; PM Overview đo hiệu quả tự động hoá:

![Trang Duyệt evidence của Lead](img/evidence-review.png)
![Hiệu quả tự động hoá](img/automation-metrics.png)


| # | Bước | Ai làm | Trạng thái issue | Người |
|---|---|---|---|---|
| 1 | Viết test case từ AC | A4 QA Designer | Todo | |
| 2 | H3 · Task tự chạy (`manual_task_start: true` để dev bấm Run như cũ) ● kiểm version | engine | | Không |
| 3 | Đề xuất hướng xử lý: cách làm, file đụng tới, rủi ro (chỉ đọc code) | A5 Solution Agent | In progress | |
| 4 | **Hội đồng hướng xử lý**: Tech Lead, QA Designer, Solution bảo vệ; Review Agent dự bị (trọng tài mời khi thấy rủi ro bảo mật) | debate | | |
| 5 | H4 · Lead chốt hướng xử lý ● kiểm version | escalation | | Chỉ khi hội đồng gọi |
| 6 | Case hồi quy, viết test tự động (phải fail trước), code tới khi pass (không sửa test), **một lượt** AI review (gồm bảo mật và chất lượng test) | A4, A6, A7, A8 | | |
| 7 | Kéo `develop` mới nhất vào branch (xung đột thì A7 tự gộp), mở hoặc cập nhật MR (`Refs #issue`), assign dev, add reviewer khác người code | W2 GitHub Sync | In review | |
| 8 | **Hội đồng code review**: Tech Lead, Review Agent, QA dự bị, Dev Agent bảo vệ. Revise thì A7 tự sửa và push lên cùng MR | debate | | |
| 9 | H6 · Reviewer chốt MR ● kiểm version | escalation | | Chỉ khi hội đồng gọi |
| 10 | **Chưa merge.** Kéo `develop` mới nhất vào branch, assign tester (xung đột thì A7 tự gộp) | W2 | Need test | |
| 11 | H7 · QA tự chạy (`manual_test_start: true` để tester bấm Run) | engine | | Không |
| 12 | Pull branch, chạy test case, chụp màn hình khoanh chỗ được test, kiểm lại bug đã sửa. Rồi kiểm branch còn bằng `develop`: tụt thì task bị trả về (comment **Change request** trên MR), quay lại bước 7 | A9 QA Runner, W2 | Testing | |
| 13 | **Hội đồng kết quả test**: QA Runner; có case fail thì thêm Dev và QA Designer cãi lỗi ở code hay ở test case | debate | | |
| 14 | H8 · Tester chốt kết quả test. Đồng thuận "bug thật" thì tự log bug issue, sửa trên cùng MR của task (chưa merge), MR link tới bug | escalation | | Chỉ khi hội đồng gọi |
| 15 | Xuất xlsx test case (cột Evidence nhúng ảnh) | W4 | | |
| 16 | **Evidence**: MR, commit, test tự động, AC → test, ảnh, xlsx, kết luận debate, `evidence.json`; đẩy lên branch `evidence/<TASK-ID>`, link post lên issue | W4 | | |
| 17 | **H11 · Lead duyệt evidence**: mở link trên git, approve thì merge; thiếu thì chạy lại test | approval | | **Luôn luôn** |
| 17b | Kiểm branch còn bằng `develop` (tụt thì trả về bước 7, Change request trên MR), **chờ CI xanh rồi merge vào `develop`**. CI đỏ: Dev Agent sửa trên cùng MR | W2 | | |
| 18 | Chốt Done: tool kiểm test pass hết, đóng bug trước, issue gốc sau cùng ● kiểm version | W2 | Done | |

**Khi người được gọi (H1, H2, H4, H6, H8, H9, H11):** issue gắn label `need: confirm` và người cần chốt được **mention trên GitHub**. Màn hình hiện lý do hội đồng gọi người và biên bản debate. A8 soạn sẵn nội dung review. Người sửa rồi bấm **Submit** theo format chung: dòng `Kết quả: Approve | Change request | Reject` (Reject chỉ ở H9), sau đó `Nội dung:`. Change request mở một lượt debate mới, hội đồng nghe góp ý của người.

**Luật gọi người** (`autonomy` trong cấu hình dự án): hết `debate_max_rounds` vòng vẫn còn điểm chặn; độ tin cậy dưới `min_confidence` (0.7); rủi ro thuộc `escalate_risk` (high); còn agent phản đối ở vòng cuối; trọng tài đề nghị; hoặc cổng nằm trong `always_human`.

**GitHub là nguồn sự thật:** hướng xử lý, biên bản từng hội đồng, kết quả review, quyết định ở cổng, kết quả test, file xlsx và gói bằng chứng đều được post thành comment lên issue hoặc MR (`post_to` trên node, code ở `src/workers/github_comments.py`).

**Vòng sửa:**
- Hội đồng kết luận revise: agent đề xuất tự sửa (A2, A3, A5 hoặc A7) rồi debate lại, không cần người.
- AI review thấy lỗi chặn trước khi tạo MR: A7 sửa tiếp.
- Hội đồng test kết luận bug thật: W2 log bug link issue gốc, A5 phân tích root cause, đề xuất lại, đi lại toàn bộ.
- **H9:** vòng code hoặc vòng bug quá giới hạn thì issue gắn label `blocked` (đỏ) trên GitHub và chờ Lead. Lead cho chạy tiếp hoặc đổi hướng thì agent làm lại từ Checkpoint và gỡ label; muốn bỏ task thì Lead đóng issue. Flow không có node Blocked. Luôn là người.

## Khi khách cập nhật tài liệu giữa chừng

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

Quay lại [README](../README.md).
