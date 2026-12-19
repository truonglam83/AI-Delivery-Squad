import { loginUrl } from '../api/auth'

const ERRORS: Record<string, string> = {
  state: 'Phiên đăng nhập hết hạn hoặc không khớp, thử lại.',
  exchange: 'GitHub không xác nhận được lần đăng nhập này, thử lại.',
  access_denied: 'Bạn đã từ chối cấp quyền trên GitHub.',
}

/** Trang đăng nhập: chỉ có một cách là GitHub. */
export function Login() {
  const err = new URLSearchParams(location.search).get('login_error')
  return (
    <div className="login-page">
      <div className="login-card card">
        <div className="brand login-brand">
          <span className="logo">◆</span> AI Delivery Squad
        </div>
        <h1>Đăng nhập</h1>
        <p className="muted small">
          Dùng tài khoản GitHub của bạn. Hệ thống chạy một dự án một lúc: bạn vào được nếu có quyền trên repo của dự án, role theo cấu hình của PM.
        </p>
        {err && <div className="login-error small">{ERRORS[err] ?? `Đăng nhập lỗi: ${err}`}</div>}
        <a className="btn gh-btn" href={loginUrl}>
          <GitHubMark /> Đăng nhập bằng GitHub
        </a>
        <p className="muted small">Hệ thống xin quyền đọc hồ sơ và repo của bạn. Token GitHub chỉ lưu ở server, không lưu trên trình duyệt.</p>
      </div>
    </div>
  )
}

export function GitHubMark({ size = 18 }: { size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 16 16" aria-hidden="true" fill="currentColor">
      <path d="M8 0C3.58 0 0 3.58 0 8c0 3.54 2.29 6.53 5.47 7.59.4.07.55-.17.55-.38 0-.19-.01-.82-.01-1.49-2.01.37-2.53-.49-2.69-.94-.09-.23-.48-.94-.82-1.13-.28-.15-.68-.52-.01-.53.63-.01 1.08.58 1.23.82.72 1.21 1.87.87 2.33.66.07-.52.28-.87.51-1.07-1.78-.2-3.64-.89-3.64-3.95 0-.87.31-1.59.82-2.15-.08-.2-.36-1.02.08-2.12 0 0 .67-.21 2.2.82.64-.18 1.32-.27 2-.27.68 0 1.36.09 2 .27 1.53-1.04 2.2-.82 2.2-.82.44 1.1.16 1.92.08 2.12.51.56.82 1.27.82 2.15 0 3.07-1.87 3.75-3.65 3.95.29.25.54.73.54 1.48 0 1.07-.01 1.93-.01 2.2 0 .21.15.46.55.38A8.013 8.013 0 0016 8c0-4.42-3.58-8-8-8z" />
    </svg>
  )
}
