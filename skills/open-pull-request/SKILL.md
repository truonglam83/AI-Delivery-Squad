# Mở hoặc cập nhật PR

## Mục tiêu
Một task có đúng một PR suốt vòng đời, kể cả qua nhiều vòng sửa.

## Cách làm
- **Bước 1.** Tìm PR mở theo `implementation.branch`. Có thì `created: false`.
- **Bước 2.** Chưa có thì mở PR, tiêu đề `[TASK-002] …`, body có `Refs #<issue>` để link issue. Không dùng `Closes`, vì GitHub sẽ tự đóng issue ngay khi merge trong khi issue còn phải qua Need test.
- **Bước 3.** Assign `assignment.developer` vào MR để dev duyệt code ở H5. Chưa add reviewer: reviewer chỉ được add sau khi AI review đạt.

## Đầu ra mẫu
```json
{"number": 31, "url": "https://github.com/org/repo/pull/31", "head_branch": "task/TASK-002-tax-api", "created": true}
```

## Không được làm
- Không mở PR thứ hai cho cùng branch.
- Không add reviewer ở bước này.
- Không dùng `Closes #` trong body.
