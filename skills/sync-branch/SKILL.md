# Kéo develop mới nhất vào branch

## Mục tiêu
Code được review và test luôn là code của task **cộng với develop mới nhất**. Branch tụt develop thì kết quả test không còn đúng khi merge.

## Cách làm
- **Bước 1.** So `task/<TASK-ID>` với develop (`github.compare_branch`). Bằng nhau thì trả `action: none`.
- **Bước 2.** Tụt thì merge develop vào branch ngay trên GitHub (`github.update_branch`, như nút "Update branch"), trả `action: updated` và số commit đã kéo về trong `behind_by`.
- **Bước 3.** Xung đột thì không tự sửa: trả (engine post Change request lên issue/MR), `action: conflict`, `ok: false`. Workflow đưa về Dev Agent gộp develop vào branch, sửa xung đột rồi push lên cùng MR.
- **Bước 4.** Bước trước khi test (có `issue` và `assignment`): assign tester vào issue gốc, engine chuyển label sang Need test.

## Đầu ra mẫu
```json
{"branch": "task/TASK-002", "base": "develop", "behind_by": 3, "action": "updated", "ok": true, "up_to_date": true, "tester": "binh", "note": "Đã merge 3 commit mới của develop vào task/TASK-002"}
```

## Không được làm
- Không rebase hay force-push branch của task.
- Không tự sửa xung đột.
