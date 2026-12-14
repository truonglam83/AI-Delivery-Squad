import type { Member, ProjectConfig, ProjectRun, Status, IssueType } from '../types'

export const TEAM: Member[] = [
  { login: 'tom', name: 'Tom', roles: ['pm', 'lead'] },
  { login: 'giang', name: 'Giang (BA)', roles: ['ba'] },
  { login: 'an', name: 'An', roles: ['dev'] },
  { login: 'binh', name: 'Bình', roles: ['dev'] },
  { login: 'chi', name: 'Chi', roles: ['dev'] },
  { login: 'dung', name: 'Dũng', roles: ['tester'] },
  { login: 'em', name: 'Em', roles: ['tester'] },
]

/** Dữ liệu mẫu: dự án "Tính thuế TNCN" (từ samples/yeu_cau_tinh_thue.docx). Tên thành viên là giả. */
export const PROJECT: ProjectConfig = {
  id: 'tax-calculator',
  name: 'Tính thuế TNCN',
  repo: 'demo-org/tax-calculator',
  repoUrl: 'git@github.com:demo-org/tax-calculator.git',
  webBase: 'https://github.com/demo-org/tax-calculator',
  defaultBranch: 'main',
  loopLimit: 3,
  preview: { install: 'pip install -r requirements.txt', command: 'uvicorn app.main:app --reload --port 8000', port: 8000 },
  members: TEAM,
}

/**
 * Giai đoạn seed: trạng thái + vị trí trong workflow.
 *  - 'todo'          Todo, chờ dev bấm Run
 *  - 'dev_running'   In progress, Dev Agent đang chạy (mô phỏng sống khi mở trang)
 *  - 'g2'            In progress, chờ dev duyệt code
 *  - 'g3'            In review, chờ reviewer
 *  - 'ready'         Need test, chờ tester bấm Run
 *  - 'qa_running'    Testing, QA Runner đang chạy
 *  - 'g4'            Testing, chờ tester xác nhận
 *  - 'bug_wait'      In progress, tester đã log bug, chờ bug con Done
 *  - 'done'          Done
 */
export type SeedPhase = 'todo' | 'solution' | 'dev_running' | 'g2' | 'g3' | 'ready' | 'qa_running' | 'g4' | 'bug_wait' | 'evidence' | 'done'

export interface SeedIssue {
  number: number
  title: string
  type: IssueType
  phase: SeedPhase
  assignee: string
  reviewer: string
  tester: string
  points: number
  milestone: string
  /** số ngày trước khi tạo */
  createdDaysAgo: number
  /** số giờ kể từ lần đổi trạng thái cuối */
  statusHoursAgo: number
  parent?: number
  reviewRound?: number
  description: string
}

export const PHASE_STATUS: Record<SeedPhase, Status> = {
  todo: 'Todo',
  solution: 'In progress',
  dev_running: 'In progress',
  g2: 'In progress',
  g3: 'In review',
  ready: 'Need test',
  qa_running: 'Testing',
  g4: 'Testing',
  bug_wait: 'In progress',
  evidence: 'Testing',
  done: 'Done',
}

const M1 = 'Sprint 1 · Core tính thuế'
const M2 = 'Sprint 2 · Báo cáo & xuất file'

