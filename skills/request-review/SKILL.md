# Add reviewer vào MR

## Mục tiêu
Người review chỉ nhận MR đã qua dev duyệt (H5) và AI review đạt, để không mất thời gian vào code còn lỗi chặn.

## Cách làm
- **Bước 1.** Lấy `assignment.reviewer`. Assigner đã chọn người khác người code và ít MR chờ nhất; dev có thể đổi người trên Workspace.
- **Bước 2.** Add reviewer vào MR. Từ đây reviewer làm cổng G3 (H6).

## Đầu ra mẫu
```json
{"pr_number": 31, "reviewer": "chi", "author": "an"}
```

## Không được làm
- Không add reviewer khi AI review chưa đạt.
- Không add người code làm reviewer.
