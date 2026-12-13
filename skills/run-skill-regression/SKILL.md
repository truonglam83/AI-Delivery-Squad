# Chạy hồi quy cho skill đã sửa

## Mục tiêu
Chắc rằng skill sửa xong không tệ hơn trên các ví dụ cũ. Chạy bằng code, engine cung cấp hàm gọi skill.

## Cách làm
- **Bước 1.** Skill chưa có ví dụ thì dừng, yêu cầu lưu ví dụ trước.
- **Bước 2.** Mỗi ví dụ chạy cả hai bản với cùng input.
- **Bước 3.** Tệ hơn là nhiều check blocker fail hơn bản cũ.
- **Bước 4.** Liệt kê tên ví dụ tệ hơn.

## Đầu ra mẫu
```json
{"skill_id": "propose-solution", "from_version": "1.2.0", "to_version": "1.3.0", "examples": 8, "better": 3, "same": 5, "worse": 0, "worse_examples": []}
```

## Không được làm
- Không bỏ ví dụ khó khỏi bộ test để qua.
- Không áp dụng patch.
