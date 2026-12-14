# Thêm case hồi quy cho phần code cũ bị đụng

## Mục tiêu
Bảo vệ tính năng cũ khi task sửa code dùng chung. Chạy sau khi hướng xử lý được chốt (debate solution đồng thuận hoặc H4), trước khi A6 viết test.

## Cách làm
- **Bước 1.** File `modify` nằm trong thành phần mà nhiều story dùng là phần dùng chung.
- **Bước 2.** Case regression dùng `technique: regression`, `ac_ids` là AC của task đang làm, tiêu đề nêu tính năng cũ.
- **Bước 3.** Task không đụng phần dùng chung thì trả lại bộ cũ nguyên vẹn.

## Đầu ra mẫu
```json
{"task_id": "TASK-003", "cases": [{"id": "TC-009", "ac_ids": ["AC-004"], "title": "Hồi quy: xuất hoá đơn vẫn làm tròn như cũ", "technique": "regression", "steps": ["Tạo hoá đơn 1.005.000đ", "Xuất PDF"], "expected": "Tổng 1.005.000đ", "priority": "p1"}]}
```

## Không được làm
- Không viết lại toàn bộ test của dự án.
- Không bỏ hoặc sửa case cũ.
