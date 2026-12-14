# Báo issue bị ảnh hưởng khi tài liệu đổi

## Mục tiêu
Đưa change request đã duyệt lên GitHub, để dev và tester thấy ngay trên issue của mình. Chạy bằng code, không dùng LLM.

## Cách làm
- **Bước 1.** Comment mở đầu bằng "Tài liệu đã lên vN", liệt kê REQ thêm, sửa, bỏ. Task có trong `tasks_modify` thì kèm mô tả mới.
- **Bước 2.** Thêm label `doc-changed`, giữ các label cũ. Dev không merge theo bản cũ cho tới khi hướng xử lý mới được chốt lại (hội đồng debate đồng thuận hoặc Lead chốt ở H4).
- **Bước 3.** Issue mới có label `change-request`, mở đầu "Change request cho #N (đã Done)". Issue cũ nhận comment trỏ sang issue mới.
- **Bước 4.** Task trong `tasks_cancel` chỉ được comment, không tự đóng. Task trong `tasks_add` tạo issue Todo, W3 chia việc ở lượt sau.

## Đầu ra mẫu
```json
{"new_version": 2, "synced": [{"issue_number": 12, "task_id": "TASK-003", "action": "flag_in_progress", "comment_url": "https://github.com/acme/app/issues/12#issuecomment-1"}, {"issue_number": 9, "task_id": "TASK-001", "action": "new_change_request", "comment_url": "https://github.com/acme/app/issues/9#issuecomment-2", "new_issue_number": 31}], "created": [{"task_id": "TASK-011", "number": 31, "url": "https://github.com/acme/app/issues/31", "labels": ["status: Todo", "type: task", "change-request"]}]}
```

## Không được làm
- Không mở lại issue Done.
- Không tự đóng issue của task bị huỷ; Lead đóng.
- Không chạy khi H1 chưa Approve.
