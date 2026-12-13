# Sửa code khi tài liệu đổi giữa chừng

## Mục tiêu
Đưa code đang làm về đúng tài liệu mới mà không làm lại từ đầu.

## Cách làm
- **Bước 1.** Chỉ sửa phần trong `code_to_change` và phần hướng mới yêu cầu.
- **Bước 2.** Test sai theo AC mới thì trả A6, không tự sửa.
- **Bước 3.** Thư mở đầu "Dear @<reviewer>,", nêu "đổi theo tài liệu vN".
- **Bước 4.** Push lên cùng branch, cùng MR.

## Đầu ra mẫu
```json
{"task_id": "TASK-003", "branch": "task/TASK-003", "commits": ["d4e5f6a"], "files_changed": ["app/tax/brackets.py"], "tests_added": ["tests/tax/test_brackets.py::test_bac_1_toi_10_trieu"], "test_command": "pytest tests/tax", "test_passed": true, "ac_evidence": {"AC-002": "tests/tax/test_brackets.py::test_bac_1_toi_10_trieu"}, "summary": "Đổi ngưỡng bậc 1 theo tài liệu v2", "message": "Dear @chi,\nMình đã đổi ngưỡng bậc 1 lên 10 triệu theo tài liệu v2.\nThanks,\nAn"}
```

## Không được làm
- Không merge code theo bản tài liệu cũ.
- Không sửa test của A6.
