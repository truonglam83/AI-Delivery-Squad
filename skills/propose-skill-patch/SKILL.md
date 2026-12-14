# Đề xuất sửa skill

## Mục tiêu
Sửa skill để lỗi không lặp lại, với thay đổi nhỏ nhất đủ chặn lỗi.

## Cách làm
- **Bước 1.** Một patch cho một skill.
- **Bước 2.** Bắt được bằng code thì thêm check script thay vì thêm chữ.
- **Bước 3.** Diff dạng unified, đường dẫn từ gốc repo.
- **Bước 4.** Ghi version cũ và mới.

## Đầu ra mẫu
```json
{"skill_id": "propose-solution", "from_version": "1.2.0", "to_version": "1.3.0", "changes": [{"file": "skills/propose-solution/SKILL.md", "diff": "@@ Cách làm @@\n+- **Bước 3.** Có thêm hoặc đổi cột DB thì liệt kê file migration mới.", "reason": "Lead nhắc thiếu migration 3 lần", "example_links": ["https://github.com/acme/app/issues/12#issuecomment-1"]}], "summary": "Bắt buộc nêu migration khi đổi DB"}
```

## Không được làm
- Không tự áp dụng patch.
- Không viết lại toàn bộ skill.
