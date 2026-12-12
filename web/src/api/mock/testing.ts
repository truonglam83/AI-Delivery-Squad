import type { Issue, ProjectConfig, TestCaseView, TestExecutionView } from '../types'

/** Test case dạng spec cho một issue (mô phỏng QA Designer). */
export function testSpec(i: Issue): TestCaseView[] {
  const f = i.title.replace(/^Bug:\s*/, '')
  const cases: TestCaseView[] = [
    { caseId: 'TC-01', acIds: ['AC-01'], title: `Happy path: ${f}`, technique: 'happy', steps: ['Mở màn hình', 'Nhập dữ liệu hợp lệ (thu nhập 25.000.000)', 'Bấm Tính'], expected: 'Hiện kết quả đúng như bảng tính mẫu', priority: 'p0' },
    { caseId: 'TC-02', acIds: ['AC-01'], title: 'Happy path nhiều dữ liệu', technique: 'happy', steps: ['Nhập 12 tháng dữ liệu', 'Bấm Tính'], expected: 'Tổng khớp, không chậm quá 1 giây', priority: 'p1' },
    { caseId: 'TC-03', acIds: ['AC-02'], title: 'Biên dưới: giá trị 0', technique: 'boundary', steps: ['Nhập 0', 'Bấm Tính'], expected: 'Kết quả 0, không báo lỗi', priority: 'p0' },
    { caseId: 'TC-04', acIds: ['AC-02'], title: 'Biên trên: giá trị tối đa', technique: 'boundary', steps: ['Nhập 999.999.999', 'Bấm Tính'], expected: 'Không tràn số, hiện đủ chữ số', priority: 'p1' },
    { caseId: 'TC-05', acIds: ['AC-03'], title: 'Nhập có dấu chấm phân cách nghìn', technique: 'edge', steps: ['Nhập 15.000.000', 'Bấm Tính'], expected: 'Hiểu là 15 triệu, tính đúng', priority: 'p1' },
    { caseId: 'TC-06', acIds: ['AC-03'], title: 'Đầu vào âm', technique: 'negative', steps: ['Nhập -1', 'Bấm Tính'], expected: 'Báo lỗi "Giá trị phải ≥ 0" dưới ô nhập', priority: 'p0' },
  ]
  if (i.type === 'bug') cases.push({ caseId: 'TC-07', acIds: ['AC-03'], title: `Hồi quy: ${f}`, technique: 'regression', steps: ['Làm lại đúng các bước trong bug'], expected: 'Không còn lỗi', priority: 'p0' })
  return cases
}

const esc = (s: string) => s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')

/** Ảnh chụp màn hình mô phỏng, khoanh đỏ chỗ được test. Trả về data URL SVG. */
export function screenshot(tc: TestCaseView, result: 'pass' | 'fail' | 'blocked', p: ProjectConfig, i: Issue): string {
  const input = tc.steps.find((s) => /Nhập/.test(s))?.replace(/^Nhập\s*/, '').replace(/\s*\(.*\)$/, '') ?? '25.000.000'
  const err = result !== 'pass'
  const negative = tc.technique === 'negative'
  const out = err ? 'Giá trị không hợp lệ' : negative ? 'Giá trị phải ≥ 0' : tc.technique === 'boundary' && input === '0' ? 'Thuế phải nộp: 0 ₫' : 'Thuế phải nộp: 1.250.000 ₫'
  const outColor = err || negative ? '#cf222e' : '#1a7f37'
  // vùng khoanh: ô nhập + kết quả
  const box = negative || tc.technique === 'edge' ? { x: 40, y: 150, w: 560, h: 104 } : { x: 40, y: 214, w: 560, h: 44 }
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" width="640" height="340" viewBox="0 0 640 340" font-family="Arial, sans-serif">
<rect width="640" height="340" fill="#ffffff"/>
<rect width="640" height="34" fill="#eef0f3"/>
<circle cx="18" cy="17" r="5" fill="#ff5f57"/><circle cx="34" cy="17" r="5" fill="#febc2e"/><circle cx="50" cy="17" r="5" fill="#28c840"/>
<rect x="70" y="8" width="520" height="18" rx="9" fill="#fff"/>
<text x="82" y="21" font-size="11" fill="#555">localhost:${p.preview.port}/${esc(i.branch ?? 'main')}</text>
<text x="40" y="72" font-size="18" font-weight="bold" fill="#191919">${esc(i.title.replace(/^Bug:\s*/, '').slice(0, 52))}</text>
<text x="40" y="104" font-size="12" fill="#666">${esc(p.name)} · #${i.number}</text>
<text x="48" y="170" font-size="13" fill="#333">Thu nhập (₫)</text>
<rect x="48" y="178" width="330" height="32" rx="6" fill="#fff" stroke="${negative || err ? '#cf222e' : '#c9ccd1'}"/>
<text x="58" y="199" font-size="14" fill="#191919">${esc(input)}</text>
<rect x="392" y="178" width="90" height="32" rx="6" fill="#2563eb"/><text x="420" y="199" font-size="13" fill="#fff">Tính</text>
<text x="48" y="242" font-size="15" font-weight="bold" fill="${outColor}">${esc(out)}</text>
<rect x="${box.x}" y="${box.y}" width="${box.w}" height="${box.h}" rx="8" fill="none" stroke="#e11d48" stroke-width="3" stroke-dasharray="${err ? '0' : '8 5'}"/>
<rect x="${box.x + box.w - 84}" y="${box.y - 12}" width="84" height="22" rx="4" fill="#e11d48"/>
<text x="${box.x + box.w - 76}" y="${box.y + 4}" font-size="12" font-weight="bold" fill="#fff">${tc.caseId} ${result.toUpperCase()}</text>
<text x="40" y="300" font-size="11" fill="#888">${esc(tc.title.slice(0, 80))} · QA Runner chụp tự động</text>
</svg>`
  return `data:image/svg+xml;charset=utf-8,${encodeURIComponent(svg)}`
}

/** Kết quả chạy từ spec (mô phỏng QA Runner). failCase: case bị fail, nếu có. */
export function runCases(i: Issue, p: ProjectConfig, failCase?: string): TestExecutionView[] {
  return testSpec(i).map((tc) => {
    const result = tc.caseId === failCase ? ('fail' as const) : ('pass' as const)
    return {
      caseId: tc.caseId,
      title: tc.title,
      steps: tc.steps,
      result,
      expected: tc.expected,
      actual: result === 'pass' ? 'Đúng như mong đợi' : 'Báo "Giá trị không hợp lệ", không tính',
      evidence: result === 'pass' ? 'Ảnh chụp đã khoanh vùng kết quả' : 'Ảnh chụp đã khoanh ô nhập và thông báo lỗi',
      screenshots: [screenshot(tc, result, p, i)],
    }
  })
}
