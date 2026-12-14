# Tự soát diff trước khi review

## Mục tiêu
Bớt vòng sửa ở sub-agent A8, hội đồng debate code và H6 bằng cách tự dọn lỗi dễ thấy.

## Cách làm
- **Bước 1.** Đọc diff so với develop, không đọc cả repo.
- **Bước 2.** Chỉ sửa trong file đã đổi.
- **Bước 3.** Test phải pass lại sau khi dọn.
- **Bước 4.** Ghi lại từng chỗ đã sửa.

## Đầu ra mẫu
```json
{"task_id": "TASK-003", "fixed": [{"file": "app/tax/brackets.py", "kind": "debug_log", "note": "Bỏ print(income)"}], "leftovers": [], "tests_rerun_passed": true, "commit": "c3d4e5f"}
```

## Không được làm
- Không thay review của A8; vẫn phải qua A8.
- Không sửa test của A6.
