import type { ChangedFile, Issue, ProjectConfig, ReviewPacket, RunState } from '../types'

/** Sinh nội dung duyệt mẫu cho từng cổng, cùng hình dạng với contract của engine. */

const ascii = (s: string) =>
  s.normalize('NFD').replace(/[̀-ͯ]/g, '').replace(/đ/g, 'd').replace(/Đ/g, 'D')

function names(i: Issue) {
  const words = ascii(i.title.replace(/^Bug:\s*/, '')).toLowerCase().replace(/[^a-z0-9 ]/g, ' ').split(/\s+/).filter((w) => w.length > 2)
  const base = words.slice(0, 2).join('_') || `feature_${i.number}`
  const pascal = base.split('_').map((w) => w[0].toUpperCase() + w.slice(1)).join('')
  return { base, pascal }
}

const isPython = (p: ProjectConfig) => /uvicorn|python|pip/.test(`${p.preview.install ?? ''} ${p.preview.command}`)

function plannedFiles(i: Issue, p: ProjectConfig): ChangedFile[] {
  const { base, pascal } = names(i)
  if (isPython(p)) {
    if (i.type === 'bug')
      return [
        { path: `app/services/${base}.py`, change: 'modify', reason: `Sửa lỗi: ${i.description ?? i.title}` },
        { path: `tests/test_${base}_regression.py`, change: 'add', reason: 'Test hồi quy tái hiện đúng bug, phải đỏ trước khi sửa' },
      ]
    return [
      { path: `app/services/${base}.py`, change: 'add', reason: `Logic chính: ${i.title}` },
      { path: 'app/api/routes.py', change: 'modify', reason: 'Thêm endpoint gọi service mới' },
      { path: 'app/schemas.py', change: 'modify', reason: 'Thêm schema request/response, validate đầu vào' },
      { path: `tests/test_${base}.py`, change: 'add', reason: 'Test cho từng AC, viết trước code' },
    ]
  }
  if (i.type === 'bug')
    return [
      { path: `src/features/${base}/${pascal}.tsx`, change: 'modify', reason: `Sửa lỗi: ${i.description ?? i.title}` },
      { path: `src/features/${base}/${pascal}.regression.test.tsx`, change: 'add', reason: 'Test hồi quy tái hiện đúng bug' },
    ]
  return [
    { path: `src/features/${base}/${pascal}.tsx`, change: 'add', reason: `Màn hình: ${i.title}` },
    { path: `src/api/${base}.ts`, change: 'add', reason: 'Gọi API, kiểu dữ liệu' },
    { path: 'src/routes.tsx', change: 'modify', reason: 'Thêm route tới màn hình mới' },
    { path: `src/features/${base}/${pascal}.test.tsx`, change: 'add', reason: 'Test cho từng AC, viết trước code' },
  ]
}

