# Lập kế hoạch đợt

## Mục tiêu
Đề xuất thứ tự làm để mỗi lần develop lên main là một phần dùng được.

## Cách làm
- **Bước 1.** Task phụ thuộc đứng sau task nó cần. Task của REQ must ưu tiên trước should, could.
- **Bước 2.** Mỗi đợt khoảng tổng point bằng số dev nhân 5. Đợt chỉ kết thúc khi story trong `story_ids` có đủ mọi task.
- **Bước 3.** `goal` viết một câu khách hiểu được, ví dụ 'Tính thuế cho người độc thân'.

## Đầu ra mẫu
```json
{"waves": [{"number": 1, "goal": "Tính thuế cơ bản cho người độc thân", "task_ids": ["TASK-001", "TASK-002"], "story_ids": ["US-001"]}]}
```

## Không được làm
- Không hứa ngày với khách.
- Không đổi point hay phụ thuộc của task.
