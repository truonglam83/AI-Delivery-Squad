import type { RunState, WorkflowDef } from '../api'

/**
 * Sơ đồ gọn của flow task: 6 chặng thay cho 31 bước. Mỗi chặng gom các bước của engine;
 * chỉ đánh dấu chỗ có thể dừng hỏi người (need: confirm). Chi tiết từng bước vẫn xem ở sơ đồ đầy đủ.
 */
const STAGES: { name: string; nodes: string[]; stop?: string }[] = [
  { name: 'Hướng xử lý', nodes: ['design_tests', 'dev_run', 'propose_solution', 'debate_solution', 'g_solution_review', 'analyze_root_cause'], stop: 'H4 · Lead' },
  { name: 'Viết test và code', nodes: ['design_regression', 'write_tests', 'implement', 'self_review'] },
  { name: 'Review và MR', nodes: ['review_security', 'review_tests', 'review_ai', 'open_pr', 'debate_code', 'g3_peer_review', 'merge'], stop: 'H6 · Reviewer' },
  { name: 'Test', nodes: ['tester_run', 'run_tests', 'verify_fixes', 'debate_test', 'g4_test_signoff', 'draft_bugs', 'log_bugs'], stop: 'H8 · Tester' },
  { name: 'Bằng chứng', nodes: ['export_report', 'build_evidence', 'g_evidence'], stop: 'Tester, khi thiếu' },
  { name: 'Done', nodes: ['close', 'done'] },
]

const stageOf = (node?: string) => STAGES.findIndex((s) => s.nodes.includes(node ?? ''))

export function StageBar({ def, run }: { def: WorkflowDef; run: RunState }) {
  const label = (id?: string) => def.nodes.find((n) => n.id === id)?.label ?? id ?? ''
  const done = run.status === 'done'
  // Chặng hiện tại: theo node đang chạy/chờ; H9 (escalate) và blocked thì lấy bước gần nhất trước đó
  let cur = stageOf(run.currentNode)
  if (cur < 0) cur = stageOf([...run.steps].reverse().find((s) => stageOf(s.nodeId) >= 0)?.nodeId)
  if (cur < 0) cur = 0
  const confirm = run.status === 'waiting' && !!run.confirm
  const special = run.currentNode === 'escalate' || run.currentNode === 'blocked'

  return (
    <ol className="stages">
      {STAGES.map((s, k) => {
        const state = done || k < cur ? 'done' : k === cur ? (confirm ? 'stop' : run.status === 'failed' ? 'fail' : 'now') : 'todo'
        const steps = run.steps.filter((x) => s.nodes.includes(x.nodeId))
        const human = steps.find((x) => x.summary && !x.summary.startsWith('Tự qua') && s.stop && x.nodeId.startsWith('g'))
        let note = ''
        if (state === 'done') note = human ? '✓ người chốt' : s.stop ? '✓ tự qua, không cần người' : '✓ xong'
        else if (state === 'stop') note = `need: confirm · ${label(run.currentNode)}`
        else if (state === 'now') note = special ? label(run.currentNode) : run.status === 'running' ? `● ${label(run.currentNode)}` : label(run.currentNode) || 'đang chờ'
        else if (state === 'fail') note = 'dừng'
        return (
          <li key={s.name} className={`stage ${state}`}>
            <div className="stage-name">
              <span className="stage-n">{state === 'done' ? '✓' : k + 1}</span> {s.name}
            </div>
            <div className="stage-note small">{note || 'chưa tới'}</div>
            {s.stop && <div className="stage-stop small">có thể dừng: {s.stop}</div>}
          </li>
        )
      })}
    </ol>
  )
}
