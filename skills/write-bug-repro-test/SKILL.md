# Viết test tái hiện bug

## Mục tiêu
Chứng minh bug có thật bằng test, để A7 sửa xong thì test xanh và bug không quay lại.

## Cách làm
- **Bước 1.** Tên test có BUG id, ví dụ `test_bug_001_dung_10_trieu_la_bac_1`.
- **Bước 2.** Assert đúng giá trị mong đợi trong bug.
- **Bước 3.** Commit riêng trước khi A7 sửa.

## Đầu ra mẫu
```json
{"task_id": "TASK-003", "branch": "task/TASK-003", "test_files": ["tests/tax/test_brackets.py"], "case_map": {"BUG-001": "test_bug_001_dung_10_trieu_la_bac_1"}, "red_before_code": true, "commit": "a1b2c3d"}
```

## Không được làm
- Không xoá hoặc sửa test cũ để bug biến mất.
- Không sửa code tính năng.
