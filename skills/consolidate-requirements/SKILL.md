# Chốt bộ yêu cầu

## Mục tiêu
Tạo đúng một gói để người PM hoặc BA thật duyệt ở cổng G1. Gói phải cho biết ngay cần quyết gì.

## Cách làm
- **Bước 1.** `summary`: mục tiêu, số REQ theo ưu tiên, số story, số AC, và số điểm còn bất đồng.
- **Bước 2.** Chép `scope` và `backlog` nguyên văn. Skill này không sửa nội dung, chỉ đóng gói. `version` tăng 1 mỗi lần quay lại từ G1.
- **Bước 3.** Điểm còn mở trong `debate.unresolved` đưa vào `unresolved` (đổi thành Objection: target, issue, proposal, severity). Nếu `debate.escalation_reasons` có nội dung thì nêu rõ trong summary vì sao cần người chốt. Điều đã thống nhất qua debate (ví dụ "Không làm quyết toán năm") đưa vào `decisions`.

## Đầu ra mẫu
```json
{"version": 1, "summary": "6 REQ (4 must, 2 should), 8 story, 21 AC. Còn 1 điểm cần quyết: giảm trừ gia cảnh.",
 "scope": {"…": "…"}, "backlog": {"…": "…"},
 "unresolved": [{"target_id": "BR-003", "issue": "Chưa rõ mức giảm trừ", "proposal": "Hỏi khách", "severity": "major"}],
 "decisions": ["Không làm quyết toán thuế năm"]}
```

## Không được làm
- Không sửa story hay AC ở bước này.
- Không giấu điểm bất đồng.
