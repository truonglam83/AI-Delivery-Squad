# Viết user story và acceptance criteria

## Mục tiêu
Biến phạm vi thành backlog mà dev code được và tester test được, không cần hỏi lại.

## Cách làm
- **Bước 1.** Mỗi REQ mức `must` hoặc `should` có ít nhất một story `US-001`. Một story chỉ phục vụ một vai trò người dùng và một hành động. `requirement_ids` liệt kê REQ nó phục vụ.
- **Bước 2.** Mỗi AC có `given`, `when`, `then` với giá trị cụ thể. Story `must` cần thêm ít nhất một AC `boundary` hoặc `negative`. Ví dụ biên: thu nhập đúng bằng ngưỡng bậc, ngay dưới, ngay trên.
- **Bước 3.** Công thức, tỉ lệ, ngưỡng trong tài liệu thành `BR-001` với `source_ref`. AC nên nhắc mã BR khi dùng quy tắc đó.
- **Bước 4.** Rà SK-STORY-01 đến 05. Ba check script sẽ chạy lại sau khi bạn trả kết quả, sai thì phải làm lại.

## Đầu ra mẫu
```json
{"stories": [{"id": "US-001", "requirement_ids": ["REQ-001"], "as_a": "kế toán", "i_want": "nhập thu nhập tháng và nhận số thuế phải nộp",
  "so_that": "khấu trừ đúng cho nhân viên", "priority": "must",
  "acceptance_criteria": [
   {"id": "AC-001", "kind": "happy", "given": "thu nhập tính thuế 10.000.000 VND", "when": "bấm Tính", "then": "thuế = 750.000 VND (BR-001)"},
   {"id": "AC-002", "kind": "boundary", "given": "thu nhập tính thuế đúng 5.000.000 VND", "when": "bấm Tính", "then": "thuế = 250.000 VND, áp bậc 1"},
   {"id": "AC-003", "kind": "negative", "given": "thu nhập âm", "when": "bấm Tính", "then": "báo lỗi 'Thu nhập không hợp lệ', không tính"}]}],
 "business_rules": [{"id": "BR-001", "statement": "Bậc 2: 5-10 triệu, thuế suất 10%", "source_ref": "yeu_cau_tinh_thue.docx > Bảng thuế suất"}]}
```

## Không được làm
- Không viết AC chung chung kiểu "hệ thống chạy đúng".
- Không tạo story cho mục out_of_scope.
- Không thay đổi ưu tiên PM đã gán.
