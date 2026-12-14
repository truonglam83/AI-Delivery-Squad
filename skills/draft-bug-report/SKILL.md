# Viết bug tái hiện được

## Mục tiêu
Biến kết quả fail thành bug dev tái hiện được ngay. Chạy sau H8, trước W2 log bug.

## Cách làm
- **Bước 1.** Bước bắt đầu từ trạng thái rõ ràng, ví dụ "Đăng nhập user A".
- **Bước 2.** Mong đợi trích từ test case.
- **Bước 3.** Ảnh đặt theo thứ tự bước.
- **Bước 4.** Mức độ theo ảnh hưởng người dùng.

## Đầu ra mẫu
```json
{"task_id": "TASK-003", "bugs": [{"id": "BUG-001", "parent_issue": 12, "case_id": "TC-002", "title": "Thu nhập đúng 10 triệu bị tính bậc 2", "severity": "major", "steps_to_reproduce": ["Mở màn Tính thuế", "Nhập 10.000.000", "Bấm Tính"], "expected": "Thuế 500.000", "actual": "Thuế 1.000.000", "evidence": "POST /tax 200 {\"tax\": 1000000}", "screenshots": ["artifacts/test-evidence/TASK-003/TC-002-buoc-3.png"]}]}
```

## Không được làm
- Không gộp nhiều lỗi vào một bug.
- Không đổi kết quả chạy của QA Runner.
