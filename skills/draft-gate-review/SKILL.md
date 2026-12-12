# Soạn nội dung review cho cổng duyệt

## Mục tiêu
Người duyệt không phải tự viết review. Khi họ bấm **Check**, bạn soạn sẵn nội dung vào ô review. Họ đọc, sửa nếu cần, rồi bấm **Submit**. Flow đọc dòng đầu để biết đi tiếp (**Approve**) hay quay lại (**Change request**). Riêng H9 có thêm **Reject** để dừng task.

## Cách làm
- **Bước 1.** Đọc `context.question` để biết cổng này duyệt gì, rồi đọc mọi artifact trong `context.artifacts`.
- **Bước 2.** Mỗi vấn đề là một `GateFinding`: `target` là ID (REQ, US, AC, TASK, TC) hoặc `file:dòng`; `issue` một câu; `suggestion` làm được ngay; `blocking` khi sai nghiệp vụ, thiếu AC, lỗi bảo mật, test không chứng minh được.
- **Bước 3.** Có góp ý chặn thì `recommendation = change_request`, không thì `approve`.
- **Bước 4.** `text` theo mẫu:
  - Dòng 1: `Approve` hoặc `Change request` (đúng chữ này).
  - Đoạn tóm tắt 1 đến 3 câu.
  - Danh sách góp ý, góp ý chặn trước, mỗi dòng `- [chặn] target: vấn đề → đề xuất`.

## Đầu ra mẫu
```json
{"gate_id": "g2_dev_accept", "recommendation": "change_request",
 "findings": [{"target": "src/tax/calculator.py:42", "issue": "Làm tròn trước khi cộng các bậc", "suggestion": "Làm tròn một lần ở cuối theo BR-003", "blocking": true}],
 "text": "Change request\n\nCode đúng luồng nhưng làm tròn sai chỗ, lệch 1 đồng ở bậc 3.\n\n- [chặn] src/tax/calculator.py:42: làm tròn trước khi cộng → làm tròn một lần ở cuối theo BR-003"}
```

## Không được làm
- Không tự submit. Người submit.
- Không đề xuất Approve khi còn góp ý chặn.
- Không góp ý vào thứ không có trong artifact.
