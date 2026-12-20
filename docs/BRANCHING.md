# Quy tắc branch và release

## Các nhánh

| Nhánh | Vai trò |
|---|---|
| `main` | Bản đã release. Không commit hay mở PR task trực tiếp vào đây. |
| `develop` | Nhánh tích hợp. Mọi task đều tách ra từ đây và merge về đây. |
| `feature/<mã-task>-<mô-tả>` | Nhánh làm một task (fix lỗi dùng `fix/...`). |

## Khi nhận một task

```bash
git fetch origin
git checkout -b feature/<mã-task>-<mô-tả> origin/develop
# ... làm việc, commit ...
git push -u origin feature/<mã-task>-<mô-tả>
```

Mở PR với **base = `develop`**. Workflow `CI` chạy test trên PR, test xanh mới merge.

## Release hằng tuần

Workflow `Weekly release (develop -> main)` (`.github/workflows/weekly-release.yml`)
chạy lúc 23:59 tối thứ 7 hằng tuần, giờ Việt Nam (GitHub có thể cho chạy trễ vài tiếng):

1. Nếu `develop` không có commit mới so với `main` thì bỏ qua.
2. Chạy test trên `develop`. Test đỏ thì dừng, không release.
3. Merge `develop` vào `main`, gắn tag `vYYYY.MM.DD`, tạo GitHub Release kèm release note tự sinh.
4. Đồng bộ lại `main` về `develop`.

Cần hotfix hoặc release sớm hơn lịch: vào tab **Actions → Weekly release → Run workflow**.

Hotfix gấp trên production: tách `hotfix/...` từ `main`, PR vào `main`,
sau đó lần release kế tiếp sẽ tự đồng bộ ngược về `develop`.
