# Phân công dev, tester, reviewer

## Mục tiêu
Chia đều việc cho số người có trong project mà không cần người duyệt. PM hoặc Lead vẫn có thể giao lại trên Workspace.

## Cách làm
- **Bước 1.** Task point lớn xếp trước để cân tải tốt hơn.
- **Bước 2.** Dev có tổng point thấp nhất nhận task; hoà thì theo thứ tự trong project. Task phụ thuộc ưu tiên giao cùng dev với task cha, trừ khi dev đó đã nặng hơn người nhẹ nhất từ 8 point trở lên.
- **Bước 3.** Reviewer chọn trong dev và lead, loại người code, ưu tiên người ít review nhất. Tester chọn người ít issue nhất.

## Đầu ra mẫu
```json
{"assignments": [{"task_id": "TASK-001", "issue_number": 12, "developer": "an", "tester": "binh", "reviewer": "chi", "lead": "lan"}],
 "load_points": {"an": 5, "chi": 3}}
```

## Không được làm
- Không giao review cho chính người code.
- Không giao cho người không có role tương ứng.
