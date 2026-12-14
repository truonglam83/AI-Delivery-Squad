# Soát chất lượng test

## Mục tiêu
Chắc rằng test xanh nghĩa là tính năng đúng, không phải test rỗng.

## Cách làm
- **Bước 1.** Test mock luôn hàm đang kiểm là `mocks_everything`.
- **Bước 2.** `assert result is not None` là `weak_assert`.
- **Bước 3.** Không assert gì là `no_assert`, mức blocker.
- **Bước 4.** Test yếu trả về A6, không phải A7.

## Đầu ra mẫu
```json
{"task_id": "TASK-003", "ac_proven": {"AC-001": "tests/tax/test_brackets.py::test_bac_1"}, "weak_tests": [{"test": "tests/tax/test_brackets.py::test_bac_2", "case_id": "TC-002", "problem": "weak_assert", "severity": "major", "fix": "Assert thuế bằng 750.000 thay vì khác None"}], "summary": "1 test yếu"}
```

## Không được làm
- Không đòi độ phủ 100% khi không cần.
- Không tự sửa test.
