# Viết migration DB

## Mục tiêu
Đổi DB an toàn, rollback được. Dev Agent gọi skill này trong lúc làm task có đổi DB.

## Cách làm
- **Bước 1.** Tên file theo quy ước của repo, có timestamp.
- **Bước 2.** Down xoá đúng những gì up tạo.
- **Bước 3.** Chạy trên DB test, không chạy trên DB thật.
- **Bước 4.** Đổi phá dữ liệu (xoá cột, đổi kiểu) phải dừng, báo Lead.

## Đầu ra mẫu
```json
{"task_id": "TASK-003", "files": ["migrations/20261213_add_tax_bracket_limit.py"], "tables": ["tax_brackets"], "up_down_up_passed": true, "keeps_existing_data": true, "notes": "Cột mới nullable"}
```

## Không được làm
- Không sửa migration đã merge vào develop.
- Không chạy trên DB thật.
