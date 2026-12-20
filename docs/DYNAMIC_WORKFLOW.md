# Dynamic workflow: agent tự debate, người chỉ chốt khi cần và verify bằng chứng

Bản chốt ngày 14/12/2026. Thay cho cách cũ "agent làm một bước, người duyệt một bước" (H1, H2, H4, H6, H8 luôn chờ người).

## 1. Mục tiêu

Cách cũ chậm vì mỗi bước đều chờ người review. Cách mới **trao quyền cho agent**:

1. **Người bấm một lần** (PM tải tài liệu và bấm chạy flow dự án).
2. **Các agent tự debate** với nhau để phân tích và chốt từng kết quả quan trọng: yêu cầu, kế hoạch, hướng xử lý, code, kết quả test.
3. **Người chỉ nhúng tay khi cần**: debate không tự chốt được (hết vòng, rủi ro cao, còn agent phản đối, độ tin cậy thấp). Khi đó issue gắn label `need: confirm` và người cần chốt được mention trên GitHub.
4. **Đầu ra cuối là người**: mỗi task kết thúc bằng evidence (ảnh, JSON, file test case pass, link MR và commit) đẩy lên git; Lead review và approve ở H11 thì task mới Done.

Sơ đồ khối của task (UI vẽ đúng các khối này):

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

## 2. Hội đồng debate (node `type: debate`)

```
            ┌──────────── vòng N ────────────┐
subject ──▶ │ thành viên 1 nói (theo lens)    │
            │ thành viên 2 nói (thấy lượt 1)  │──▶ trọng tài độc lập ──▶ luật dự án ──▶ consensus / revise / escalate
            │ ...  người đề xuất bảo vệ       │       (moderator)        (AutonomyPolicy)
            └─────────────────────────────────┘
```

- **Thành viên** nói lần lượt bằng skill `debate-critique`, mỗi người một góc nhìn (`lens`). Người đề xuất ngồi cuối để bảo vệ: nhận điểm đúng, bác điểm sai có lý do.
- **Trọng tài** là agent riêng `moderator` (skill `debate-judge`, model verifier, chỉ đọc, không ngồi trong hội đồng). Trọng tài kết luận, chấm `confidence` và `risk`, khuyến nghị `approve` hay `change_request` cho cổng sau.
- **Hội đồng thay đổi theo dữ liệu** (dynamic):
  - `when`: thành viên chỉ vào khi điều kiện đúng. Ví dụ Review Agent soi bảo mật chỉ vào debate hướng xử lý khi `solution.impact = high`; Dev và QA Designer chỉ vào debate kết quả test khi có case fail.
  - `reserve`: thành viên dự bị, chỉ vào vòng sau khi trọng tài mời (`invite`). Ví dụ QA Designer ở debate code review.
- **Kết quả** ghi vào state kiểu `DebateVerdict` (toàn bộ các vòng, ai nói gì, điểm còn mở, lý do gọi người) và post lên issue hoặc MR.
  - `consensus`: tự đi tiếp, cổng sau tự qua.
  - `revise`: quay lại người đề xuất sửa (agent tự sửa, không cần người), rồi debate vòng mới.
  - `escalate`: tới cổng người, kèm lý do.

## 3. Luật cứng: khi nào gọi người (`ProjectConfig.autonomy`)

Engine áp luật này lên kết luận của trọng tài (LLM không tự quyết hết):

| Luật | Mặc định | Ý nghĩa |
|---|---|---|
| `debate_max_rounds` | 3 | Hết số vòng mà còn điểm chặn thì gọi người |
| `min_confidence` | 0.7 | Trọng tài đồng thuận nhưng tin cậy thấp hơn thì gọi người |
| `escalate_risk` | `[high]` | Rủi ro ở mức này (tiền, bảo mật, dữ liệu, migration) luôn cần người |
| `escalate_on_dissent` | true | Còn agent phản đối ở vòng cuối thì gọi người |
| `always_human` | `[]` | Cổng luôn cần người, ví dụ `[g3_peer_review]` nếu muốn người duyệt mọi merge |
| `manual_task_start` | false | true thì dev phải bấm Run (H3) như cũ |
| `manual_test_start` | false | true thì tester phải bấm Run (H7) như cũ |

