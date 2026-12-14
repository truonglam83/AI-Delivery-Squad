# Hệ thống Agent, Skill, Workflow

Mọi thứ agent làm được khai báo bằng file, và một validator kiểm tra chéo toàn bộ trước khi chạy. Không có agent hay bước nào chỉ tồn tại trong prompt.

```
python -m src.registry validate          # kiểm tra toàn bộ, exit 1 nếu có lỗi
python -m src.registry export task       # JSON cho Workspace vẽ sơ đồ
python -m src.registry mermaid task      # sơ đồ Mermaid
python -m src.registry prompt dev implement-task   # xem prompt thật agent nhận
```

## Nguyên tắc nền

- **Agent làm việc chính.** Phân tích, viết yêu cầu, thiết kế, chia task, viết test, code, review, chạy test, log bug đều do agent tự làm.
- **Agent tự chốt, người chỉ chốt chặn.** Hội đồng agent tự debate và tự đi tiếp khi đồng thuận. Người chỉ vào khi cổng leo thang (debate không chốt được, tin cậy thấp, rủi ro cao) và kiểm gói bằng chứng cuối task. Người không tự viết tài liệu, code hay test.
- **Mỗi agent có thể chia việc cho nhiều sub-agent.** Sub-agent kế thừa quyền và checklist của agent cha, không được rộng hơn.

## Bốn lớp

| Lớp | Ở đâu | Là gì |
| --- | --- | --- |
| Contract | `src/contracts/artifacts.py` | Pydantic model cho mọi thứ trao tay giữa các bước. Cấm field lạ, tự kiểm luật nội bộ (ví dụ review PASSED thì không được có lỗi chặn; tiêu chí cụ thể nằm ở rule). |
| Skill | `skills/<id>/skill.yaml` + `SKILL.md` | Một năng lực có hợp đồng: input, output, các bước, rules, tool, checklist, điều kiện xong, xử lý khi thất bại. |
| Agent | `agents/<id>.yaml` | Persona + model + quyền (read/write) + danh sách skill + tool được cấp. |
| Workflow | `workflows/*.yaml` | Đồ thị node (skill, debate, cổng người, end), binding state, route, trạng thái issue, chốt chặn vòng lặp. |

`config/tools.yaml` đăng ký tool và đánh dấu tool ghi. `workflows/statuses.yaml` là 6 trạng thái và các chuyển được phép.

## Luật của một skill

- **Input và output là contract có tên.** Không truyền chuỗi tự do.
- **Các bước đánh số.** `SKILL.md` phải hướng dẫn đúng từng "Bước N" đã khai báo, không thừa không thiếu.
- **SKILL.md có 4 mục bắt buộc:** Mục tiêu, Cách làm, Đầu ra mẫu, Không được làm.
- **Checklist có 3 loại:** `schema` (output parse được, bắt buộc có), `script` (hàm trong `src/checks/`, chạy lại sau khi agent trả), `llm` (agent tự đánh giá, bắt buộc kèm bằng chứng).
- **Tool tối thiểu.** Skill chỉ khai báo tool nó cần; agent phải được cấp đủ.
- **Thất bại có chủ.** `failure` nói thử lại mấy lần và chuyển cho role nào.

## Luật của workflow (validator kiểm)

