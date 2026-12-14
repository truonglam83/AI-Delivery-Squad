# Log bug lên GitHub

## Mục tiêu
Mỗi bug thành một issue riêng, link về issue gốc của dev để truy vết.

## Cách làm
- **Bước 1.** Tiêu đề `[BUG-001] …`, body bắt đầu bằng `Bug của #<issue gốc>`, có bước tái hiện, mong đợi, thực tế, bằng chứng. Label `type: bug`, `status: Todo`.
- **Bước 2.** Giữ bug các vòng trước trong `bugs`. Bug nào `bug_fix` báo `fixed` thì đóng issue bug, comment MR đã sửa nó (`pull_request` khi bug nằm trong `pull_request.bug_issues`), đặt `closed: true`.

## Đầu ra mẫu
```json
{"bugs": [{"bug_id": "BUG-001", "number": 40, "url": "https://github.com/org/repo/issues/40", "parent_issue": 12}]}
```

## Không được làm
- Không tạo bug khi tester chưa xác nhận ở G4.
