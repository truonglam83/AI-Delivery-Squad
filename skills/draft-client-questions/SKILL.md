# Soạn câu hỏi gửi khách

## Mục tiêu
Biến câu hỏi mở thành danh sách gửi khách dễ trả lời. PM là người gửi.

## Cách làm
- **Bước 1.** Lấy mọi `scope.open_questions`, và điểm mức blocker trong `debate.unresolved` (hội đồng debate chưa tự chốt được). Câu trùng ý thì gộp. `source_question` chép nguyên câu gốc.
- **Bước 2.** `context` trích 1 đến 2 câu trong tài liệu làm phát sinh câu hỏi. `options` là 2 đến 3 cách hiểu hợp lý để khách chọn. `blocks` ghi REQ chưa làm được nếu chưa có trả lời.
- **Bước 3.** Câu chặn REQ must đứng trước. Viết như nói với khách: không dùng tên bảng, API hay mã nội bộ trừ mã REQ.

## Đầu ra mẫu
```json
{"questions": [{"id": "Q-01", "question": "Thu nhập được giảm trừ gia cảnh trước hay sau khi tính bậc thuế?", "context": "Tài liệu ghi 'giảm trừ theo quy định' nhưng không nói thứ tự.", "options": ["Giảm trừ trước rồi mới tính bậc", "Tính bậc rồi mới giảm trừ"], "blocks": ["REQ-003"], "source_question": "Thứ tự giảm trừ gia cảnh chưa rõ"}]}
```

## Không được làm
- Không tự gửi khách. PM gửi.
- Không tự chọn đáp án thay khách.
