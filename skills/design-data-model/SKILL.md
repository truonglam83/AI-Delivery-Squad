# Thiết kế dữ liệu

## Mục tiêu
Chốt cấu trúc dữ liệu trước khi chia task, để mọi task dùng chung một schema.

## Cách làm
- **Bước 1.** Đọc schema hiện có bằng `repo.read`. Thực thể đã có bảng thì thêm cột, chưa có thì tạo bảng mới (`is_new: true`). `entity` ghi tên thực thể tương ứng.
- **Bước 2.** Mỗi truy vấn lọc hoặc sắp xếp chính trong story có index.
- **Bước 3.** Migration đặt tên `0007_add_tax_brackets`, có `up` và `down`. Cần bỏ cột cũ thì đánh dấu deprecated, không xoá.

## Đầu ra mẫu
```json
{"tables": [{"name": "tax_brackets", "is_new": true, "entity": "TaxBracket", "columns": [{"name": "rate", "type": "numeric(5,2)", "nullable": false, "constraints": ["> 0"]}], "indexes": []}], "migrations": [{"name": "0007_add_tax_brackets", "up": "CREATE TABLE tax_brackets (...)", "down": "DROP TABLE tax_brackets", "destructive": false}]}
```

## Không được làm
- Không xoá cột hoặc bảng đang dùng.
- Không đổi kiểu cột có dữ liệu mà không có kế hoạch chuyển dữ liệu.
