# Merge PR

## Mục tiêu
Đưa code đã duyệt vào nhánh chính để tester chạy.

## Cách làm
- **Bước 1.** Chờ CI trên commit cuối của MR chạy xong (tối đa `ci_wait_seconds`). CI đỏ thì không merge: comment danh sách check đỏ lên MR, trả `merged: false` và `ci_failures`; workflow đưa về Dev Agent sửa trên cùng MR. Quá giờ mà CI chưa xong thì báo lỗi, không merge.
- **Bước 2.** CI xanh (hoặc repo không có CI) thì squash merge. Xung đột thì báo lỗi để engine chuyển cho Lead, không tự sửa.
- **Bước 3.** Assign tester đã chia sẵn vào issue gốc. Engine đổi label issue sang Need test.

## Đầu ra mẫu
```json
{"pr_number": 31, "merged": true, "merge_sha": "9f8e7d6c", "tester": "binh", "ci_state": "success", "ci_failures": []}
```

## Không được làm
- Không merge khi G3 chưa Approve.
- Không merge khi CI đỏ hoặc còn đang chạy.