export const SEED_ISSUES: SeedIssue[] = [
  { number: 101, title: 'Model dữ liệu người nộp thuế và người phụ thuộc', type: 'task', phase: 'done', assignee: 'an', reviewer: 'binh', tester: 'dung', points: 3, milestone: M1, createdDaysAgo: 14, statusHoursAgo: 260, description: 'Bảng taxpayer, dependent; migration V1/U1.' },
  { number: 102, title: 'Tính giảm trừ gia cảnh theo số người phụ thuộc', type: 'task', phase: 'bug_wait', assignee: 'binh', reviewer: 'chi', tester: 'em', points: 3, milestone: M1, createdDaysAgo: 14, statusHoursAgo: 200, description: 'Giảm trừ bản thân 11tr, mỗi người phụ thuộc 4.4tr.' },
  { number: 103, title: 'Biểu thuế lũy tiến từng phần 7 bậc', type: 'task', phase: 'done', assignee: 'chi', reviewer: 'an', tester: 'dung', points: 5, milestone: M1, createdDaysAgo: 13, statusHoursAgo: 150, description: 'BVA tại các ngưỡng 5tr, 10tr, 18tr, 32tr, 52tr, 80tr.' },
  { number: 104, title: 'API POST /tax/calculate', type: 'task', phase: 'evidence', assignee: 'an', reviewer: 'chi', tester: 'em', points: 3, milestone: M1, createdDaysAgo: 12, statusHoursAgo: 96, description: 'Nhận thu nhập gộp, bảo hiểm, số người phụ thuộc; trả thuế phải nộp.' },
  { number: 105, title: 'Khấu trừ bảo hiểm bắt buộc (BHXH, BHYT, BHTN)', type: 'task', phase: 'evidence', assignee: 'binh', reviewer: 'an', tester: 'dung', points: 2, milestone: M1, createdDaysAgo: 11, statusHoursAgo: 70, description: 'Áp trần lương đóng BHXH 20 lần lương cơ sở.' },
  { number: 106, title: 'Màn hình nhập thu nhập tháng', type: 'task', phase: 'bug_wait', assignee: 'chi', reviewer: 'binh', tester: 'em', points: 3, milestone: M1, createdDaysAgo: 9, statusHoursAgo: 5, description: 'Form React, validate số âm, định dạng tiền VND.' },
  { number: 107, title: 'Quyết toán thuế năm', type: 'task', phase: 'qa_running', assignee: 'an', reviewer: 'binh', tester: 'dung', points: 5, milestone: M1, createdDaysAgo: 8, statusHoursAgo: 1, description: 'Cộng 12 tháng, so với thuế đã khấu trừ, ra số phải nộp/hoàn.' },
  { number: 108, title: 'Lịch sử tính thuế theo người dùng', type: 'task', phase: 'ready', assignee: 'binh', reviewer: 'chi', tester: 'em', points: 2, milestone: M1, createdDaysAgo: 7, statusHoursAgo: 30, description: 'Lưu mỗi lần tính, phân trang 20 dòng.' },
  { number: 109, title: 'Xuất báo cáo PDF tờ khai 02/QTT-TNCN', type: 'task', phase: 'g3', assignee: 'chi', reviewer: 'an', tester: 'dung', points: 5, milestone: M2, createdDaysAgo: 6, statusHoursAgo: 52, reviewRound: 1, description: 'Đúng mẫu theo Thông tư 80/2021.' },
  { number: 110, title: 'Xuất Excel bảng lương có cột thuế', type: 'task', phase: 'g2', assignee: 'an', reviewer: 'chi', tester: 'em', points: 3, milestone: M2, createdDaysAgo: 5, statusHoursAgo: 3, description: 'openpyxl, mỗi nhân viên một dòng.' },
  { number: 111, title: 'Phân quyền kế toán và nhân viên', type: 'task', phase: 'dev_running', assignee: 'binh', reviewer: 'an', tester: 'dung', points: 3, milestone: M2, createdDaysAgo: 4, statusHoursAgo: 0.2, description: 'Kế toán thấy tất cả, nhân viên chỉ thấy của mình.' },
  { number: 112, title: 'Thông báo hạn quyết toán qua email', type: 'task', phase: 'todo', assignee: 'chi', reviewer: 'binh', tester: 'em', points: 2, milestone: M2, createdDaysAgo: 3, statusHoursAgo: 72, description: 'Gửi trước 30, 7, 1 ngày.' },
  { number: 113, title: 'Dashboard tổng thuế theo phòng ban', type: 'task', phase: 'solution', assignee: 'an', reviewer: 'binh', tester: 'dung', points: 3, milestone: M2, createdDaysAgo: 2, statusHoursAgo: 2, description: 'Biểu đồ cột theo tháng.' },
  { number: 114, title: 'Import danh sách nhân viên từ Excel', type: 'task', phase: 'todo', assignee: 'binh', reviewer: 'chi', tester: 'em', points: 3, milestone: M2, createdDaysAgo: 1, statusHoursAgo: 20, description: 'Dùng lại ingestor, kiểm tra trùng mã nhân viên.' },
  { number: 115, title: 'Bug: làm tròn sai ở bậc thuế 52tr–80tr', type: 'bug', phase: 'done', parent: 103, assignee: 'chi', reviewer: 'an', tester: 'dung', points: 1, milestone: M1, createdDaysAgo: 10, statusHoursAgo: 170, description: 'Thu nhập tính thuế 52.000.001 ra sai 1 đồng do float.' },
  { number: 116, title: 'Bug: thiếu kiểm tra số người phụ thuộc âm', type: 'bug', phase: 'g3', parent: 102, assignee: 'binh', reviewer: 'chi', tester: 'em', points: 1, milestone: M1, createdDaysAgo: 3, statusHoursAgo: 30, description: 'API nhận dependents=-1 không báo lỗi 422.' },
  { number: 117, title: 'Bug: form nhập không chấp nhận dấu chấm phân cách nghìn', type: 'bug', phase: 'todo', parent: 106, assignee: 'chi', reviewer: 'binh', tester: 'em', points: 1, milestone: M1, createdDaysAgo: 0.3, statusHoursAgo: 6, description: 'Nhập 15.000.000 bị báo không hợp lệ.' },
]

