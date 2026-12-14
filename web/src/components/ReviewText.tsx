import { useLayoutEffect, useRef } from 'react'

/** Kết quả đọc từ dòng "Kết quả: ..." của nhận xét. */
export type ReviewResult = 'approve' | 'change_request'

const RESULT_LINE = /^\s*kết quả\s*:\s*(.*)$/im

/** Đọc dòng "Kết quả:" để biết nút Submit sẽ chốt hay yêu cầu sửa. Không có hoặc không rõ thì trả undefined. */
export function parseResult(text: string): ReviewResult | undefined {
  const v = RESULT_LINE.exec(text)?.[1]?.trim().toLowerCase()
  if (!v) return undefined
  if (/^(change request|request changes?|yêu cầu sửa|cần sửa|reject|từ chối)/.test(v)) return 'change_request'
  if (/^(approve|approved|chốt|đồng ý|ok|pass)/.test(v)) return 'approve'
  return undefined
}

/** Bản nháp chưa có dòng "Kết quả:" thì thêm vào đầu, theo đề xuất của hội đồng. */
export function withResultLine(draft: string, recommendation?: string): string {
  if (RESULT_LINE.test(draft)) return draft
  const result = recommendation && recommendation !== 'approve' ? 'Change request' : 'Approve'
  return `Kết quả: ${result}\nNội dung: ${draft}`.trimEnd()
}

/** Ô nhận xét tự cao vừa nội dung, không cần kéo. */
export function AutoTextarea({ value, onChange, disabled, id }: { value: string; onChange: (v: string) => void; disabled?: boolean; id?: string }) {
  const ref = useRef<HTMLTextAreaElement>(null)
  useLayoutEffect(() => {
    const el = ref.current
    if (!el) return
    el.style.height = 'auto'
    el.style.height = `${el.scrollHeight + 2}px`
  }, [value])
  return <textarea id={id} ref={ref} className="auto-grow" rows={2} value={value} disabled={disabled} onChange={(e) => onChange(e.target.value)} />
}

/** Gợi ý dưới ô nhận xét: nút Submit sẽ làm gì theo dòng "Kết quả:". */
export function ResultHint({ result }: { result?: ReviewResult }) {
  if (!result) return <span className="error small">Dòng đầu cần ghi "Kết quả: Approve" hoặc "Kết quả: Change request".</span>
  return (
    <span className="muted small">
      {result === 'approve' ? 'Kết quả: Approve, Submit sẽ chốt và cho agent chạy tiếp.' : 'Kết quả: Change request, Submit sẽ gửi về cho agent sửa theo nội dung trên.'}
    </span>
  )
}
