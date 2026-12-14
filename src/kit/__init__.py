"""Bộ đồ nghề dùng chung (squad kit): những phần mọi agent, skill đều cần, dựng một lần và tái sử dụng để đỡ tốn token.

| Module | Gom phần lặp lại nào | Tiết kiệm nhờ |
|---|---|---|
| `prompt.py` | Rules, knowledge, hướng dẫn skill, schema contract | Xếp khối dùng chung lên đầu và đặt mốc cache, nên agent khác nhau dùng cùng skill (hay cùng bộ rule) đọc lại từ cache thay vì trả giá đầy đủ |
| `compact.py` | JSON input và JSON schema gửi cho model | Bỏ khoảng trắng, field rỗng, `title` thừa của schema |
| `prompt.py` (`user_blocks`) | Phần chung của một vòng debate (task, đề xuất, lịch sử) | Thành viên hội đồng thứ 2 trở đi đọc phần đó từ cache |
| `repo_map.py` | Bản đồ repo "as-is" (cây file, symbol, lệnh test) | Tính một lần mỗi commit, agent viết code khỏi phải tự liệt kê từng thư mục |
| `savings.py` | | `python -m src.kit report`: đo trước/sau trên flow mẫu |

Xem docs/SHARED_KIT.md.
"""
