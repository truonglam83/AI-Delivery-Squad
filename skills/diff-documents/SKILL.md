# So tài liệu mới với baseline

## Mục tiêu
Cho biết tài liệu mới khác bản baseline ở đâu, để A1 lập change request. Skill chạy bằng code `src/workers/diff_docs.py`, không dùng LLM.

## Cách làm
- **Bước 1.** Tách Markdown theo heading, đường heading dạng `Tính thuế > Bậc thuế`. Bỏ dòng trống và chú thích nguồn.
- **Bước 2.** Đoạn có ở bản mới mà không có ở baseline là `add`, ngược lại là `remove`, khác nội dung là `modify`. Đánh mã `D-001`, `D-002` theo thứ tự.
- **Bước 3.** Hai bản khác nhau mà không ra đoạn đổi nào nghĩa là đọc file sai, dừng và báo PM.

## Đầu ra mẫu
```json
{"base_version": 1, "new_version": 2, "changes": [{"ref": "D-001", "kind": "modify", "heading": "Tính thuế > Bậc thuế", "before": "Bậc 1 đến 5 triệu: 5%", "after": "Bậc 1 đến 10 triệu: 5%"}]}
```

## Không được làm
- Không đánh giá ảnh hưởng. Việc đó của A1 compare-versions.
- Không sửa baseline.
