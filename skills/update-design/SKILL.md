# Cập nhật thiết kế và task theo change request

## Mục tiêu
Đưa thay đổi yêu cầu xuống thiết kế và task, không làm hỏng việc đang chạy.

## Cách làm
- **Bước 1.** Đọc `requirements_update.story_changes`, sửa `spec` ở các thành phần mà story đó dùng.
- **Bước 2.** Tra trạng thái task qua `issues`. Todo: đưa vào `tasks_modify`. Đang làm: thêm mã vào `flag_in_progress` để A5 đề xuất lại. Done: tạo task mới trong `change_request_tasks`. Story bỏ mà task chưa làm: thêm vào `tasks_cancel`.
- **Bước 3.** Task mới là lát dọc của story (DB, API, UI, test cùng một phần), không chia FE và BE.

## Đầu ra mẫu
```json
{"spec": "...", "tasks_add": [], "tasks_modify": [], "tasks_cancel": [], "flag_in_progress": ["TASK-002"], "change_request_tasks": []}
```

## Không được làm
- Không mở lại task đã Done.
- Không chia task theo FE và BE.
