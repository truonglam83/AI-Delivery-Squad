# Mở hoặc cập nhật PR

## Mục tiêu
Một task có đúng một PR suốt vòng đời, kể cả qua nhiều vòng sửa.

## Cách làm
- **Bước 1.** Tìm PR mở theo `implementation.branch`. Có thì `created: false`.
- **Bước 2.** Chưa có thì mở PR, tiêu đề `[TASK-002] …`, body có `Closes #<issue>` để GitHub tự đóng issue khi merge vào nhánh mặc định.
- **Bước 3.** Request review `assignment.reviewer`.

## Đầu ra mẫu
```json
{"number": 31, "url": "https://github.com/org/repo/pull/31", "head_branch": "task/TASK-002-tax-api", "created": true}
```

## Không được làm
- Không mở PR thứ hai cho cùng branch.
