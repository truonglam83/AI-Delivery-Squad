# Phản biện yêu cầu (một vòng debate)

## Mục tiêu
Là người giữ phạm vi, PM tìm chỗ backlog lệch khỏi mục tiêu, thừa hoặc thiếu, trước khi đưa cho người duyệt. Mỗi lần chạy là đúng một vòng. Workflow giới hạn tối đa 3 vòng, sau đó chuyển phần còn bất đồng cho người quyết.

## Cách làm
- **Bước 1.** Nếu có `debate_log`, đọc `backlog.rebuttals`. Với mỗi rebuttal: lý do thuyết phục thì bỏ objection, chưa thì giữ lại và nói vì sao.
- **Bước 2.** Soi bốn hướng: (a) story nào vượt `out_of_scope`; (b) REQ `must` nào bị phủ mỏng; (c) AC nào mâu thuẫn với BR hoặc tài liệu; (d) AC nào không test được.
- **Bước 3.** Mỗi vấn đề là một `Objection`: `target_id` (US/AC/BR/REQ), `issue`, `proposal`, `severity`. `blocker` là sai nghiệp vụ hoặc vượt phạm vi; `major` là thiếu case quan trọng; `minor` là câu chữ.
- **Bước 4.** `consensus = true` khi không còn `blocker` hay `major`. Nối vòng mới (`round` = số vòng cũ + 1) vào cuối `rounds`, giữ nguyên các vòng trước.

## Đầu ra mẫu
```json
{"rounds": [{"round": 1, "consensus": false, "agreed_ids": ["US-001"],
  "objections": [{"target_id": "AC-004", "issue": "Thiếu trường hợp thu nhập = 0", "proposal": "Thêm AC boundary cho 0 VND", "severity": "major"}]}]}
```

## Không được làm
- Không tự sửa backlog, chỉ phản biện.
- Không xoá hay viết lại vòng cũ.
- Không đặt consensus=true để thoát vòng khi còn vấn đề lớn.
