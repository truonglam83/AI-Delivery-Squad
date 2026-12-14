# Lập từ điển dữ liệu

## Mục tiêu
Thống nhất tên và ràng buộc của dữ liệu trước khi thiết kế DB và API.

## Cách làm
- **Bước 1.** Đọc `backlog.stories` và `rules`. Danh từ chỉ đối tượng là thực thể (PascalCase), thuộc tính là trường (snake_case).
- **Bước 2.** Kiểu chọn trong danh sách của contract. Ràng buộc ghi độ dài, khoảng giá trị, giá trị hợp lệ, kèm mã BR nếu có.
- **Bước 3.** `story_ids` ghi mọi story dùng trường đó.

## Đầu ra mẫu
```json
{"entities": [{"name": "TaxDeclaration", "description": "Tờ khai thuế của một người trong một kỳ", "fields": [{"name": "income", "type": "decimal", "required": true, "constraints": [">= 0 (BR-001)"], "story_ids": ["US-001"]}]}]}
```

## Không được làm
- Không thiết kế bảng DB, đó là việc của A3.
- Không thêm trường không có story nào dùng.
