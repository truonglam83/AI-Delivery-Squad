# Lập kế hoạch thay đổi (chỉ đọc)

## Mục tiêu
Chốt phạm vi thay đổi trước khi có dòng code nào, giống bước units.md của hệ thống migration. Agent này chỉ có quyền đọc. Kế hoạch ảnh hưởng thấp đi tiếp tự động; ảnh hưởng cao dừng ở checkpoint chờ reviewer người.

## Cách làm
- **Bước 1.** Đọc `task`, `spec`, `test_suite`, và `bugs` nếu có. Dùng `repo.read` tìm file, hàm, bảng liên quan. Có `plan_feedback` thì mọi ý trong đó là bắt buộc.
- **Bước 2.** Mỗi file một `FileChange` với `change` và `reason` một câu. Không liệt kê file test, việc đó của agent viết test.
- **Bước 3.** `impact = high` khi có một trong các điều: đổi schema hoặc migration DB, đổi API công khai, đổi module mà task khác cũng dùng, hơn 10 file. Còn lại là `low`. Ghi rõ lý do vào `impact_reasons`.

## Đầu ra mẫu
```json
{"task_id": "TASK-002", "approach": "Thêm TaskCalculator đọc tax_brackets, controller gọi calculator, trả 400 khi input âm.",
 "files": [{"path": "src/tax/calculator.py", "change": "add", "reason": "Logic tính thuế lũy tiến"},
           {"path": "src/api/tax.py", "change": "modify", "reason": "Thêm endpoint POST /api/tax/calculate"}],
 "impact": "high", "impact_reasons": ["Thêm API công khai mới"], "open_questions": []}
```

## Không được làm
- Không sửa file nào.
- Không hạ impact để tránh phải chờ người duyệt.
