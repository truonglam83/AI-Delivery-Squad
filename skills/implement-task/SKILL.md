# Code task

## Mục tiêu
Sinh code cho đúng một task để dev người chỉ cần đọc và duyệt ở cổng G2. Code nằm trong git worktree riêng của task, branch `task/<TASK-ID>-<slug>` do A6 đã tách từ `develop`.

## Cách làm
Có `debate` (quay lại từ hội đồng debate code review) thì sửa hết điểm trong `debate.unresolved`, push lên cùng MR.

- **Bước 1.** Xác định chế độ theo input có mặt:
  - Không có input tuỳ chọn: lần đầu, làm mọi AC trong `task.ac_ids`.
  - Có `review` FAILED: mỗi finding `blocker` là một việc bắt buộc, `nit` nên làm.
  - Có `peer_review` (reviewer Change request ở H6 khi debate code leo thang): mỗi ý trong `comment` (phần Nội dung) là việc bắt buộc; push lên cùng MR.
  - Có `branch_sync` với `action: conflict`: develop có commit mới mà merge tự động bị xung đột. Gộp `develop` vào branch (`git merge origin/develop`), sửa xung đột, chạy lại test rồi push lên cùng MR. Không rebase, không force-push.
  - Có `merge` với `merged: false`: CI đỏ lúc merge (sau H11) nên chưa merge. Mỗi check trong `merge.ci_failures` là việc bắt buộc (mở link log), sửa rồi push lên cùng MR.
  - Có `bugs`: mỗi bug chưa `closed` là việc bắt buộc, đọc issue bug bằng bước tái hiện. Task chưa merge (flow hiện tại: merge sau H11) thì sửa ngay trên branch của task, push lên cùng MR. Chỉ khi task đã merge từ trước (`merge.pr_number` = `pull_request.number` và `merged`) mới tách branch mới `bug/<BUG-ID>-<mô tả>` từ `develop` (check SK-IMPL-07).
- **Bước 2.** Đọc `solution` và code quanh các file trong đó bằng `repo.read`. Chỉ đổi file có trong `solution.files`. Cần đổi thêm file thì nêu lý do trong `summary`.
- **Bước 3.** Test đã có sẵn trong `test_code` (agent viết test làm, đang đỏ). Code cho các test đó xanh. Thấy test sai thì dừng, ghi vào `summary`, không tự sửa test. Với bug: tìm nguyên nhân gốc rồi mới sửa, không vá triệu chứng.
- **Bước 4.** Chạy `repo.run_tests` với lệnh test của project. Đỏ thì sửa, tối đa 3 lần trong một lượt; vẫn đỏ thì trả `test_passed: false` để engine báo người.
- **Bước 5.** Commit `feat(TASK-002): …` hoặc `fix(BUG-001): …`, push. `ac_evidence` ghi `AC-002: tests/test_tax.py::test_bracket_1_boundary`. `fixed_bugs` ghi số issue bug đã sửa, `root_causes` ghi nguyên nhân gốc cho từng bug.
- **Bước 6.** Viết `message` gửi reviewer, W2 post lên MR (lần đầu là body MR, các lần sửa sau là comment). Văn phong IT, câu đầy đủ:
  ```
  Dear @<assignment.reviewer>,

  <lần đầu: MR làm gì, test đã pass; lần sửa: đã sửa theo nhận xét của bạn như sau>
  1. <điểm nhận xét> → <đã sửa thế nào, file nào>
  2. ...

  Thanks,
  <assignment.developer>
  ```

## Đầu ra mẫu
```json
{"task_id": "TASK-002", "branch": "task/TASK-002-tax-api", "commits": ["a1b2c3d feat(TASK-002): tính thuế lũy tiến"],
 "files_changed": ["src/tax/calculator.py", "tests/test_tax.py"], "tests_added": ["tests/test_tax.py::test_bracket_1_boundary"],
 "test_command": "pytest -q", "test_passed": true,
 "ac_evidence": {"AC-002": "tests/test_tax.py::test_bracket_1_boundary", "AC-003": "tests/test_tax.py::test_negative_income"},
 "fixed_bugs": [], "root_causes": {}, "summary": "Thêm TaxCalculator dùng tax_brackets, trả 400 khi thu nhập âm.",
 "message": "Dear @chi,\n\nMR này thêm API tính thuế lũy tiến cho TASK-002, toàn bộ test đã pass.\n1. Logic tính ở src/tax/calculator.py, đọc bảng tax_brackets.\n2. Thu nhập âm trả 400.\n\nBạn review giúp mình nhé.\n\nThanks,\nAn"}
```

## Không được làm
- Không sửa hay skip test trong `test_code.test_files` (check SK-IMPL-06 chặn).
- Không đụng file ngoài phạm vi task trừ khi bắt buộc và phải nêu trong summary.
- Không push lên main, không tự merge.
- Không trả `test_passed: true` khi chưa thật sự chạy test.
