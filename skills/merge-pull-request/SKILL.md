# Merge PR

## Mục tiêu
Đưa code đã review (H6), đã test trên develop mới nhất và đã được Lead duyệt evidence (H11) vào develop.

## Cách làm
- **Bước 1.** Chờ CI trên commit cuối của MR chạy xong (tối đa `ci_wait_seconds`). CI đỏ thì không merge: comment danh sách check đỏ lên MR, trả `merged: false` và `ci_failures`; workflow đưa về Dev Agent sửa trên cùng MR. Quá giờ mà CI chưa xong thì báo lỗi, không merge.
- **Bước 2.** CI xanh (hoặc repo không có CI) thì squash merge. Xung đột thì báo lỗi để engine chuyển cho Lead, không tự sửa.

## Đầu ra mẫu
```json
{"pr_number": 31, "merged": true, "merge_sha": "9f8e7d6c", "tester": "binh", "ci_state": "success", "ci_failures": []}
```

## Không được làm
- Không merge khi Lead chưa approve evidence ở H11, hoặc branch tụt develop.
- Không merge khi CI đỏ hoặc còn đang chạy.