Khi người góp ý ở cổng (Change request), debate mở **lượt mới**: hội đồng nghe góp ý (`human_feedback`) và đếm lại số vòng.

## 4. Flow mới

### Dự án

| # | Bước | Ai | Người? |
|---|---|---|---|
| 1 | PM tải tài liệu, bấm chạy | PM | **Có, một lần** |
| 2 | Đọc tài liệu, phân tích phạm vi, BR, viết story | W1, A1, A2 | |
| 3 | **Hội đồng yêu cầu**: PM (phạm vi), QA (test được), Tech Lead (khả thi), BA bảo vệ | debate | |
| 4 | Gộp bộ yêu cầu | A1 | |
| 5 | H1 (escalation) | PM | Chỉ khi hội đồng gọi |
| 6 | Data dictionary, thiết kế, data model, API, chia task | A2, A3 | |
| 7 | **Hội đồng kế hoạch**: Dev (khả thi), PM (phạm vi), QA (test được), Review bảo mật dự bị, Tech Lead bảo vệ | debate | |
| 8 | H2 (escalation) | Lead | Chỉ khi hội đồng gọi |
| 9 | Lập release, tạo issue, chia việc; mở task và **task tự chạy** | A1, W2, W3 | |

### Task

| # | Bước | Ai | Người? |
|---|---|---|---|
| 1 | Test case dạng spec | A4 | |
| 2 | Đề xuất hướng xử lý | A5 | |
| 3 | **Hội đồng hướng xử lý**: Tech Lead, QA, Review (khi impact cao), Solution bảo vệ | debate | |
| 4 | H4 (escalation) | Lead | Chỉ khi hội đồng gọi |
| 5 | Case hồi quy, viết test trước, code, self-review, soát bảo mật và chất lượng test, AI review | A4, A6, A7, A8 | |
| 6 | Kéo develop mới nhất vào branch (xung đột thì Dev Agent tự gộp), mở hoặc cập nhật MR | W2 | |
| 7 | **Hội đồng code review**: Tech Lead, Review, QA dự bị, Dev bảo vệ; revise thì Dev Agent tự sửa và push lên cùng MR | debate | |
| 8 | H6 (escalation) | Reviewer | Chỉ khi hội đồng gọi |
| 9 | **Chưa merge.** Kéo develop mới nhất vào branch, assign tester; QA Runner chạy test case trên branch đó, kiểm lại bug. Trước debate kết quả test, kiểm branch có tụt develop không: tụt thì task bị trả về (comment **Change request** trên MR), quay lại bước 6 rồi review và test lại | W2, A9 | |
| 10 | **Hội đồng kết quả test**: QA Runner; có case fail thì thêm Dev và QA Designer cãi lỗi ở code hay ở test case | debate | |
| 11 | H8 (escalation): đồng thuận "bug thật" thì tự log bug và quay vòng sửa. Task chưa merge nên bug sửa **trên cùng MR** của task, MR link tới bug | Tester | Chỉ khi hội đồng gọi |
| 12 | Xuất xlsx test case, **gói evidence và đẩy lên git** (branch `evidence/<TASK-ID>`), gửi link vào issue | W4 | |
| 13 | H11: **Lead review evidence** trên git rồi approve; thiếu thì chạy lại test | Lead | Luôn luôn |
| 13b | Sau H11: kiểm branch còn bằng develop (tụt thì trả về bước 6, Change request trên MR), chờ CI xanh rồi **merge vào develop** | W2 | |
| 14 | Đóng issue (tool vẫn kiểm test pass). Bug đã test lại pass đóng trước, **issue gốc chỉ đóng khi mọi bug đã đóng** | W2 | |

H9 (vòng sửa quá giới hạn) giữ nguyên: luôn là người quyết.

## 5. Gói bằng chứng (`EvidencePack`, skill `build-evidence-pack`)

