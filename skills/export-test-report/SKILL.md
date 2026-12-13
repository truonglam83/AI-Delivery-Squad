# Xuất file xlsx test case

## Mục tiêu
Ở bước chốt, sau khi tester Approve ở H8, xuất file xlsx test case để lưu và gửi khách. Skill deterministic, chạy bằng code `src/workers/test_report.py`.

## Cách làm
- **Bước 1.** Sheet **Tổng hợp**: task, kết luận, tổng case, pass, fail, blocked.
- **Bước 2.** Sheet **Test case**, mỗi case một dòng theo thứ tự trong spec: ID, AC, Tiêu đề, Kỹ thuật, Ưu tiên, Điều kiện, Các bước, Mong đợi, Thực tế, Kết quả (tô màu), Bug, Log, Evidence.
- **Bước 3.** Cột **Evidence** nhúng ảnh chụp đã khoanh chỗ được test do QA Runner chụp. Ảnh thứ hai trở đi, hoặc ảnh là URL, ghi đường dẫn trong ô.

## Đầu ra mẫu
```json
{"task_id": "TASK-002", "report_xlsx": "artifacts/test-evidence/TASK-002/TASK-002-testcase.xlsx", "case_count": 6, "screenshot_count": 6}
```

## Không được làm
- Không chạy trước khi H8 Approve.
- Không sửa kết quả hay ảnh của QA Runner.
