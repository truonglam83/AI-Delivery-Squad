# Soát bảo mật của diff

## Mục tiêu
Bắt lỗi bảo mật trước khi MR tới người review. Kết quả đi vào review-pull-request; còn blocker thì review không PASSED.

## Cách làm
- **Bước 1.** Chỉ đọc phần diff, không soát cả repo.
- **Bước 2.** Kiểm phân quyền trước: API mới có kiểm role chưa.
- **Bước 3.** Chuỗi giống key, token, mật khẩu là blocker.
- **Bước 4.** Log in email, số điện thoại, CCCD là major.

## Đầu ra mẫu
```json
{"task_id": "TASK-003", "sensitive_areas": ["API tính thuế đọc thu nhập người dùng"], "findings": [{"category": "A01-access", "severity": "blocker", "file": "app/api/tax.py", "line": 18, "problem": "API trả thu nhập của user_id bất kỳ, không kiểm người gọi", "fix": "So user_id với người đăng nhập hoặc yêu cầu role admin"}], "summary": "1 lỗi chặn về phân quyền"}
```

## Không được làm
- Không báo lỗi chung chung không chỉ chỗ.
- Không sửa code.
