# Rút quy tắc nghiệp vụ

## Mục tiêu
Gom mọi quy tắc nghiệp vụ thành danh sách có mã để story, test và code cùng trỏ vào.

## Cách làm
- **Bước 1.** Đọc theo từng module trong `scope`. Mỗi câu có dạng 'phải', 'không được', 'nếu... thì', công thức, ngưỡng số là một quy tắc. Tài liệu dài thì chia mỗi module một sub-agent.
- **Bước 2.** `source_ref` dạng `file > heading > trích 5-15 chữ`. Hai câu cùng nghĩa thì gộp, giữ cả hai nguồn.
- **Bước 3.** Quy tắc thiếu số liệu hoặc hiểu được nhiều cách thì thêm mã vào `ambiguous_ids`.

## Đầu ra mẫu
```json
{"rules": [{"id": "BR-003", "statement": "Làm tròn tiền thuế một lần ở cuối, tới hàng đồng", "source_ref": "yeu_cau.docx > Tính thuế > làm tròn đến đồng"}], "ambiguous_ids": []}
```

## Không được làm
- Không tự thêm quy tắc không có trong tài liệu.
- Không viết giải pháp kỹ thuật.
