# Lập change request từ tài liệu mới

## Mục tiêu
Lập change request khi khách gửi tài liệu mới, để PM hoặc BA quyết ở H1 trước khi đụng tới task.

## Cách làm
Có `debate` (quay lại từ hội đồng debate change request) thì xử lý hết `debate.unresolved` trước, mỗi điểm sửa đúng target được nêu.

- **Bước 1.** Với mỗi `diff.changes`, tìm REQ có `source_ref` trỏ vào heading đó. Đoạn đổi chữ mà không đổi nghĩa thì ghi vào `unaffected` kèm lý do.
- **Bước 2.** Từ REQ tìm story, AC trong `requirements.backlog`, rồi task trong `tasks` và issue trong `issues`.
- **Bước 3.** Issue Todo: `update_todo`. Đang làm: `flag_in_progress`. Done: `new_change_request`, không mở lại.
- **Bước 4.** `rework_points` cộng point của task phải làm lại hoặc làm mới. `summary` 3 đến 5 câu: đổi gì, ảnh hưởng gì, tốn bao nhiêu.

## Đầu ra mẫu
```json
{"base_version": 1, "new_version": 2, "requirement_changes": [{"req_id": "REQ-002", "kind": "modify", "before": "Bậc 1 đến 5 triệu", "after": "Bậc 1 đến 10 triệu", "doc_refs": ["D-001"]}], "unaffected": [], "affected_issues": [{"issue_number": 12, "task_id": "TASK-002", "status": "in_progress", "action": "flag_in_progress", "story_ids": ["US-001"], "ac_ids": ["AC-002"]}], "rework_points": 3, "summary": "Khách nâng ngưỡng bậc 1 lên 10 triệu. Ảnh hưởng TASK-002 đang làm, ước lượng làm lại 3 point."}
```

## Không được làm
- Không sửa baseline. H1 quyết.
- Không mở lại issue đã Done.
