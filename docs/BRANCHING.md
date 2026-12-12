# Quy tắc branch và release

## Các nhánh

| Nhánh | Vai trò |
|---|---|
| `main` | Bản đã release. Không commit hay mở PR task trực tiếp vào đây. |
| `develop` | Nhánh tích hợp hằng ngày. Mọi task đều tách ra từ đây và merge về đây. |
| `feature/<mã-task>-<mô-tả>` | Nhánh làm một task (fix lỗi dùng `fix/...`). |

## Khi nhận một task

```bash
git fetch origin
git checkout -b feature/<mã-task>-<mô-tả> origin/develop
# ... làm việc, commit ...
git push -u origin feature/<mã-task>-<mô-tả>
```

Mở PR với **base = `develop`**. Workflow `CI` chạy test trên PR, test xanh mới merge.

## Release hằng ngày

Workflow `Daily release (develop -> main)` (`.github/workflows/daily-release.yml`)
chạy lúc 00:00 giờ Việt Nam mỗi ngày:

1. Nếu `develop` không có commit mới so với `main` thì bỏ qua.
2. Chạy test trên `develop`. Test đỏ thì dừng, không release.
3. Merge `develop` vào `main`, gắn tag `vYYYY.MM.DD`, tạo GitHub Release kèm release note tự sinh.
4. Đồng bộ lại `main` về `develop`.

Muốn release sớm: vào tab **Actions → Daily release → Run workflow**.

Hotfix gấp trên production: tách `hotfix/...` từ `main`, PR vào `main`,
sau đó lần release kế tiếp sẽ tự đồng bộ ngược về `develop`.
