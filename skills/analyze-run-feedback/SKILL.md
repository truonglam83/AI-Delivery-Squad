# Gom lỗi lặp lại sau các lần chạy

## Mục tiêu
Tìm chỗ skill làm sai lặp lại để sửa skill, không phải sửa từng lần chạy.

## Cách làm
- **Bước 1.** Một sự kiện đơn lẻ không thành mẫu.
- **Bước 2.** Change request ở cổng tính cho skill tạo ra thứ được duyệt.
- **Bước 3.** Tài liệu khách mâu thuẫn thì `cause: client_doc`.
- **Bước 4.** Ví dụ giữ link gốc.

## Đầu ra mẫu
```json
{"since": "2026-12-12T00:00:00+07:00", "issues": [{"skill_id": "propose-solution", "pattern": "Đề xuất không nêu migration khi thêm cột DB", "count": 3, "cause": "skill", "examples": [{"detail": "Lead: thiếu migration cho cột limit", "link": "https://github.com/acme/app/issues/12#issuecomment-1"}, {"detail": "Lead: chưa nói đổi bảng users", "link": "https://github.com/acme/app/issues/15#issuecomment-4"}]}]}
```

## Không được làm
- Không quy lỗi cho skill khi nguyên nhân là tài liệu khách sai.
- Không đề xuất sửa ở bước này.
