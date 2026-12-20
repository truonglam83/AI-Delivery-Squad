# Mở hoặc cập nhật PR

## Mục tiêu
Một task có đúng một PR suốt vòng đời, kể cả qua nhiều vòng sửa.

## Cách làm
- Trước bước này, `sync_pr` đã kéo develop mới nhất vào branch; xung đột thì Dev Agent đã gộp trước khi tới đây.
- **Bước 1.** Tìm PR mở theo `implementation.branch`. Có thì `created: false`.
- **Bước 2.** Chưa có thì mở PR, tiêu đề `[TASK-002] …`, body có `Refs #<issue>` để link issue. Không dùng `Closes`, vì issue chỉ đóng bằng close-issue sau khi Lead duyệt evidence (H11) và MR đã merge.
- **Bước 2b.** Vòng sửa bug: task chỉ merge sau H11 nên bug tìm thấy lúc test được sửa **trên cùng MR** của task. Comment link MR lên bug mới (một lần), ghi `bug_issues`. Riêng task đã merge từ trước (flow cũ) thì vẫn mở MR mới từ branch `bug/<BUG-ID>-…`.
- **Bước 3.** MR mới: assign `assignment.developer` (dev đã code, được ping khi có Change request) và add `assignment.reviewer` (dev khác người code) để review: hội đồng debate code phản biện trước, reviewer chốt ở H6 khi leo thang. MR đã có: không đổi assignee và reviewer.

## Đầu ra mẫu
```json
{"number": 31, "url": "https://github.com/org/repo/pull/31", "head_branch": "task/TASK-002-tax-api", "created": true}
```

## Không được làm
- Không mở PR thứ hai cho cùng branch.
- Không add reviewer ở bước này.
- Không dùng `Closes #` trong body.
