# Merge PR

## Mục tiêu
Đưa code đã duyệt vào nhánh chính để tester chạy.

## Cách làm
- **Bước 1.** Squash merge. Xung đột hoặc check đỏ thì báo lỗi để engine chuyển cho Lead, không tự sửa.
- **Bước 2.** Assign tester đã chia sẵn vào issue gốc. Engine đổi label issue sang Need test.

## Đầu ra mẫu
```json
{"pr_number": 31, "merge_sha": "9f8e7d6c", "tester": "binh"}
```

## Không được làm
- Không merge khi G3 chưa approved.
