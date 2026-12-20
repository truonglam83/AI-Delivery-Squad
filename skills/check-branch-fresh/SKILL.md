# Kiểm branch có tụt develop không

## Mục tiêu
Kết quả test chỉ có giá trị nếu test trên code bằng develop mới nhất. Develop có commit mới trong lúc test (task khác vừa merge) thì phải cập nhật MR và test lại.

## Cách làm
- **Bước 1.** So branch của MR với develop (`github.compare_branch`).
- **Bước 2.** Bằng nhau: `up_to_date: true`, workflow đi tiếp. Tụt: `up_to_date: false`, engine post comment **Change request** lên MR (cùng format kết quả cổng). Workflow quay về bước cập nhật MR (`sync_pr`): kéo develop vào branch, hội đồng review lại MR rồi test lại.

## Đầu ra mẫu
```json
{"branch": "task/TASK-002", "base": "develop", "behind_by": 0, "action": "checked", "ok": true, "up_to_date": true, "note": "task/TASK-002 đã bằng develop"}
```

## Không được làm
- Không tự cập nhật branch ở bước này, chỉ kiểm.
