# Chia task

## Mục tiêu
Mỗi task là một PR: một dev làm trong 1 đến 3 ngày, review được trong một lần đọc, test được bằng AC của nó.

## Cách làm
Có `debate` (quay lại từ hội đồng debate kế hoạch) thì xử lý hết `debate.unresolved` trước, mỗi điểm sửa đúng target được nêu.

- **Bước 1.** Ưu tiên lát cắt dọc theo story. Migration DB tách thành task `layer: db` riêng và để task dùng nó `depends_on` vào.
- **Bước 2.** `ac_ids` là AC task này chịu trách nhiệm làm cho pass. Point theo Fibonacci 1, 2, 3, 5, 8. Trên 8 thì tách.
- **Bước 3.** `depends_on` chỉ khi thật sự cần code của task kia. Không vòng.
- **Bước 4.** `definition_of_done` là các ý kiểm được: "AC-002 có unit test", "migration có file down".

## Đầu ra mẫu
```json
{"tasks": [
 {"id": "TASK-001", "title": "Bảng tax_brackets và migration", "description": "Tạo bảng và seed biểu thuế 7 bậc", "layer": "db",
  "story_ids": ["US-001"], "ac_ids": ["AC-001"], "estimate_points": 2, "depends_on": [],
  "definition_of_done": ["Có file up và down", "Seed đúng 7 bậc"]},
 {"id": "TASK-002", "title": "API tính thuế lũy tiến", "description": "POST /api/tax/calculate dùng tax_brackets", "layer": "be",
  "story_ids": ["US-001"], "ac_ids": ["AC-002", "AC-003"], "estimate_points": 3, "depends_on": ["TASK-001"],
  "definition_of_done": ["Unit test cho AC-002, AC-003", "Trả 400 khi thu nhập âm"]}]}
```

## Không được làm
- Không tạo task "làm hết backend".
- Không để AC mồ côi.
