# Viết test case

## Mục tiêu
Có bộ test trước khi dev code xong, để Dev Agent dùng làm mục tiêu và tester dùng để nghiệm thu.

## Cách làm
- **Bước 1.** Duyệt `task.ac_ids`. Mỗi AC có ít nhất một case `TC-001` với `ac_ids` chứa nó.
- **Bước 2.** Với ngưỡng số, viết 3 case biên: dưới ngưỡng, đúng ngưỡng, trên ngưỡng. Thêm case `negative` cho input rỗng, âm, sai định dạng.
- **Bước 3.** `steps` là thao tác cụ thể (gọi API nào, nhập gì). `expected` có giá trị hoặc thông báo lỗi chính xác. `priority` p0 cho case của AC happy và boundary.

## Đầu ra mẫu
```json
{"task_id": "TASK-002", "cases": [
 {"id": "TC-001", "ac_ids": ["AC-002"], "title": "Thu nhập đúng ngưỡng bậc 1", "technique": "boundary",
  "preconditions": ["Đã seed biểu thuế"], "steps": ["POST /api/tax/calculate {income: 5000000}"], "expected": "200, tax = 250000", "priority": "p0"},
 {"id": "TC-002", "ac_ids": ["AC-003"], "title": "Thu nhập âm", "technique": "negative",
  "steps": ["POST /api/tax/calculate {income: -1}"], "expected": "400, message 'Thu nhập không hợp lệ'", "priority": "p0"}]}
```

## Không được làm
- Không viết case cho AC của task khác.
- Không để expected mơ hồ.
