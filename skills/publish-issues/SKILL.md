# Tạo issue trên GitHub

## Mục tiêu
Đưa task lên GitHub để GitHub là nơi lưu sự thật về trạng thái.

## Cách làm
- **Bước 1.** Body có mã task, layer, point, mô tả, danh sách story và AC, phụ thuộc, checklist definition of done.
- **Bước 2.** Tiêu đề `[TASK-001] …`. Label: `status: Todo`, `type: task`, `layer: be`.

## Đầu ra mẫu
```json
{"issues": [{"task_id": "TASK-001", "number": 12, "url": "https://github.com/org/repo/issues/12", "labels": ["status: Todo", "type: task", "layer: db"]}]}
```

## Không được làm
- Không tạo issue trùng khi chạy lại: engine chỉ gọi lại skill này nếu lần trước lỗi trước khi tạo xong.
