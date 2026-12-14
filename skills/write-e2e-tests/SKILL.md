# Viết test end-to-end cho luồng UI

## Mục tiêu
Tự động hoá luồng UI chính, ảnh dùng lại cho cột Evidence của file xlsx.

## Cách làm
- **Bước 1.** Task không có UI thì không chạy skill này.
- **Bước 2.** Dùng `getByRole` và chờ phần tử.
- **Bước 3.** Ảnh đặt theo `TC-xxx-buoc-N.png`.
- **Bước 4.** Chạy trên app đã build từ branch task.

## Đầu ra mẫu
```json
{"task_id": "TASK-003", "spec_files": ["e2e/tax.spec.ts"], "case_map": {"TC-001": "tính thuế bậc 1"}, "screenshot_dir": "artifacts/test-evidence/TASK-003", "uses_fixed_sleep": false, "commit": "b2c3d4e"}
```

## Không được làm
- Không dùng sleep cố định.
- Không viết code tính năng.