export const SEED_PROJECT_RUNS: ProjectRun[] = [
  { id: 'pr-1', document: 'yeu_cau_tinh_thue.docx', stage: 'issues_created', debateRound: 2, updatedAt: '' },
  { id: 'pr-2', document: 'user_stories.xlsx (Sprint 3)', stage: 'g1', debateRound: 3, waitingFor: 'tom', updatedAt: '', gate: 'g1_requirements', waitingRole: 'pm', options: ['approve', 'change_request'], draft: 'Kết quả: Approve\nNội dung: Chốt REQ-004 theo phương án A: người nghỉ giữa năm vẫn được quyết toán, hoàn thuế theo số tháng đã khấu trừ.', escalation: ['Hết 3 vòng debate vẫn còn điểm blocker: REQ-004 hoàn thuế cho người nghỉ giữa năm', 'Trọng tài tin cậy 0.55, dưới ngưỡng 0.7'] },
]

/* ---------- Workspace mẫu thứ hai, để thấy mỗi workspace chỉ có task của repo mình ---------- */

const H1 = 'Sprint 1 · Nghỉ phép'
export const PROJECT_HR: ProjectConfig = {
  id: 'hr-portal',
  name: 'Cổng nhân sự',
  repo: 'demo-org/hr-portal',
  repoUrl: 'git@github.com:demo-org/hr-portal.git',
  webBase: 'https://github.com/demo-org/hr-portal',
  defaultBranch: 'develop',
  loopLimit: 3,
  preview: { install: 'npm ci', command: 'npm run dev -- --port 3000', port: 3000 },
  members: TEAM.filter((m) => ['tom', 'an', 'chi', 'em'].includes(m.login)),
}

export const SEED_ISSUES_HR: SeedIssue[] = [
  { number: 11, title: 'Form đăng ký nghỉ phép', type: 'task', phase: 'done', assignee: 'an', reviewer: 'chi', tester: 'em', points: 3, milestone: H1, createdDaysAgo: 6, statusHoursAgo: 60, description: 'Chọn loại phép, ngày bắt đầu, kết thúc, lý do.' },
  { number: 12, title: 'Duyệt đơn nghỉ phép cho quản lý', type: 'task', phase: 'g3', assignee: 'chi', reviewer: 'an', tester: 'em', points: 3, milestone: H1, createdDaysAgo: 5, statusHoursAgo: 8, description: 'Danh sách đơn chờ duyệt, duyệt hoặc từ chối kèm lý do.' },
  { number: 13, title: 'Tính số ngày phép còn lại', type: 'task', phase: 'dev_running', assignee: 'an', reviewer: 'chi', tester: 'em', points: 2, milestone: H1, createdDaysAgo: 3, statusHoursAgo: 0.1, description: '12 ngày/năm, cộng thâm niên mỗi 5 năm thêm 1 ngày.' },
  { number: 14, title: 'Lịch nghỉ của cả phòng', type: 'task', phase: 'todo', assignee: 'chi', reviewer: 'an', tester: 'em', points: 3, milestone: H1, createdDaysAgo: 1, statusHoursAgo: 20, description: 'Xem theo tuần, theo tháng.' },
]
