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

const memberName = (p: ProjectConfig, login?: string) => p.members.find((m) => m.login === login)?.name.replace(/\s*\(.*\)$/, '') ?? login ?? ''

export function buildReview(nodeId: string, i: Issue, p: ProjectConfig, run: RunState): ReviewPacket | undefined {
  const packet = buildPacket(nodeId, i, p, run)
  if (!packet) return packet
  const request = buildRequest(packet, i, p, run)
  const full = request ? { ...packet, request } : packet
  return { ...full, ...gitView(full, i, p, run) }
}

/** Nội dung đầy đủ đã được agent post lên git; workspace chỉ hiện tóm tắt + link. */
function gitView(rv: ReviewPacket, i: Issue, p: ProjectConfig, run: RunState): Pick<ReviewPacket, 'summary' | 'links'> {
  const web = p.webBase
  const issueC = (k: number) => (web ? `${web}/issues/${i.number}#issuecomment-${i.number * 1000 + k}` : undefined)
  const pr = rv.pullRequest
  const prC = (k: number) => (pr?.url ? `${pr.url}#issuecomment-${pr.number * 1000 + k}` : undefined)
  const files = pr?.url ? { label: `File đã đổi trên MR #${pr.number}`, url: `${pr.url}/files` } : undefined
  const round = run.logs.filter((l) => l.nodeId === '_feedback').length
  const first = (t?: string) => (t ?? '').split('\n').map((l) => l.trim()).filter((l) => l && !/^(dear|thanks|kết quả|nội dung|\(cc)/i.test(l) && !/^@?\w+$/.test(l))
  switch (rv.gate) {
    case 'g_solution_review': {
      const s = rv.solution
      return {
        summary: [
          `Hướng làm: ${s?.approach ?? ''}`,
          `Phạm vi: ${rv.files?.length ?? 0} file, ảnh hưởng ${s?.impact === 'high' ? 'cao' : 'thấp'}; ${rv.testSpec?.length ?? 0} test case.`,
          ...(s?.openQuestions.length ? [`Cần confirm: ${s.openQuestions.join(' ')}`] : []),
        ],
        links: [{ label: `Hướng xử lý trên issue #${i.number}`, url: issueC(1 + round) }],
      }
    }
    case 'dev_fix':
      return {
        summary: first(rv.feedback).slice(0, 3),
        links: [{ label: `Nhận xét của reviewer trên MR #${pr?.number}`, url: run.lastComment?.commentUrl ?? prC(10 + i.reviewRound) }, ...(files ? [files] : [])],
      }
    case 'g3_peer_review': {
      const a = rv.aiReview
      const im = rv.implementation
      return {
        summary: [
          a ? `Review Agent: ${a.status === 'PASSED' ? 'đạt' : 'không đạt'} ${a.checklist.filter((c) => c.pass).length}/${a.checklist.length} mục, ${a.blockers.length} lỗi chặn, ${a.suggestions.length} gợi ý.` : '',
          im ? `Test ${im.testPassed ? 'pass' : 'fail'}, thêm ${im.testsAdded.length} test, ${im.acEvidence.length} AC có bằng chứng.` : '',
        ].filter(Boolean),
        links: [{ label: `MR #${pr?.number} và review của agent`, url: prC(1) }, ...(files ? [files] : [])],
      }
    }
    case 'tester_run':
      return {
        summary: [`${rv.testSpec?.length ?? 0} test case dạng spec (${[...new Set((rv.testSpec ?? []).map((c) => c.technique))].join(', ')}).`],
        links: [{ label: `Test case trên issue #${i.number}`, url: issueC(20) }],
      }
    case 'g4_test_signoff': {
      const ex = rv.testRun?.executions ?? []
      const fail = ex.filter((e) => e.result !== 'pass')
      return {
        summary: [
          `${ex.length - fail.length}/${ex.length} case pass${fail.length ? `; fail: ${fail.map((e) => `${e.caseId} ${e.title}`).join(', ')}` : ''}.`,
          'Mỗi case có ảnh chụp khoanh chỗ test. Approve thì agent xuất file xlsx test case.',
        ],
        links: [{ label: `Báo cáo test trên issue #${i.number}`, url: issueC(30 + (i.bugRound ?? 0)) }],
      }
    }
    case 'escalate':
      return {
        summary: [`Đã lặp ${rv.loops?.length ?? 0} vòng mà chưa qua. ${first(rv.feedback)[0] ?? ''}`.trim()],
        links: [{ label: `Lịch sử trên issue #${i.number}`, url: issueC(40) }, ...(pr?.url ? [{ label: `MR #${pr.number}`, url: pr.url }] : [])],
      }
  }
  return {}
}

/** Lời nhắn dev gửi người duyệt khi tới cổng (agent soạn thay), văn phong email nội bộ. */
function buildRequest(rv: ReviewPacket, i: Issue, p: ProjectConfig, run: RunState): ReviewPacket['request'] {
  const from = i.assignee ?? ''
  const sign = ['', 'Thanks,', memberName(p, from)]
  if (rv.gate === 'g_solution_review') {
    const to = i.lead
    const sol = rv.solution
    const again = run.logs.some((l) => l.nodeId === '_feedback')
    return {
      from,
      text: [
        `Dear @${to},`,
        '',
        again
          ? `Mình đã cập nhật hướng xử lý cho task #${i.number} "${i.title}" theo góp ý lần trước. Nhờ review lại và confirm giúp mình:`
          : `Mình đã có hướng xử lý cho task #${i.number} "${i.title}". Nhờ review và confirm giúp mình các điểm sau trước khi agent viết test và code:`,
        '',
        `1. Hướng làm: ${sol?.approach ?? ''}`,
        `2. Phạm vi: ${rv.files?.length ?? 0} file (${(rv.files ?? []).map((f) => f.path.split('/').pop()).join(', ')}), không đổi schema DB, không đổi API đang dùng.`,
        `3. Test case: ${rv.testSpec?.length ?? 0} case gồm happy path, biên và lỗi đầu vào.`,
        ...(sol?.openQuestions.length ? [`4. Cần confirm: ${sol.openQuestions.join(' ')}`] : []),
        ...sign,
      ].join('\n'),
    }
  }
  if (rv.gate === 'g3_peer_review') {
    const round = i.reviewRound
    return {
      from,
      text: [
        `Dear @${i.reviewer},`,
        '',
        round
          ? `Mình đã sửa MR #${i.prNumber} theo nhận xét vòng trước và push lên cùng MR. Nhờ review lại giúp mình.`
          : `Mình đã xong task #${i.number} "${i.title}", MR #${i.prNumber} đã mở. Sub-agent đã tự check đạt hết checklist trước khi mở MR. Nhờ review giúp mình:`,
        '',
        '1. Logic chính nằm ở service, endpoint chỉ gọi service.',
        `2. Test: ${rv.implementation?.testCommand ?? 'test'} pass, mỗi AC đều có test chứng minh.`,
        `3. Không đụng file ngoài hướng đã được Lead ${i.lead ? '@' + i.lead + ' ' : ''}duyệt ở H4.`,
        ...sign,
      ].join('\n'),
    }
  }
  return undefined
}

function buildPacket(nodeId: string, i: Issue, p: ProjectConfig, run: RunState): ReviewPacket | undefined {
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
    case 'dev_fix': {
      const fb = run.logs.filter((l) => l.nodeId === '_feedback').slice(-1)[0]
      return {
        gate: nodeId,
        ask: `Reviewer ${i.reviewer} yêu cầu sửa (vòng ${i.reviewRound}/${p.loopLimit}). Bấm Run để Dev Agent sửa theo nhận xét, sub-agent check lại rồi cập nhật MR.`,
        feedback: run.lastComment?.gate === 'g3_peer_review' || run.lastComment?.gate === 'escalate' ? run.lastComment.text : (fb?.text ?? 'Reviewer yêu cầu sửa'),
        pullRequest: pr,
        checklist: [],
      }
    }
    case 'g3_peer_review': {
      const files = planned
      return {
        gate: nodeId,
        ask: `MR đã mở, bạn được add làm reviewer (người code: ${i.assignee}). Xem MR, bấm Check để agent review theo checklist, đọc rồi Submit: Approve thì merge, Change request thì ping ${i.assignee} sửa.`,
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
        aiReview: {
          status: 'PASSED',
          checklist: CHECKLIST.map(([id, label]) => ({ id, label, pass: true })),
          blockers: [],
          suggestions: [
            { criterionId: 'REV-BVA-04', severity: 'nit', file: files[0].path, line: 6, problem: 'Chưa test giá trị ngay trên ngưỡng tối đa', fix: 'Thêm case MAX_VALUE + 1' },
            { criterionId: 'REV-DOC-07', severity: 'nit', file: files[0].path, line: 1, problem: 'Docstring chưa nêu đơn vị tiền', fix: 'Ghi rõ đơn vị VND' },
          ],
          summary: 'Sub-agent check trước khi mở MR: đạt, logic đúng AC, test phủ happy, biên và lỗi. Còn 2 gợi ý nhỏ.',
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

/** Nhận xét Review Assistant viết khi người duyệt bấm Check.
 *  Format: "Kết quả: <Approve|Change request|Reject>", dòng trống, "Nội dung:", rồi lời nhắn
 *  gửi người cần làm tiếp (Dear @login), viết như email nội bộ, ký tên người duyệt. */
export function draftCheck(nodeId: string, i: Issue, run: RunState, p: ProjectConfig): string {
  const name = (login?: string) => p.members.find((m) => m.login === login)?.name.replace(/\s*\(.*\)$/, '') ?? login ?? ''
  const me = name(run.waitingFor)
  const at = (login?: string) => `@${login ?? ''}`
  const rv = run.review
  const prior = run.steps.filter((x) => x.nodeId === nodeId).length
  const task = `task #${i.number} "${i.title}"`
  const out = (result: string, to: string, body: string[], cc?: string) =>
    [`Kết quả: ${result}`, '', 'Nội dung:', `Dear ${to},`, ...(cc ? [`(cc ${cc})`] : []), '', ...body, '', 'Thanks,', me].join('\n')

  if (nodeId === 'g_solution_review') {
    const files = rv?.files ?? []
    if (i.number % 5 === 3 && !run.logs.some((l) => l.nodeId === '_feedback'))
      return out('Change request', at(i.assignee), [
        `Mình đã xem hướng xử lý cho ${task}. Hướng đi nhìn chung ổn nhưng còn vài chỗ chưa rõ, em nhờ agent đề xuất lại giúp mình nhé:`,
        '',
        '1. Dữ liệu lấy từ đâu: tính lại mỗi lần mở trang hay đọc từ bảng tổng hợp theo tháng? Mình nghiêng về đọc từ bảng tổng hợp cho nhẹ.',
        '2. Phân quyền: nhân viên thường không được xem số liệu phòng khác, cần chặn ở service chứ không chỉ ẩn trên giao diện.',
        '3. Test case chưa có trường hợp tháng không có dữ liệu, bổ sung thêm giúp mình.',
        '',
        'Cập nhật xong mình review lại liền.',
      ])
    return out('Approve', at(i.assignee), [
      `Mình đã xem hướng xử lý cho ${task}. Hướng làm ổn, em cứ triển khai theo đề xuất.`,
      '',
      'Mấy điểm mình đã check:',
      `- Phạm vi ${files.length} file, không đụng schema DB và code dùng chung, rủi ro thấp.`,
      `- Test case (${rv?.testSpec?.length ?? 0} case) đã có đủ happy path, biên và lỗi đầu vào.`,
      ...(rv?.solution?.openQuestions.length ? ['- Về câu hỏi phân quyền: dùng quyền hiện có của module, không cần tạo quyền mới.'] : []),
      '',
      'Agent sẽ viết test trước rồi mới code. Code xong và tự check đạt thì MR sẽ được mở, em để ý giúp mình.',
    ])
  }

  if (nodeId === 'g3_peer_review') {
    const impl = rv?.implementation
    const mr = `MR #${i.prNumber}`
    if (prior === 0 && i.number % 2 === 0)
      return out('Change request', at(i.assignee), [
        `Mình đã review ${mr} cho ${task}. Code chạy được nhưng còn mấy điểm cần sửa trước khi merge:`,
        '',
        '1. Service đang gọi DB trong vòng lặp, mỗi dòng một query (N+1). Em gom lại thành một lần đọc theo danh sách id giúp mình.',
        '2. Endpoint chưa check quyền, hiện chỉ ẩn nút trên UI. Cần check trong service và trả 403 khi không đủ quyền.',
        '3. Thiếu test cho trường hợp danh sách rỗng (AC-02).',
        '',
        'Em bấm Run để agent sửa theo các điểm trên, push lên cùng MR là được. Xong mình review lại.',
      ])
    if (prior === 0 && i.number % 4 === 1)
      return out('Change request', at(i.assignee), [
        `Mình đã review ${mr} cho ${task}. Logic đúng rồi, còn 2 điểm nhỏ nhưng cần sửa trước khi merge:`,
        '',
        '1. Thông báo lỗi đang trả tiếng Anh, em đổi sang tiếng Việt theo file messages của dự án.',
        '2. Giới hạn đang hard-code trong code, em đưa vào config và thêm test cho giá trị config.',
        '',
        'Em bấm Run để agent sửa nhé, xong mình check lại.',
      ])
    const ai = rv?.aiReview
    return out('Approve', at(i.assignee), [
      `Mình đã review ${mr} cho ${task}. Code đúng hướng đã chốt, test pass (${impl?.testCommand ?? 'test'}), mình approve và merge vào ${p.defaultBranch}.`,
      '',
      `${at(i.tester)} vào test giúp mình nhé, test case đã có sẵn trên task.`,
      ...(ai?.suggestions.length
        ? ['', 'Còn vài góp ý nhỏ, không chặn merge, em xử lý ở lần sau nếu tiện:', ...ai.suggestions.map((f) => `- ${f.file}${f.line ? `:${f.line}` : ''}: ${f.problem.charAt(0).toLowerCase() + f.problem.slice(1)}, ${f.fix.charAt(0).toLowerCase() + f.fix.slice(1)}.`)]
        : []),
    ], at(i.tester))
  }

  if (nodeId === 'g4_test_signoff') {
    const ex = rv?.testRun?.executions ?? []
    const failed = ex.filter((e) => e.result !== 'pass')
    if (failed.length)
      return out('Change request', at(i.assignee), [
        `Mình đã test ${task} trên ${p.defaultBranch}, ${ex.length - failed.length}/${ex.length} case pass, còn ${failed.length} case chưa đạt:`,
        '',
        ...failed.flatMap((e) => [`- Bug: ${e.title}`, `  Mong đợi: ${e.expected}. Thực tế: ${e.actual}.`]),
        '',
        'Ảnh chụp mình đã khoanh chỗ lỗi ở cột Evidence. Agent sẽ log bug, em fix giúp mình rồi mình test lại.',
      ])
    return out('Approve', at(i.assignee), [
      `Mình đã test xong ${task} trên ${p.defaultBranch}, ${ex.length}/${ex.length} case đều pass.`,
      '',
      'Ảnh chụp từng case nằm trong file xlsx test case, agent sẽ xuất và đính kèm vào task. Mình đóng task nhé.',
    ])
  }

  if (nodeId === 'escalate')
    return out('Approve', at(i.assignee), [
      `${task} đã sửa ${i.reviewRound} vòng review và ${i.bugRound} vòng bug. Mình xem thì các vòng đều xoay quanh cùng một lỗi nhỏ, hướng xử lý vẫn đúng.`,
      '',
      'Cho agent sửa thêm một vòng. Nếu vẫn chưa được thì mình sẽ tách task nhỏ hơn.',
    ])
  return out('Approve', at(i.assignee), ['Mình đã xem, ok.'])
}
