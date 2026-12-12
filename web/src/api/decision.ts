import type { GateDecision } from './types'

/** Mọi cổng duyệt đều dùng Check rồi Submit (assist: draft-gate-review trong workflows/*.yaml). */
export const CHECK_GATES = ['g_solution_review', 'g3_peer_review', 'g4_test_signoff', 'escalate']

/** Quyết định hợp lệ ở từng cổng: Reject chỉ có ở escalate (H9). */
export const ALLOWED: Record<string, GateDecision[]> = {
  escalate: ['approve', 'reject'],
}
export const allowedAt = (gate: string): GateDecision[] => ALLOWED[gate] ?? ['approve', 'change_request']

const KEYWORDS: [GateDecision, RegExp][] = [
  ['change_request', /^(change[s]?[\s_-]*request(ed)?|request(ed)?[\s_-]*change[s]?|yêu cầu sửa)\b/i],
  ['approve', /^(approve[d]?|duyệt)\b/i],
  ['reject', /^(reject(ed)?|dừng)\b/i],
]

/** Giống parse_decision của engine: đọc dòng đầu "Kết quả: ..." (chấp nhận cả dòng chỉ có từ khoá), bỏ ** # ở đầu, không phân biệt hoa thường. */
export function parseDecision(text: string): GateDecision | undefined {
  const first = (text.split('\n').find((l) => l.trim()) ?? '')
    .trim()
    .replace(/^[*#>\s_-]+/, '')
    .replace(/\*+/g, '')
    .replace(/^(kết quả|ket qua|result|quyết định|decision)\s*:\s*/i, '')
  return KEYWORDS.find(([, re]) => re.test(first))?.[0]
}

/** Dòng tóm tắt ngắn để ghi vào timeline. */
export function decisionSummary(text: string) {
  const lines = text.split('\n').map((l) => l.trim()).filter(Boolean).slice(1).filter((l) => !/^(nội dung|content)\s*:?$/i.test(l) && !/^(dear|hi|chào|gửi)\b/i.test(l) && !/^\(cc /i.test(l))
  return (lines[0] ?? '').replace(/^(tóm tắt|summary)\s*:\s*/i, '').slice(0, 140)
}
