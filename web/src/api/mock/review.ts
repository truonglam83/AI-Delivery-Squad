import type { ChangedFile, Issue, ProjectConfig, ReviewPacket, RunState } from '../types'
import { runCases, testSpec } from './testing'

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

const CHECKLIST: [string, string][] = [
  ['REV-DSG-01', 'Thiết kế đúng hướng đã duyệt ở H4'],
  ['REV-TYP-02', 'Kiểu dữ liệu, validate đầu vào'],
  ['REV-FNC-03', 'Đúng chức năng theo từng AC'],
  ['REV-BVA-04', 'Xử lý giá trị biên'],
  ['REV-DB-05', 'Truy vấn, migration an toàn'],
  ['REV-TST-06', 'Có test cho mọi AC, test pass'],
  ['REV-DOC-07', 'Comment, docstring đủ hiểu'],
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
        ask: 'Solution Agent đề xuất hướng xử lý và các file sẽ đổi. Bấm Check để agent kiểm tra và viết nhận xét, đọc xong thì Submit.',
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
        testSpec: testSpec(i),
        checklist: ['Hướng xử lý có đúng yêu cầu của issue không', 'Có file nào không nên đụng tới không', 'Trả lời câu hỏi mở (nếu có) trong ô góp ý'],
      }
    }
    case 'g2_dev_accept': {
      return {
        gate: nodeId,
        ask: 'Dev Agent đã code xong và mở MR. Xem thay đổi trên MR, bấm Check để agent kiểm tra và viết nhận xét, đọc xong thì Submit.',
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
      const files = planned
      return {
        gate: nodeId,
        ask: 'Review Agent đã đạt hết checklist, không có lỗi chặn. Xem MR, bấm Check để agent tổng hợp nhận xét, Submit Approve thì MR được merge.',
        aiReview: {
          status: 'PASSED',
          checklist: CHECKLIST.map(([id, label]) => ({ id, label, pass: true })),
          blockers: [],
          suggestions: [
            { criterionId: 'REV-BVA-04', severity: 'nit', file: files[0].path, line: 6, problem: 'Chưa test giá trị ngay trên ngưỡng tối đa', fix: 'Thêm case MAX_VALUE + 1' },
            { criterionId: 'REV-DOC-07', severity: 'nit', file: files[0].path, line: 1, problem: 'Docstring chưa nêu đơn vị tiền', fix: 'Ghi rõ đơn vị VND' },
          ],
          summary: 'Đạt: logic đúng AC, test phủ happy, biên và lỗi. Còn 2 gợi ý nhỏ không chặn merge.',
        },
        pullRequest: pr,
        checklist: ['Đọc diff, nhất là phần logic chính', 'Góp ý nhỏ có cần sửa trước khi merge không', 'Duyệt là merge vào ' + p.defaultBranch],
      }
    }
    case 'tester_run':
      return {
        gate: nodeId,
        ask: 'QA Designer đã viết test case dạng spec. Xem trước các case, đủ rồi thì bấm Run QA Runner để chạy và chụp màn hình.',
        testSpec: testSpec(i),
        pullRequest: pr,
        checklist: [],
      }
    case 'g4_test_signoff': {
      const fail = i.bugRound === 0 && i.number % 3 === 0
      const executions = runCases(i, p, fail ? 'TC-05' : undefined)
      return {
        gate: nodeId,
        ask: fail ? 'QA Runner thấy 1 case fail. Bấm Check để agent đối chiếu bằng chứng; Change request thì agent tự log bug.' : 'QA Runner chạy hết case, đều pass. Bấm Check để agent đối chiếu bằng chứng rồi Submit.',
        testRun: { verdict: fail ? 'fail' : 'pass', executions },
        pullRequest: pr,
        checklist: ['Mở bản chạy thử ở dưới, bấm thử 1 lần luồng chính', 'Case fail có đúng là bug không (hay do dữ liệu test)'],
      }
    }
    case 'escalate':
      return {
        gate: nodeId,
        ask: 'Task đã vượt giới hạn vòng sửa. Bấm Check để agent đề xuất tiếp tục (Approve) hay dừng (Reject).',
        loops: [`Review: ${i.reviewRound} vòng`, `Bug: ${i.bugRound} vòng`, ...run.steps.filter((s) => /Yêu cầu sửa|Request changes|đổi hướng/i.test(s.summary ?? '')).map((s) => s.summary!)],
        files: planned,
        checklist: ['Yêu cầu có mơ hồ khiến agent sửa mãi không', 'Có nên tách task nhỏ hơn không'],
      }
  }
  return undefined
}

