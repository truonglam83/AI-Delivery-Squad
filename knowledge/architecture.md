# Kiến Trúc Dự Án Mục Tiêu (Target System Architecture)

Tài liệu này cung cấp ngữ cảnh kiến trúc chuẩn cho các Agent khi thiết kế và lập trình giải pháp.

---

## 1. Nguyên Tắc Thiết Kế (Architectural Principles)

1. **Hàm Thuần Túy & Xác Định (Pure & Deterministic Functions):**
   - Các hàm tính toán logic nghiệp vụ cốt lõi (ví dụ: tính thuế, phí vận chuyển, chiết khấu) phải là các hàm thuần túy: Cùng một đầu vào luôn trả về cùng một đầu ra, không phụ thuộc vào trạng thái ngầm.
2. **Tách Biệt Cấu Hình Khỏi Logic (Configuration Separation):**
   - Các hệ số, tỷ lệ phần trăm (như mức thuế VAT `0.08`, ngưỡng miễn phí ship) phải được khai báo thành hằng số ở đầu module hoặc truyền qua tham số có giá trị mặc định.
   - Tuyệt đối không nhúng số cứng (magic numbers) sâu trong các vòng lặp hoặc biểu thức toán học.
3. **Phòng Ngự Bằng Kiểu Dữ Liệu & Kiểm Thử (Defensive Programming):**
   - Kiểm tra điều kiện tiên quyết (Preconditions) ngay ở đầu hàm: kiểm tra giá trị âm, kiểu dữ liệu không hợp lệ và raise Exception sớm (Fail-Fast principle).

---

## 2. Cấu Trúc Module Mẫu Chuẩn Cho Một Tính Năng

```python
"""Module [Tên tính năng]: Mô tả ngắn gọn nhiệm vụ."""

from typing import Union
import math

# 1. Hằng số cấu hình mặc định
DEFAULT_TAX_RATE: float = 0.08

# 2. Lớp ngoại lệ tùy biến (nếu cần)
class InvalidAmountError(ValueError):
    """Ngoại lệ khi số tiền đầu vào không hợp lệ."""
    pass

# 3. Hàm nghiệp vụ chính
def calculate_tax(amount: float, rate: float = DEFAULT_TAX_RATE) -> float:
    """Tính tiền thuế dựa trên số tiền gốc và thuế suất.
    
    Args:
        amount: Số tiền trước thuế (phải >= 0).
        rate: Thuế suất áp dụng (mặc định 0.08 = 8%).
        
    Returns:
        Tiền thuế đã được làm tròn đến hàng đơn vị VNĐ.
        
    Raises:
        InvalidAmountError: Nếu amount < 0.
        TypeError: Nếu amount hoặc rate không phải là số.
    """
    if not isinstance(amount, (int, float)):
        raise TypeError("Số tiền phải là số thực hoặc số nguyên.")
    if amount < 0:
        raise InvalidAmountError(f"Số tiền không được âm: {amount}")
        
    tax = amount * rate
    return round(tax)
```
