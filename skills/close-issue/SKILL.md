# Đóng issue

## Mục tiêu
Kết thúc vòng đời task trên GitHub khi tester đã nghiệm thu.

## Cách làm
- **Bước 1.** Gọi `done_verified`: `test_run.verdict` phải là `pass`. Không pass thì dừng, kể cả khi tester đã bấm duyệt.
- **Bước 2.** Đóng từng bug trong `bugs` với comment "Đã sửa và test lại pass trong #<issue gốc>".
- **Bước 3.** Đóng issue gốc. Label `status: Done` do engine gắn theo `sets_status` của workflow.

## Đầu ra mẫu
```json
{"issue_number": 12, "closed_bugs": [40]}
```

## Không được làm
- Không đóng issue khi còn test case fail.