/** Nhận xét Review Assistant viết khi người duyệt bấm Check. Dòng đầu là quyết định đề xuất. */
export function draftCheck(nodeId: string, i: Issue, run: RunState): string {
  // Format chung: "Kết quả: <Approve|Change request|Reject>" rồi "Nội dung:"
  const [result, ...rest] = rawDraft(nodeId, i, run).split('\n')
  while (rest.length && !rest[0].trim()) rest.shift()
  if (rest[0]) {
    rest[0] = rest[0].replace(/^Tóm tắt:\s*/, '')
    rest[0] = rest[0].charAt(0).toUpperCase() + rest[0].slice(1)
  }
  return [`Kết quả: ${result}`, '', 'Nội dung:', ...rest].join('\n')
}

function rawDraft(nodeId: string, i: Issue, run: RunState): string {
  const prior = run.steps.filter((x) => x.nodeId === nodeId).length
  const rv = run.review
  const files = rv?.files?.length ? rv.files : []
  const fileLines = files.map((f) => `- ${f.path} (${f.change === 'add' ? 'thêm' : f.change === 'modify' ? 'sửa' : 'xoá'}): ${f.reason ?? 'ok'}`)
  const hadFeedback = run.logs.some((l) => l.nodeId === '_feedback')

  if (nodeId === 'g_solution_review') {
    const change = i.number % 5 === 3 && !hadFeedback
    if (change)
      return [
        'Change request',
        '',
        'Tóm tắt: hướng xử lý chưa đủ để code. Cần làm rõ trước khi viết test.',
        '',
        'Vấn đề:',
        `1. Chưa nói dữ liệu lấy từ đâu cho "${i.title}": tính lại mỗi lần hay đọc từ bảng tổng hợp.`,
        '2. Chưa có phân quyền: nhân viên thường không được xem số liệu của phòng khác.',
        '3. Thiếu test biên cho tháng không có dữ liệu.',
        '',
        'Yêu cầu đổi hướng:',
        '- Đọc từ bảng tổng hợp theo tháng, không tính lại khi mở trang.',
        '- Thêm kiểm tra quyền ở service, không chỉ ở giao diện.',
        '- Bổ sung AC cho tháng rỗng.',
        '',
        'File đề xuất:',
        ...fileLines,
      ].join('\n')
    return [
      'Approve',
      '',
      `Tóm tắt: hướng xử lý "${rv?.solution?.approach ?? ''}" khớp yêu cầu của issue #${i.number}.`,
      '',
      'Đã kiểm tra:',
      `- Phạm vi: ${files.length} file, không đổi schema DB, không đụng code dùng chung.`,
      '- Mỗi AC có test tương ứng sẽ được viết trước.',
      '- Rủi ro thấp, không ảnh hưởng tính năng khác.',
      ...(rv?.solution?.openQuestions.length ? ['', 'Trả lời câu hỏi mở:', ...rv.solution.openQuestions.map((q) => `- ${q} → Có, dùng quyền hiện có của module.`)] : []),
      '',
      'File sẽ đổi:',
      ...fileLines,
    ].join('\n')
  }

  if (nodeId === 'g2_dev_accept') {
    const impl = rv?.implementation
    if (prior === 0 && i.number % 2 === 0)
      return [
        'Change request',
        '',
        `Tóm tắt: code chạy được nhưng chưa khớp hướng đã duyệt ở H4, cần Dev Agent sửa trước khi AI review.`,
        '',
        `Vấn đề trên MR #${i.prNumber}:`,
        '1. Service gọi thẳng DB trong vòng lặp, mỗi dòng một truy vấn (N+1). Hướng H4 là đọc một lần.',
        '2. Endpoint chưa kiểm tra quyền, chỉ ẩn nút ở giao diện.',
        '3. Thiếu test cho trường hợp danh sách rỗng (AC-02).',
        '',
        'Cần sửa:',
        '- Gom truy vấn thành một lần đọc theo danh sách id.',
        '- Kiểm tra quyền trong service, trả 403 khi không đủ quyền.',
        '- Thêm test danh sách rỗng, chạy lại toàn bộ test.',
      ].join('\n')
    return [
      'Approve',
      '',
      'Tóm tắt: code đúng hướng đã duyệt ở H4, test pass, sẵn sàng cho Review Agent.',
      '',
      `Đã đọc diff trên MR #${i.prNumber}:`,
      '- Logic chính nằm ở service, endpoint chỉ gọi service.',
      '- Validate đầu vào bằng schema, số âm trả 422.',
      '- Không đụng file ngoài hướng đã duyệt ở H4.',
      '',
      `Test: ${impl?.testCommand ?? ''} → ${impl?.testPassed ? 'pass' : 'fail'}`,
      ...(impl?.acEvidence ?? []).map((a) => `- ${a.ac}: ${a.evidence}`),
      '',
      'Lưu ý (không chặn):',
      '- Tên hàm còn dài, có thể rút gọn ở lần sau.',
    ].join('\n')
  }

  if (nodeId === 'g3_peer_review') {
    const ai = rv?.aiReview
    if (prior === 0 && i.number % 4 === 0)
      return [
        'Change request',
        '',
        'Tóm tắt: Review Agent đạt nhưng đọc lại nghiệp vụ thấy một lỗi chặn merge.',
        '',
        'Lỗi chặn:',
        `1. ${i.title.replace(/^Bug:\s*/, '')}: thông báo lỗi trả về tiếng Anh, khác chuẩn tiếng Việt của dự án.`,
        '2. Hằng số giới hạn đang viết cứng trong code, cần đưa vào cấu hình.',
        '',
        'Cần sửa trước khi merge:',
        '- Đổi thông báo lỗi sang tiếng Việt theo file messages.',
        '- Đọc giới hạn từ cấu hình, thêm test cho giá trị cấu hình.',
      ].join('\n')
    return [
      'Approve',
      '',
      `Tóm tắt: Review Agent ${ai?.status === 'PASSED' ? 'đạt' : 'chưa đạt'} ${ai?.checklist.filter((c) => c.pass).length ?? 0}/${ai?.checklist.length ?? 0} mục, ${ai?.blockers.length ?? 0} lỗi chặn. Đọc lại diff không thấy vấn đề.`,
      '',
      'Gợi ý chưa sửa (không chặn merge):',
      ...(ai?.suggestions ?? []).map((f) => `- ${f.file}${f.line ? `:${f.line}` : ''}: ${f.problem} → ${f.fix}`),
    ].join('\n')
  }

  if (nodeId === 'g4_test_signoff') {
    const ex = rv?.testRun?.executions ?? []
    const failed = ex.filter((e) => e.result !== 'pass')
    if (failed.length)
      return [
        'Change request',
        '',
        `Tóm tắt: ${failed.length}/${ex.length} case fail, bằng chứng rõ, cần log bug.`,
        '',
        ...failed.flatMap((e) => [`Bug: ${e.title}`, `- Mong đợi: ${e.expected}`, `- Thực tế: ${e.actual}`, `- Bằng chứng: ${e.evidence}`]),
        '',
        'Case pass:',
        ...ex.filter((e) => e.result === 'pass').map((e) => `- ${e.caseId} ${e.title}`),
      ].join('\n')
    return ['Approve', '', `Tóm tắt: ${ex.length}/${ex.length} case pass, mỗi case có bằng chứng.`, '', ...ex.map((e) => `- ${e.caseId} ${e.title}: ${e.evidence}`)].join('\n')
  }

  if (nodeId === 'escalate')
    return [
      'Approve',
      '',
      'Tóm tắt: các vòng sửa xoay quanh cùng một lỗi nhỏ, hướng xử lý vẫn đúng. Cho agent sửa tiếp một vòng.',
      '',
      ...(rv?.loops ?? []).map((l) => `- ${l}`),
      '',
      'Nếu vòng tới vẫn lỗi thì nên Reject và tách task.',
    ].join('\n')
  return 'Approve'
}
