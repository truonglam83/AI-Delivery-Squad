# Viết test tự động trước khi code

## Mục tiêu
Tách người viết test khỏi người code. Dev Agent phải làm cho test này xanh và không được sửa nó, nên test là thước đo độc lập.

## Cách làm
- **Bước 1.** Mỗi `TC-xxx` một hàm test, tên chứa mã case (`test_tc001_bracket_1_boundary`). Mỗi bug một test tái hiện (`test_bug001_negative_income_returns_400`). Dữ liệu lấy từ `steps` và `expected`. Đặt file theo quy ước của project.
- **Bước 2.** Chạy `repo.run_tests`. Test mới phải đỏ do chức năng chưa có hoặc bug còn đó. Đỏ vì import sai, cú pháp sai thì sửa test. Ghi `red_before_code: true` chỉ khi đã thấy đỏ đúng lý do.
- **Bước 3.** Tách branch `task/<TASK-ID>-<slug>` từ `develop` mới nhất (nếu chưa có), commit `test(TASK-002): …`, push. Không tách từ `main`.

## Đầu ra mẫu
```json
{"task_id": "TASK-002", "branch": "task/TASK-002-tax-api", "test_files": ["tests/test_tax.py"],
 "case_map": {"TC-001": "tests/test_tax.py::test_tc001_bracket_1_boundary", "TC-002": "tests/test_tax.py::test_tc002_negative_income"},
 "red_before_code": true, "commit": "b2c3d4e"}
```

## Không được làm
- Không viết code chức năng.
- Không viết test luôn xanh.