function diffFor(f: ChangedFile, i: Issue, p: ProjectConfig): ChangedFile {
  const { base, pascal } = names(i)
  const py = isPython(p)
  let diff: string
  if (f.path.includes('test')) {
    diff = py
      ? `@@ -0,0 +1,18 @@
+import pytest
+from app.services.${base} import ${base}
+
+# AC-01 happy path
+def test_${base}_happy():
+    assert ${base}(valid_input()).ok
+
+# AC-02 biên: giá trị 0 và giá trị tối đa
+@pytest.mark.parametrize("value", [0, MAX_VALUE])
+def test_${base}_boundary(value):
+    assert ${base}(make_input(value)).ok
+
+# AC-03 lỗi đầu vào: số âm trả 422
+def test_${base}_negative(client):
+    r = client.post("/api/${base}", json={"value": -1})
+    assert r.status_code == 422`
      : `@@ -0,0 +1,16 @@
+import { render, screen } from '@testing-library/react'
+import { ${pascal} } from './${pascal}'
+
+// AC-01 happy path
+test('hiển thị dữ liệu đúng', async () => {
+  render(<${pascal} />)
+  expect(await screen.findByRole('table')).toBeInTheDocument()
+})
+
+// AC-03 lỗi: API trả lỗi thì báo người dùng
+test('báo lỗi khi API lỗi', async () => {
+  mockApiError()
+  render(<${pascal} />)
+  expect(await screen.findByText(/không tải được/i)).toBeInTheDocument()
+})`
  } else if (f.path.endsWith('routes.py')) {
    diff = `@@ -42,6 +42,14 @@ router = APIRouter(prefix="/api")
+from app.services.${base} import ${base}
+from app.schemas import ${pascal}In, ${pascal}Out
+
+@router.post("/${base}", response_model=${pascal}Out)
+def post_${base}(body: ${pascal}In, user=Depends(current_user)):
+    return ${base}(body, user)`
  } else if (f.path.endsWith('schemas.py')) {
    diff = `@@ -88,3 +88,12 @@ class BaseSchema(BaseModel):
+class ${pascal}In(BaseSchema):
+    value: Decimal = Field(ge=0)
+
+class ${pascal}Out(BaseSchema):
+    ok: bool
+    result: Decimal`
  } else if (f.path.endsWith('routes.tsx')) {
    diff = `@@ -12,6 +12,7 @@ export const routes = [
   { path: '/', element: <Home /> },
+  { path: '/${base.replace(/_/g, '-')}', element: <${pascal} /> },
 ]`
  } else if (py) {
    diff = f.change === 'add'
      ? `@@ -0,0 +1,22 @@
+"""${ascii(i.title)}"""
+from decimal import Decimal, ROUND_HALF_UP
+
+def ${base}(data, user=None):
+    if data.value < 0:
+        raise ValueError("value phải >= 0")
+    result = compute(data)
+    return Result(ok=True, result=result.quantize(Decimal("1"), ROUND_HALF_UP))`
      : `@@ -31,7 +31,9 @@ def ${base}(data, user=None):
-    result = float(data.value) * RATE
+    # Dùng Decimal thay float để không lệch 1 đồng khi làm tròn
+    result = Decimal(data.value) * RATE
+    result = result.quantize(Decimal("1"), ROUND_HALF_UP)`
  } else {
    diff = f.change === 'add'
      ? `@@ -0,0 +1,20 @@
+export function ${pascal}() {
+  const { data, error } = use${pascal}()
+  if (error) return <p role="alert">Không tải được dữ liệu</p>
+  return (
+    <table>
+      {data?.map((row) => <Row key={row.id} row={row} />)}
+    </table>
+  )
+}`
      : `@@ -18,5 +18,6 @@ export function ${pascal}() {
-  const value = Number(input)
+  // Chấp nhận dấu chấm phân cách nghìn: 15.000.000
+  const value = Number(input.replace(/\\./g, ''))`
  }
  const additions = diff.split('\n').filter((l) => l.startsWith('+')).length
  const deletions = diff.split('\n').filter((l) => l.startsWith('-')).length
  return { ...f, diff, additions, deletions }
}

const CRITERIA: [string, number][] = [
  ['REV-DSG-01', 15], ['REV-TYP-02', 10], ['REV-FNC-03', 20], ['REV-BVA-04', 15], ['REV-DB-05', 15], ['REV-TST-06', 20], ['REV-DOC-07', 5],
]

