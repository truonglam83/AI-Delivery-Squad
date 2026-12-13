# Cập nhật yêu cầu theo change request

## Mục tiêu
Đưa tài liệu mới vào gói yêu cầu mà không làm xáo trộn phần không đổi.

## Cách làm
- **Bước 1.** Đọc `change_request.requirement_changes`. Chỉ sửa story và AC của REQ trong đó. Story sửa giữ mã cũ, AC sửa giữ mã cũ.
- **Bước 2.** REQ mới thì thêm story mới với mã tiếp theo. REQ bỏ thì story của nó ghi `remove` trong `story_changes`. Quy tắc đổi thì sửa `business_rules`.
- **Bước 3.** `package.version` = version cũ + 1. `story_changes` liệt kê đủ story thêm, sửa, bỏ kèm AC đổi.

## Đầu ra mẫu
```json
{"package": {"version": 2, "summary": "Tài liệu v2 đổi ngưỡng bậc 1 lên 10 triệu, sửa US-001.", "scope": "...", "backlog": "..."}, "story_changes": [{"story_id": "US-001", "kind": "modify", "ac_ids": ["AC-002"]}]}
```

## Không được làm
- Không sửa story không liên quan tới change request.
- Không đổi mã story hay AC đang có.
