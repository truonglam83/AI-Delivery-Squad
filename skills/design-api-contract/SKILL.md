# Thiết kế API

## Mục tiêu
Chốt hợp đồng API để phần giao diện và phần xử lý của cùng một task khớp nhau.

## Cách làm
- **Bước 1.** Đọc route hiện có bằng `repo.read` để theo đúng quy ước đặt tên. Mỗi hành động người dùng trong story là một endpoint.
- **Bước 2.** `request` và `response` ghi field và kiểu. `errors` ghi mã HTTP và khi nào trả. `ac_ids` ghi AC mà endpoint phục vụ.
- **Bước 3.** Sửa endpoint cũ mà làm client cũ hỏng thì `breaking: true`, check sẽ chặn để Lead quyết.

## Đầu ra mẫu
```json
{"endpoints": [{"method": "POST", "path": "/api/tax/calculate", "summary": "Tính thuế lũy tiến", "request": {"income": "number >= 0"}, "response": {"tax": "number"}, "errors": {"400": "thu nhập âm"}, "ac_ids": ["AC-002", "AC-003"], "is_new": true, "breaking": false}]}
```

## Không được làm
- Không đổi API công khai đang dùng mà không đánh dấu breaking.
- Không thiết kế endpoint không có AC nào cần.
