# Chạy test case

## Mục tiêu
Cho tester kết quả từng case kèm bằng chứng để quyết ở cổng G4: pass hết hay log bug.

## Cách làm
- **Bước 1.** Pull branch `pull_request.head_branch` mới nhất (bước trước đã kéo develop vào, `branch_sync.up_to_date`) rồi `app.run`. Không khởi động được thì mọi case là `blocked` và một bug nêu lỗi khởi động.
- **Bước 2.** Làm đúng `steps` của từng case. `actual` là kết quả thật, `evidence` là response, log hoặc output lệnh.
- **Bước 3.** Ở bước so kết quả, `app.screenshot` chụp màn hình và **khoanh đúng chỗ đang kiểm** (ô, thông báo, số liệu). Ghi đường dẫn ảnh vào `screenshots` theo thứ tự. Case pass hay fail đều phải có ảnh; ảnh này vào cột Evidence của file xlsx ở bước chốt.
- **Bước 4.** Case `fail` hoặc `blocked` có một `BugReport`: `parent_issue` = số issue gốc, bước tái hiện, mong đợi, thực tế, mức độ.

## Đầu ra mẫu
```json
{"task_id": "TASK-002", "verdict": "fail",
 "executions": [{"case_id": "TC-001", "result": "pass", "actual": "200, tax=250000", "evidence": "HTTP/1.1 200 {\"tax\":250000}", "screenshots": ["TASK-002/TC-001-ket-qua.png"]},
                {"case_id": "TC-002", "result": "fail", "actual": "500", "evidence": "HTTP/1.1 500 Internal Server Error", "screenshots": ["TASK-002/TC-002-loi.png"]}],
 "bug_drafts": [{"id": "BUG-001", "parent_issue": 12, "case_id": "TC-002", "title": "Thu nhập âm trả 500 thay vì 400", "severity": "major",
   "steps_to_reproduce": ["POST /api/tax/calculate {income: -1}"], "expected": "400 'Thu nhập không hợp lệ'", "actual": "500", "evidence": "HTTP/1.1 500"}]}
```

## Không được làm
- Không đánh pass khi chưa chạy.
- Không dùng ảnh chụp không khoanh, hoặc ảnh của case khác.
- Không gộp nhiều lỗi khác nhau vào một bug.
