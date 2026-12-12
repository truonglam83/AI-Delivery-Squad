import type { Issue, ProjectConfig, TestExecutionView } from '../api'

/** Đổi ảnh (data URL SVG hoặc URL) sang PNG base64 để nhúng vào Excel. */
async function toPng(src: string, w = 640, h = 340): Promise<string> {
  const img = new Image()
  img.crossOrigin = 'anonymous'
  img.src = src
  await img.decode()
  const c = document.createElement('canvas')
  c.width = w
  c.height = h
  c.getContext('2d')!.drawImage(img, 0, 0, w, h)
  return c.toDataURL('image/png')
}

/** File xlsx test case: mỗi dòng một case, cột Evidence nhúng ảnh đã khoanh chỗ test. */
export async function downloadTestXlsx(issue: Issue, project: ProjectConfig, rows: TestExecutionView[], meta: { tester?: string; acIds?: Record<string, string[]>; technique?: Record<string, string>; priority?: Record<string, string> }) {
  const { default: ExcelJS } = await import('exceljs')
  const wb = new ExcelJS.Workbook()
  wb.creator = 'AI Delivery Squad · QA Runner'
  const ws = wb.addWorksheet('Test case', { views: [{ state: 'frozen', ySplit: 5 }] })
  ws.mergeCells('A1:M1')
  ws.getCell('A1').value = `Test case #${issue.number}: ${issue.title}`
  ws.getCell('A1').font = { bold: true, size: 14 }
  ws.getCell('A2').value = `Repo ${project.repo} · branch ${issue.branch ?? project.defaultBranch} · tester ${meta.tester ?? issue.tester} · ${new Date().toLocaleString('vi-VN')}`
  const pass = rows.filter((r) => r.result === 'pass').length
  ws.getCell('A3').value = `Kết quả: ${pass}/${rows.length} pass`
  ws.getCell('A3').font = { bold: true, color: { argb: pass === rows.length ? 'FF1A7F37' : 'FFCF222E' } }

  // Cột theo TestReport của engine (agent W4 Test Report)
  const head = ['ID', 'AC', 'Tiêu đề', 'Kỹ thuật', 'Ưu tiên', 'Điều kiện', 'Các bước', 'Mong đợi', 'Thực tế', 'Kết quả', 'Bug', 'Log', 'Evidence']
  const hr = ws.getRow(5)
  hr.values = head
  hr.font = { bold: true, color: { argb: 'FFFFFFFF' } }
  hr.eachCell((c) => {
    c.fill = { type: 'pattern', pattern: 'solid', fgColor: { argb: 'FF2563EB' } }
    c.alignment = { vertical: 'middle' }
  })
  ws.columns = [8, 9, 30, 11, 8, 18, 34, 28, 28, 9, 10, 24, 50].map((width) => ({ width }))

  for (const [k, r] of rows.entries()) {
    const row = ws.getRow(6 + k)
    row.values = [
      r.caseId,
      (meta.acIds?.[r.caseId] ?? []).join(', '),
      r.title,
      meta.technique?.[r.caseId] ?? '',
      meta.priority?.[r.caseId] ?? '',
      'Đã đăng nhập, mở bản chạy thử',
      (r.steps ?? []).map((s, j) => `${j + 1}. ${s}`).join('\n'),
      r.expected,
      r.actual,
      r.result.toUpperCase(),
      '',
      r.evidence,
      '',
    ]
    row.height = 140
    row.alignment = { vertical: 'top', wrapText: true }
    row.getCell(10).font = { bold: true, color: { argb: r.result === 'pass' ? 'FF1A7F37' : 'FFCF222E' } }
    const shot = r.screenshots?.[0]
    if (shot) {
      const id = wb.addImage({ base64: await toPng(shot), extension: 'png' })
      ws.addImage(id, { tl: { col: 12.05, row: 5 + k + 0.05 }, ext: { width: 340, height: 180 } })
    } else row.getCell(13).value = r.evidence
  }
  // Sheet Tổng hợp
  const sum = wb.addWorksheet('Tổng hợp')
  sum.columns = [{ header: 'AC', width: 10 }, { header: 'Số case', width: 10 }, { header: 'Pass', width: 8 }, { header: 'Fail', width: 8 }]
  sum.getRow(1).font = { bold: true }
  const byAc = new Map<string, [number, number]>()
  for (const r of rows) for (const ac of meta.acIds?.[r.caseId] ?? ['-']) {
    const v = byAc.get(ac) ?? [0, 0]
    v[r.result === 'pass' ? 0 : 1]++
    byAc.set(ac, v)
  }
  for (const [ac, [ok, bad]] of byAc) sum.addRow([ac, ok + bad, ok, bad])
  sum.addRow(['Tổng', rows.length, pass, rows.length - pass]).font = { bold: true }

  const buf = await wb.xlsx.writeBuffer()
  const a = document.createElement('a')
  a.href = URL.createObjectURL(new Blob([buf], { type: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet' }))
  a.download = `testcase-${project.id}-${issue.number}.xlsx`
  a.click()
  setTimeout(() => URL.revokeObjectURL(a.href), 5000)
}
