# Đóng issue

## Mục tiêu
Kết thúc vòng đời task trên GitHub khi tester đã nghiệm thu.

## Cách làm
- **Bước 1.** Gọi `done_verified`: `test_run.verdict` phải là `pass`. Không pass thì dừng, kể cả khi tester đã bấm duyệt.
- **Bước 2.** Đóng từng bug còn mở trong `bugs` với comment MR đã sửa bug đó. Issue gốc chỉ đóng khi mọi bug đã đóng.
- **Bước 3.** Đóng issue gốc, comment liệt kê các bug đã đóng. Label `status: Done` do engine gắn theo `sets_status` của workflow.

## Đầu ra mẫu
```json
{"issue_number": 12, "closed_bugs": [40]}
```

## Không được làm
- Không đóng issue khi còn test case fail.
