# Mở hoặc cập nhật PR

## Mục tiêu
Một task có đúng một PR suốt vòng đời, kể cả qua nhiều vòng sửa.

## Cách làm
- **Bước 1.** Tìm PR mở theo `implementation.branch`. Có thì `created: false`.
- **Bước 2.** Chưa có thì mở PR, tiêu đề `[TASK-002] …`, body có `Refs #<issue>` để link issue. Không dùng `Closes`, vì GitHub sẽ tự đóng issue ngay khi merge trong khi issue còn phải qua Need test.
- **Bước 2b.** Vòng sửa bug (task đã merge, còn bug mở): luôn là MR mới từ branch `bug/<BUG-ID>-…`, tiêu đề `[BUG-001, BUG-002] Sửa bug của #<issue gốc>`, body `Sửa bug: #40, #41` và `Issue gốc: #12`. Comment link MR lên từng bug và issue gốc. Branch trùng branch đã merge thì dừng báo lỗi. Ghi `bug_issues`, `parent_issue`.
- **Bước 3.** MR mới: assign `assignment.developer` (dev đã code, được ping khi có Change request) và add `assignment.reviewer` (dev khác người code) để review: hội đồng debate code phản biện trước, reviewer chốt ở H6 khi leo thang. MR đã có: không đổi assignee và reviewer.

## Đầu ra mẫu
```json
{"number": 31, "url": "https://github.com/org/repo/pull/31", "head_branch": "task/TASK-002-tax-api", "created": true}
```

## Không được làm
- Không mở PR thứ hai cho cùng branch.
- Không add reviewer ở bước này.
- Không dùng `Closes #` trong body.
