# Gộp tài liệu đầu vào

## Mục tiêu
Biến bộ tài liệu thô thành một bản Markdown duy nhất để mọi agent sau đọc cùng một nguồn. Không dùng LLM, không tóm tắt, không sửa nội dung.

## Cách làm
- **Bước 1.** Chỉ nhận `.docx`, `.xlsx`, `.md`, `.txt`. File khác ghi vào `warnings`, không dừng cả lô.
- **Bước 2.** Đọc bằng `InputIngestor.ingest`: heading giữ cấp `#`, bảng chuyển thành bảng Markdown.
- **Bước 3.** Mỗi file mở đầu bằng `<!-- source: tên-file -->` để PM và BA trích dẫn `source_ref` chính xác.

## Đầu ra mẫu
```json
{"documents": [{"path": "uploads/yeu_cau.docx", "kind": "docx", "sha256": "9f2c1e0b7a4d3c5e6f8a9b0c1d2e3f4a5b6c7d8e9f0a1b2c3d4e5f6a7b8c9d0e", "chars": 5120}],
 "markdown": "<!-- source: yeu_cau.docx -->\n# yeu_cau.docx\n…", "warnings": ["Bỏ qua logo.png: định dạng .png chưa hỗ trợ"]}
```

## Không được làm
- Không rút gọn, dịch hay diễn giải lại tài liệu.
- Không bỏ qua file lỗi mà không ghi cảnh báo.
