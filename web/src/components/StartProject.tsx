import { Spinner } from './common'
import { useState } from 'react'
import { API_MODE, type WorkspaceApi } from '../api'

/** PM tải tài liệu yêu cầu lên để agent chạy flow dự án: debate → H1 → Tech Lead → H2 → tạo issue trên GitHub. */
export function StartProject({ api, login, onDone }: { api: WorkspaceApi; login: string; onDone: () => void }) {
  const [files, setFiles] = useState<File[]>([])
  const [busy, setBusy] = useState(false)
  const [err, setErr] = useState<string>()
  const [inputKey, setInputKey] = useState(0) // đổi key để xoá file đã chọn sau khi gửi
  if (!api.startProject) return null
  const start = async (picked = files) => {
    setBusy(true)
    setErr(undefined)
    try {
      await api.startProject!(picked, login)
      setFiles([])
      setInputKey((k) => k + 1)
      onDone()
    } catch (e) {
      setErr((e as Error).message)
    } finally {
      setBusy(false)
    }
  }
  return (
    <div className="start-project stack">
      <div className="small muted">
        Tải tài liệu yêu cầu (docx, xlsx, md, txt, pdf, csv). Agent đọc, hội đồng agent debate yêu cầu rồi kế hoạch, tự tạo issue trên GitHub, giao dev và cho task tự chạy. Bạn chỉ phải chốt H1, H2 khi hội đồng leo thang.
      </div>
      <div className="row wrap">
        <input key={inputKey} type="file" multiple accept=".docx,.xlsx,.md,.txt,.pdf,.csv" onChange={(e) => setFiles(Array.from(e.target.files ?? []))} aria-label="Chọn tài liệu" />
        <button className="btn primary" onClick={() => start()} disabled={busy || files.length === 0}>
          {busy ? <Spinner label="Đang tải lên và khởi động agent…" /> : `▶ Chạy flow dự án${files.length ? ` (${files.length} file)` : ''}`}
        </button>
        {API_MODE === 'mock' && (
          <button className="btn" disabled={busy} onClick={() => start([new File(['demo'], 'yeu_cau_quan_ly_kho.docx')])}>
            ▶ Chạy thử với tài liệu mẫu
          </button>
        )}
      </div>
      {err && <p className="danger small">{err}</p>}
    </div>
  )
}
