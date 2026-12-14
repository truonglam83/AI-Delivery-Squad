# Sửa test case khi AC đổi

## Mục tiêu
Giữ bộ test case khớp tài liệu mới để tester không test theo bản cũ.

## Cách làm
- **Bước 1.** Chỉ xét story thuộc task.
- **Bước 2.** Case sửa giữ mã cũ; case mới lấy mã kế tiếp.
- **Bước 3.** Danh sách thay đổi đi cùng đề xuất mới vào hội đồng debate hướng xử lý, và hiện ở H4 khi leo thang.

## Đầu ra mẫu
```json
{"suite": {"task_id": "TASK-003", "cases": [{"id": "TC-002", "ac_ids": ["AC-002"], "title": "Bậc 1 tới 10 triệu", "technique": "boundary", "steps": ["Nhập 10.000.000"], "expected": "Thuế 5%", "priority": "p0"}]}, "added": [], "modified": ["TC-002"], "removed": ["TC-005"]}
```

## Không được làm
- Không sửa case của AC không đổi.
- Không tự đổi AC.