export function buildReview(nodeId: string, i: Issue, p: ProjectConfig, run: RunState): ReviewPacket | undefined {
  const planned = plannedFiles(i, p)
  const web = p.webBase
  const pr = i.prNumber ? { number: i.prNumber, url: web ? `${web}/pull/${i.prNumber}` : undefined, branch: i.branch ?? '' } : undefined
  const tests = planned.filter((f) => f.path.includes('test')).map((f) => f.path)

  switch (nodeId) {
    case 'g_solution_review': {
      const fb = run.logs.filter((l) => l.nodeId === '_feedback').slice(-1)[0]
      return {
        gate: nodeId,
        ask: 'Xem hướng xử lý và danh sách file sẽ đổi. Duyệt thì agent mới viết test và code.',
        solution: {
          approach:
            i.type === 'bug'
              ? `Viết test hồi quy tái hiện lỗi "${i.title.replace(/^Bug:\s*/, '')}", sau đó sửa đúng chỗ gây lỗi, không đổi hành vi khác.`
              : `Thêm service mới cho "${i.title}", gọi qua một endpoint, validate đầu vào bằng schema. Không đổi bảng DB hiện có.${fb ? ` Đã điều chỉnh theo góp ý: "${fb.text}".` : ''}`,
          impact: 'low',
          impactReasons: [`${planned.length} file, không đổi schema DB`, 'Không đổi API công khai đang dùng', 'Không đụng code dùng chung'],
          openQuestions: i.type === 'bug' ? [] : ['Có cần phân quyền riêng cho endpoint này không?'],
        },
        files: planned,
        checklist: ['Hướng xử lý có đúng yêu cầu của issue không', 'Có file nào không nên đụng tới không', 'Trả lời câu hỏi mở (nếu có) trong ô góp ý'],
      }
    }
    case 'g2_dev_accept': {
      const files = planned.map((f) => diffFor(f, i, p))
      return {
        gate: nodeId,
        ask: 'Agent đã code xong và mở MR. Xem các file đã đổi, test đã pass, rồi duyệt để chuyển sang AI review.',
        files,
        implementation: {
          summary: `Đã làm "${i.title}" theo hướng đã duyệt ở H4.`,
          testCommand: isPython(p) ? 'pytest -q' : 'npm test',
          testPassed: true,
          testsAdded: tests,
          acEvidence: [
            { ac: 'AC-01', evidence: `${tests[0] ?? 'tests'} · happy path` },
            { ac: 'AC-02', evidence: `${tests[0] ?? 'tests'} · biên` },
            { ac: 'AC-03', evidence: `${tests[0] ?? 'tests'} · đầu vào lỗi` },
          ],
          commits: ['a1b2c3d test: viết test trước', 'e4f5a6b feat: ' + ascii(i.title).slice(0, 48)],
        },
        pullRequest: pr,
        checklist: ['Code đọc có hiểu không, đặt tên rõ không', 'Có chỗ nào agent làm thừa so với hướng đã duyệt', 'Chạy thử project ở dưới nếu muốn bấm tay'],
      }
    }
    case 'g3_peer_review': {
      const files = planned.map((f) => diffFor(f, i, p))
      const scores = Object.fromEntries(CRITERIA.map(([k, max]) => [k, k === 'REV-DOC-07' ? max - 2 : k === 'REV-BVA-04' ? max - 3 : k === 'REV-TST-06' ? max - 3 : max]))
      const score = Object.values(scores).reduce((a, b) => a + b, 0)
      return {
        gate: nodeId,
        ask: 'Review Agent đã chấm đạt. Bạn xem diff và các góp ý nhỏ còn lại, duyệt thì MR được merge.',
        files,
        aiReview: {
          status: 'PASSED',
          score,
          scores,
          summary: 'Đạt: logic đúng AC, test phủ happy, biên và lỗi. Còn 2 góp ý nhỏ không chặn merge.',
          findings: [
            { criterionId: 'REV-BVA-04', severity: 'nit', file: files[0].path, line: 6, problem: 'Chưa test giá trị ngay trên ngưỡng tối đa', fix: 'Thêm case MAX_VALUE + 1' },
            { criterionId: 'REV-DOC-07', severity: 'nit', file: files[0].path, line: 1, problem: 'Docstring chưa nêu đơn vị tiền', fix: 'Ghi rõ đơn vị VND' },
          ],
        },
        pullRequest: pr,
        checklist: ['Đọc diff, nhất là phần logic chính', 'Góp ý nhỏ có cần sửa trước khi merge không', 'Duyệt là merge vào ' + p.defaultBranch],
      }
    }
    case 'g4_test_signoff': {
      const fail = i.bugRound === 0 && i.number % 3 === 0
      const executions = [
        { caseId: 'TC-01', title: 'Happy path với dữ liệu hợp lệ', result: 'pass' as const, expected: 'Trả kết quả đúng', actual: 'Đúng', evidence: 'HTTP 200, kết quả khớp bảng tính mẫu' },
        { caseId: 'TC-02', title: 'Biên: giá trị 0', result: 'pass' as const, expected: 'Kết quả 0, không lỗi', actual: 'Đúng', evidence: 'HTTP 200, result=0' },
        { caseId: 'TC-03', title: 'Biên: giá trị tối đa', result: 'pass' as const, expected: 'Không tràn số', actual: 'Đúng', evidence: 'HTTP 200' },
        fail
          ? { caseId: 'TC-04', title: 'Nhập có dấu chấm phân cách nghìn', result: 'fail' as const, expected: 'Chấp nhận 15.000.000', actual: 'Báo không hợp lệ', evidence: 'Ảnh chụp form, log 422' }
          : { caseId: 'TC-04', title: 'Đầu vào âm trả lỗi rõ ràng', result: 'pass' as const, expected: 'HTTP 422 kèm thông báo', actual: 'Đúng', evidence: 'HTTP 422 "value phải >= 0"' },
      ]
      return {
        gate: nodeId,
        ask: fail ? 'QA Runner thấy 1 case fail. Xem lại bằng mắt, xác nhận là bug thì agent tự tạo issue bug.' : 'QA Runner chạy hết case, đều pass. Bạn xác nhận để đóng issue.',
        testRun: { verdict: fail ? 'fail' : 'pass', executions },
        pullRequest: pr,
        checklist: ['Mở bản chạy thử ở dưới, bấm thử 1 lần luồng chính', 'Case fail có đúng là bug không (hay do dữ liệu test)'],
      }
    }
    case 'escalate':
      return {
        gate: nodeId,
        ask: 'Task lặp quá số vòng cho phép. Quyết định cho agent làm tiếp hay dừng task.',
        loops: [`Review: ${i.reviewRound} vòng`, `Bug: ${i.bugRound} vòng`, ...run.steps.filter((s) => /Yêu cầu sửa|Request changes|đổi hướng/i.test(s.summary ?? '')).map((s) => s.summary!)],
        files: planned,
        checklist: ['Yêu cầu có mơ hồ khiến agent sửa mãi không', 'Có nên tách task nhỏ hơn không'],
      }
  }
  return undefined
}
