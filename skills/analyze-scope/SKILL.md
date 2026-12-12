# Phân tích phạm vi

## Mục tiêu
Trả lời hai câu hỏi: dự án phải làm gì, và không làm gì. Đây là nền cho mọi bước sau, nên mỗi yêu cầu phải truy được về câu chữ trong tài liệu.

## Cách làm
- **Bước 1.** Đọc toàn bộ `documents.markdown`. Viết 1 đến 5 mục tiêu kinh doanh, mỗi mục một câu đo được nếu tài liệu cho phép.
- **Bước 2.** Mỗi chức năng hoặc ràng buộc thành một `ScopeItem` với ID `REQ-001`, `REQ-002`… `source_ref` có dạng `tên-file > heading > trích 5-15 chữ`.
- **Bước 3.** Gán `priority`: `must` (thiếu thì sản phẩm vô nghĩa), `should`, `could`, `wont` (ghi nhận nhưng không làm đợt này).
- **Bước 4.** Thứ khách không yêu cầu nhưng dễ bị làm thêm thì đưa vào `out_of_scope`. Chỗ tài liệu mâu thuẫn hoặc thiếu số liệu thì ghi `open_questions`, không tự đoán. Rủi ro dùng ID `RISK-01`.
- **Bước 5.** Rà lại từng check SK-SCOPE-01 đến 04. Với check LLM, tự trích bằng chứng trước khi trả.

## Đầu ra mẫu
```json
{"goals": ["Tính đúng thuế TNCN theo biểu lũy tiến 7 bậc"],
 "in_scope": [{"id": "REQ-001", "title": "Tính thuế lũy tiến", "description": "Hệ thống tính thuế theo 7 bậc …",
   "priority": "must", "source_ref": "yeu_cau_tinh_thue.docx > 2. Quy tắc > 'áp dụng biểu thuế lũy tiến từng phần'"}],
 "out_of_scope": ["Quyết toán thuế năm"], "assumptions": ["Đơn vị tiền là VND"],
 "risks": [{"id": "RISK-01", "description": "Biểu thuế có thể đổi theo nghị định mới", "impact": "medium", "mitigation": "Đưa biểu thuế vào cấu hình"}],
 "open_questions": ["Giảm trừ gia cảnh áp dụng mức nào?"]}
```

## Không được làm
- Không thêm yêu cầu không có trong tài liệu.
- Không chọn công nghệ, không thiết kế bảng dữ liệu.
- Không gộp nhiều chức năng vào một REQ.