Post lên issue và lưu `artifacts/test-evidence/<TASK>/evidence.json`:

- **Source**: link MR, branch, commit, file đã đổi (merge sau khi Lead duyệt gói này).
- **Test tự động**: lệnh chạy, pass hay không, test mới, bảng AC → test chứng minh.
- **Test case**: số pass/tổng, file xlsx (cột Evidence nhúng ảnh), link từng ảnh.
- **Debate**: kết luận từng hội đồng (số vòng, tin cậy, rủi ro, tóm tắt).
- **JSON đầy đủ**: mọi output của các bước để đối chiếu.
- `missing`: thiếu gì (MR, test chưa pass, AC chưa có bằng chứng, case không có ảnh, chưa có xlsx). Có thiếu thì cổng `g_evidence` gọi tester.

## 6. Code

| Ở đâu | Là gì |
|---|---|
| `src/contracts/artifacts.py` | `AutonomyPolicy`, `DebateContext`, `DebateTurn`, `DebateJudgement`, `DebateVerdict`, `EvidencePack` |
| `src/registry/specs.py` | node `type: debate` (`subject`, `question`, `panel`, `judge`, `feedback`), cổng `mode: escalation` (`debate`) |
| `src/registry/validator.py` | kiểm hội đồng: agent có skill debate, trọng tài không ngồi panel và chỉ đọc, route phủ đủ outcome, subject có sẵn trên mọi đường |
| `src/engine/debate.py` | chọn hội đồng theo dữ liệu, đếm vòng và lượt, áp luật dự án |
| `src/engine/graph.py` | chạy node debate, cổng escalation tự qua khi đồng thuận |
| `skills/debate-critique`, `skills/debate-judge`, `agents/moderator.yaml` | thành viên và trọng tài |
| `skills/build-evidence-pack`, `src/workers/evidence.py` | gói bằng chứng |

## 7. Đề xuất làm tiếp

1. **Chạy task song song.** Task giờ tự chạy ngay sau flow dự án nhưng engine đang chạy lần lượt trong một luồng. Nên có hàng đợi (worker pool, giới hạn N task cùng lúc theo ngân sách) để đúng tinh thần "đội agent làm song song".
2. **Hộp thư "cần người chốt"** gom mọi cổng escalation, sắp theo rủi ro. (Đã có: My Tasks hiện việc `need: confirm`, người được mention trên GitHub, Lead có trang **Duyệt evidence** để approve nhiều task một lượt; PM Overview có khối **Hiệu quả tự động hoá**: tỷ lệ debate tự chốt, token mỗi debate, thời gian chờ ở từng cổng.)
3. **Ngân sách theo debate.** Mỗi vòng debate tốn 3 đến 5 lần gọi LLM. Nên đặt trần chi phí riêng cho debate và dùng model rẻ cho thành viên, model mạnh cho trọng tài; task nhỏ (1 đến 2 điểm) có thể dùng hội đồng 2 người.
4. **Học từ người chốt.** Mỗi lần người sửa kết luận của hội đồng là dữ liệu tốt cho A10 Skill Coach: đưa các ca này vào bộ ví dụ hồi quy để chỉnh skill và ngưỡng `min_confidence`.
5. **Verify bằng chứng bằng máy trước.** Thêm check tự động cho ảnh (ảnh có thật, đúng màn hình, có khung khoanh) và so `evidence.json` với GitHub (commit có trong `develop`) trước khi Lead xem. (CI xanh trước khi merge đã có.)
6. **Mở rộng `always_human` theo nhãn**, ví dụ issue có nhãn `security` hoặc đụng migration thì luôn cần người ở H6, thay vì bật cho mọi task.
7. **Chạy thử với Claude thật** trên một repo mẫu để chỉnh câu chữ của hội đồng và ngưỡng `min_confidence`; giai đoạn đầu có thể đặt `always_human: [g3_peer_review]`. (Bản demo trong trình duyệt đã chạy flow mới: debate kèm biên bản, cổng tự qua, Lead duyệt evidence.)
