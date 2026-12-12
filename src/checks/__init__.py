"""Quality check chạy bằng code cho output của skill.

Mỗi hàm có chữ ký `check(output, inputs) -> list[str]`:
- `output`: contract skill vừa trả về (đã parse thành công)
- `inputs`: dict tên input → contract đã bind
Trả về danh sách lỗi; rỗng nghĩa là đạt.
"""
