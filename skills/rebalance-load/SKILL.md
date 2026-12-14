# Cân lại tải khi có người nghỉ hoặc quá tải

## Mục tiêu
Giữ việc chạy đều khi đội thay đổi, mà không làm xáo trộn task đang làm dở. Chạy bằng code, ngoài flow task.

## Cách làm
- **Bước 1.** Task Done không tính vào tải.
- **Bước 2.** Task đang làm dở của người nghỉ không tự chuyển, vì code dở trên branch của họ; Lead quyết.
- **Bước 3.** Mặc định ngưỡng 13 point, đổi trong `LoadSnapshot.max_points`.
- **Bước 4.** Kết quả là đề xuất. Lead duyệt thì W3 mới gán lại assignee.

## Đầu ra mẫu
```json
{"moves": [{"task_id": "TASK-004", "issue_number": 14, "from_dev": "an", "to_dev": "binh", "points": 3, "reason": "absent"}], "load_before": {"an": 8, "binh": 3}, "load_after": {"an": 5, "binh": 6}, "needs_lead": ["TASK-002 của an đang in_progress, người nghỉ"], "summary": "Đề xuất chuyển 1 task, 1 việc cần Lead quyết. Chỉ áp dụng khi Lead duyệt."}
```

## Không được làm
- Không chuyển task đang làm, đang review hay đang test.
- Không gán reviewer trùng người code.
- Không tự gán lại trên GitHub.
