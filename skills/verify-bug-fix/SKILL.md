# Kiểm lại bug đã sửa

## Mục tiêu
Xác nhận bug đã sửa và không làm hỏng chỗ khác. Kết quả hiện ở H8 cùng execute-tests.

## Cách làm
- **Bước 1.** Lần test đầu không có bug thì bỏ qua.
- **Bước 2.** Case của bug lấy theo `case_id` trong bug.
- **Bước 3.** Case regression lấy theo technique `regression`.
- **Bước 4.** Bug chưa sửa thì ghi `still_failing`, H8 Change request.

## Đầu ra mẫu
```json
{"task_id": "TASK-003", "checks": [{"bug_number": 40, "case_id": "TC-002", "result": "fixed", "screenshots": ["artifacts/test-evidence/TASK-003/TC-002-lan-2.png"], "evidence": "POST /tax 200 {\"tax\": 500000}"}], "regression_cases": ["TC-009"], "all_fixed": true}
```

## Không được làm
- Không chỉ chạy case của bug mà bỏ hồi quy.
- Không dùng lại ảnh của lần trước.
