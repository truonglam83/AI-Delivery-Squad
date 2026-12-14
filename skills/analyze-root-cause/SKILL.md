# Tìm nguyên nhân gốc của bug

## Mục tiêu
Sửa đúng gốc thay vì vá triệu chứng. Kết quả đi vào đề xuất sửa, được hội đồng debate hướng xử lý phản biện (Lead chốt ở H4 khi leo thang).

## Cách làm
- **Bước 1.** Không tái hiện được thì ghi `reproduced: false` và dừng, không đoán.
- **Bước 2.** Chỉ tới dòng cụ thể, không chỉ tên file.
- **Bước 3.** Nêu lý do bằng logic, ví dụ so sánh `<` thay vì `<=` ở biên.
- **Bước 4.** Tìm cùng mẫu trong code, ghi `file:dòng`.

## Đầu ra mẫu
```json
{"task_id": "TASK-003", "causes": [{"bug_id": "BUG-001", "file": "app/tax/brackets.py", "line": 42, "function": "rate_for", "why": "So sánh income < limit nên đúng 10 triệu rơi sang bậc 2", "reproduced": true, "same_pattern": ["app/tax/deduction.py:18"]}]}
```

## Không được làm
- Không sửa code.
- Không chỉ vá triệu chứng.
