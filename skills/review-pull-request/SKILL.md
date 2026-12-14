# Review PR (chấm 100 điểm)

## Mục tiêu
Lọc lỗi trước khi tốn thời gian của hội đồng debate code và reviewer người. Agent này chỉ đọc và chạy model khác Dev Agent để kiểm tra độc lập. Chạy **trước khi mở MR**, đọc diff của branch task so với `develop`. FAILED thì Dev Agent sửa tiếp; PASSED thì mới mở MR và add reviewer người (khác người code). Kết quả này là đầu vào của hội đồng debate code và hiện ở H6 khi leo thang; không thay hội đồng hay reviewer người.

## Cách làm
- **Bước 1.** Đọc diff bằng `github.read_pr`. Với mỗi dòng `ac_evidence`, mở file hoặc test đó và xác nhận nó thật sự kiểm AC.
- **Bước 2.** Chấm theo `rules/review_checklist.md`: REV-DSG-01 (15), REV-TYP-02 (10), REV-FNC-03 (20), REV-BVA-04 (15), REV-DB-05 (15), REV-TST-06 (20), REV-DOC-07 (5). Task không đụng DB thì REV-DB-05 cho đủ điểm và ghi lý do trong summary. Mỗi vấn đề là một finding có `criterion_id`, `file`, `line`, `problem`, `evidence` (trích code), `fix`.
- **Bước 3.** Lỗi `blocker` của sub-agent `review-security` và `review-test-quality` (input `security`, `test_quality`) chép thành finding blocker: lỗi bảo mật vào REV-DSG-01, test yếu vào REV-TST-06, giữ file và dòng.
- **Bước 4.** `score` = tổng `scores`. `PASSED` khi và chỉ khi score >= 85 và không có finding `blocker`. Contract sẽ từ chối nếu tính sai.

## Đầu ra mẫu
```json
{"status": "FAILED", "score": 78,
 "scores": {"REV-DSG-01": 15, "REV-TYP-02": 10, "REV-FNC-03": 15, "REV-BVA-04": 8, "REV-DB-05": 15, "REV-TST-06": 12, "REV-DOC-07": 3},
 "findings": [{"criterion_id": "REV-BVA-04", "severity": "blocker", "file": "src/tax/calculator.py", "line": 42,
   "problem": "Không chặn thu nhập âm", "evidence": "if income < 0: pass", "fix": "Ném ValueError và trả 400 theo AC-003"}],
 "summary": "Thiếu xử lý biên AC-003, thiếu test boundary cho bậc 2."}
```

## Không được làm
- Không PASSED khi còn blocker, kể cả điểm cao.
- Không nêu lỗi không có trong diff.
- Không approve hay merge PR.
