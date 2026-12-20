# Gói bằng chứng cho người verify

## Mục tiêu
Agent làm và tự chốt; người chỉ **verify bằng chứng**. Skill này (worker, không dùng LLM) gom mọi bằng chứng của task vào một chỗ và post lên issue: source (MR, commit), test tự động, test case kèm ảnh, file xlsx, kết luận các hội đồng debate và một file JSON chứa toàn bộ output. Đủ bằng chứng thì cổng verify tự qua và issue được đóng; thiếu thì người được gọi, kèm danh sách thiếu gì.

## Cách làm
- **Bước 1.** Lấy `pull_request.url`, `implementation.branch`, `implementation.commits`, `implementation.files_changed`, `freshness` (branch đã bằng develop). Không có MR, hoặc branch chưa bằng develop (`freshness.up_to_date` false), thì ghi vào `missing`. MR chỉ merge sau khi Lead duyệt gói này.
- **Bước 2.** `implementation.test_passed` phải true; mọi AC trong `task.ac_ids` phải có trong `implementation.ac_evidence`.
- **Bước 3.** Mọi case trong `test_run` phải pass và có ảnh; phải có `test_report.report_xlsx`.
- **Bước 4.** Ghi tóm tắt từng hội đồng debate (kết luận, số vòng, tin cậy, rủi ro) và lưu toàn bộ input thành `evidence.json` trong thư mục bằng chứng của task.

## Đầu ra mẫu
```json
{"task_id": "TASK-001", "issue_number": 12, "pr_url": "https://github.com/demo-org/tinh-thue/pull/31", "branch": "task/TASK-001",
 "merge_sha": "a1b2c3d4", "commits": ["a1b2c3d feat: tính thuế lũy tiến"], "files_changed": ["src/tax/calculator.py"],
 "test_command": "pytest -q", "automated_tests_passed": true, "tests_added": ["tests/test_tax.py::test_bac_3"],
 "ac_evidence": {"AC-001": "tests/test_tax.py::test_bac_3"}, "report_xlsx": "artifacts/test-evidence/TASK-001/TASK-001-testcase.xlsx",
 "cases_total": 2, "cases_passed": 2, "screenshots": ["artifacts/test-evidence/TASK-001/TC-001-1.png"],
 "debates": [{"debate_id": "debate_code", "outcome": "consensus", "rounds": 1, "confidence": 0.9, "risk": "low", "summary": "Hội đồng thống nhất MR đúng hướng đã chốt."}],
 "bundle_json": "artifacts/test-evidence/TASK-001/evidence.json", "missing": [], "complete": true}
```

## Không được làm
- Không đánh complete khi còn thiếu bằng chứng.
- Không tự sửa kết quả test hay ảnh; chỉ gom và báo thiếu.
