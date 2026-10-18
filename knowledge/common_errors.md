# Các Lỗi Phổ Biến Cần Tránh (Common Anti-Patterns & Pitfalls)

Tài liệu này tổng hợp các lỗi mà AI Coder thường mắc phải để Agent chủ động phòng tránh và Reviewer chủ động bắt lỗi.

---

## 1. Lỗi Làm Tròn Số Thực Trong Tài Chính / Thuế
* **Hiện tượng:** Trong Python, phép nhân số thực có thể gây sai số nhị phân:
  ```python
  0.1 + 0.2  # Kết quả: 0.30000000000000004 thay vì 0.3
  100000 * 0.08  # Kết quả: 8000.0
  ```
* **Cách khắc phục:** 
  - Luôn sử dụng hàm `round(val, n)` hoặc định dạng số nguyên `int(round(...))` khi tính toán tiền tệ VNĐ.
  - Trong test case, nếu so sánh số thực thì dùng `math.isclose(...)` hoặc `pytest.approx(...)`.

---

## 2. Bỏ Sót Tình Huống Biên (Edge Cases)
* **Hiện tượng:** Coder chỉ viết code cho trường hợp đúng (Happy Path, ví dụ `amount = 100000`), quên mất các trường hợp:
  - `amount == 0`: Có tính ra 0đ không?
  - `amount < 0`: Đơn hàng âm có bị chấp nhận không? (Phải chặn và báo lỗi).
  - `amount = 999999999999`: Số tiền cực lớn có làm tràn số hay lỗi không?
* **Cách khắc phục:** Tech Lead phải ghi rõ các case này trong AC, Developer phải viết code validate và test đầy đủ.

---

## 3. Lỗi Tham Số Mặc Định Có Thể Biến Đổi (Mutable Default Arguments)
* **Hiện tượng:**
  ```python
  # SAI: Danh sách items sẽ bị tích lũy qua các lần gọi hàm
  def add_order(item, items=[]):
      items.append(item)
      return items
  ```
* **Cách khắc phục:**
  ```python
  # ĐÚNG:
  def add_order(item, items=None):
      if items is None:
          items = []
      items.append(item)
      return items
  ```

---

## 4. Test Case Sơ Sài (Weak Assertions)
* **Hiện tượng:** Viết test chỉ kiểm tra hàm có chạy được không chứ không kiểm tra kết quả đúng:
  ```python
  # SAI: Chỉ kiểm tra hàm trả về cái gì đó không rỗng
  def test_tax():
      res = calculate_tax(100000)
      assert res is not None  # Không chứng minh được thuế là 8%!
  ```
* **Cách khắc phục:**
  ```python
  # ĐÚNG: Assert chính xác giá trị mong đợi theo Acceptance Criteria
  def test_tax():
      assert calculate_tax(100000) == 8000
  ```
