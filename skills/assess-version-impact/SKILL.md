# Đánh giá ảnh hưởng khi tài liệu đổi giữa chừng

## Mục tiêu
Quyết task đang làm có phải đổi không khi khách gửi tài liệu mới. Không ảnh hưởng thì gỡ label và chạy tiếp.

## Cách làm
- **Bước 1.** Chỉ xét đoạn diff chạm AC của task.
- **Bước 2.** Sửa nhỏ là đổi trong file đã có; làm lại là đổi hướng xử lý.
- **Bước 3.** Kết luận ngắn, trích D-xxx.

## Đầu ra mẫu
```json
{"task_id": "TASK-003", "new_version": 2, "verdict": "minor", "diff_refs": ["D-001"], "touched_acs": ["AC-002"], "code_to_change": ["app/tax/brackets.py:BRACKETS"], "reason": "Ngưỡng bậc 1 đổi từ 5 lên 10 triệu, chỉ đổi hằng số"}
```

## Không được làm
- Không tự đổi AC của task.
- Không sửa code.