| Mã | Kiểm gì |
| --- | --- |
| WF-TYPE | Kiểu state bind vào input khớp contract; output skill khớp state được ghi |
| WF-BIND | Input bắt buộc phải được bind |
| WF-DATAFLOW | Input bắt buộc chắc chắn đã có giá trị trên mọi đường đi tới node |
| WF-ROUTE | Route theo field bool hoặc Literal và phủ đủ mọi giá trị; cổng route đúng options |
| WF-LOOP | Mọi vòng lặp có ít nhất một node đặt `max_visits` |
| WF-REACH / WF-TERM | Mọi node đi tới được và có đường tới end |
| WF-STATUS | Mọi chuyển trạng thái nằm trong `statuses.yaml` |
| WF-INDEP | Node kiểm tra độc lập dùng agent chỉ đọc, khác agent và khác model với node bị kiểm |
| WF-AUTO | Checkpoint tự duyệt dựa trên field có thật của state |
| WF-DEBATE | Node debate: hội đồng có skill `debate-critique`, trọng tài chỉ đọc có `debate-judge` và không ngồi trong hội đồng, route phủ consensus/revise/escalate, có `max_visits`; cổng escalation trỏ tới DebateVerdict |
| WF-ASSIST | Cổng duyệt có agent chỉ đọc soạn sẵn review (skill trả GateReviewDraft) khi người bấm Check |
| WF-POST | `post_to` trỏ tới state có thật; cổng duyệt của task bắt buộc post nhận xét lên GitHub |
| AGENT-ACCESS | Agent `access: read` không được cấp tool ghi |
| AGENT-KIND / AGENT-TOOL | Agent AI chỉ dùng skill llm, worker chỉ dùng skill deterministic; agent có đủ tool skill cần |
| SKILL-DOC, CHECK-SCRIPT, CHECK-DUP, IMPL, REF-* | Tài liệu skill, hàm check, hàm worker, rules, knowledge, tool, contract đều tồn tại |

## Nguyên tắc lấy từ hệ thống migration đang chạy

| Hệ thống migration | Ở đây |
| --- | --- |
| Người nhận lot (claim) | Cổng `dev_run` mode trigger; mặc định tự bấm (`manual_task_start: false`) |
| screen-planner chỉ đọc → units.md | `propose-solution` (agent `solution`, access read) → `SolutionProposal` |
| Checkpoint kế hoạch | `debate_solution` (hội đồng agent phản biện, trọng tài chấm) rồi `g_solution_review` mode escalation: Lead chỉ chốt (H4) khi leo thang |
| screen-test-writer tách khỏi người code | `write-tests` (agent `test_writer`) viết test đỏ trước; check SK-IMPL-06 chặn Dev Agent sửa test |
| Verify độc lập, chỉ đọc, model khác | `review_ai` và `run_tests` có `independent_of`, agent model `verifier`, access read |
| Gate record, evidence | Mỗi cổng ghi `GateDecision`; `ac_evidence`, `case_map`, `evidence` trong contract |
| MR: self-review + reviewer khác tác giả | Review Agent, `debate_code`, rồi `g3_peer_review` (escalation); Assigner không bao giờ để reviewer trùng dev |
| Tester khác tác giả, bug theo root cause | `debate_test` rồi `g4_test_signoff` (escalation); `ImplementationResult.root_causes` bắt buộc cho mọi bug đã sửa; bug quay về lập kế hoạch và viết test tái hiện |
| Chốt DONE bằng tool | `close-issue` gọi `done_verified`, từ chối nếu lần test gần nhất chưa pass, kể cả khi người đã bấm duyệt; trước đó Lead phải approve evidence ở H11 (`g_evidence`) |
| Delivery tách riêng | Chưa làm, để workflow riêng sau |

## Thêm một skill mới

1. Tạo `skills/<id>/skill.yaml` và `SKILL.md` (đủ 4 mục, đủ "Bước N").
2. Contract mới thì thêm vào `src/contracts/artifacts.py` và `CONTRACTS`.
3. Check bằng code thì thêm hàm vào `src/checks/`.
4. Gán skill cho một agent, cấp tool cần thiết.
5. Đặt node vào workflow, bind input.
6. Chạy `python -m src.registry validate` và `pytest tests/test_registry.py tests/test_contracts.py`.

## Model tier

`reasoning` (PM, BA, Tech Lead, Solution), `worker` (Dev, Test Writer, QA Designer), `verifier` (Review, QA Runner). Verifier phải map sang model khác họ với worker trong `config/llm_router.py` khi engine được dựng (Phase 1).
