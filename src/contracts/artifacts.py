"""Data contracts trao đổi giữa các skill.

Mọi output của skill phải parse được thành một model ở đây. Model chỉ kiểm tra
cấu trúc và tính nhất quán nội bộ; kiểm tra chéo với input (ví dụ: test case có
phủ hết AC của task không) nằm trong `src/checks/`.

Quy ước ID để truy vết xuyên suốt:
REQ-001 (yêu cầu) → US-001 (user story) → AC-001 (acceptance criterion)
→ TASK-001 → TC-001 (test case) → PR → BUG-001.
"""

from __future__ import annotations

import re

from datetime import datetime
from typing import Any, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, model_validator

# ---------------------------------------------------------------- helpers

REQ_ID = r"^REQ-\d{3}$"
US_ID = r"^US-\d{3}$"
AC_ID = r"^AC-\d{3}$"
BR_ID = r"^BR-\d{3}$"
RISK_ID = r"^RISK-\d{2}$"
TASK_ID = r"^TASK-\d{3}$"
TC_ID = r"^TC-\d{3}$"
BUG_ID = r"^BUG-\d{3}$"

Priority = Literal["must", "should", "could", "wont"]
Severity = Literal["blocker", "major", "minor"]


class Contract(BaseModel):
    """Base cho mọi contract: cấm field lạ để LLM không 'bịa' thêm cấu trúc."""

    model_config = ConfigDict(extra="forbid")


def _dupes(ids: list[str]) -> list[str]:
    seen, dup = set(), []
    for i in ids:
        if i in seen:
            dup.append(i)
        seen.add(i)
    return dup


def _require_unique(ids: list[str], what: str) -> None:
    dup = _dupes(ids)
    if dup:
        raise ValueError(f"{what} bị trùng ID: {sorted(set(dup))}")


# ---------------------------------------------------------------- project / gate


class Member(Contract):
    login: str = Field(min_length=1)
    role: Literal["pm", "ba", "lead", "dev", "tester"]


class AutonomyPolicy(Contract):
    """Luật cứng (engine áp, không do LLM tự quyết) để biết debate xong có cần người chốt không."""

    min_confidence: float = Field(default=0.7, ge=0, le=1,
                                  description="Trọng tài đồng thuận nhưng độ tin cậy dưới mức này thì gọi người")
    escalate_risk: list[Literal["low", "medium", "high"]] = Field(
        default=["high"], description="Mức rủi ro trọng tài đánh giá mà luôn phải có người chốt")
    always_human: list[str] = Field(
        default=[], description="Id cổng luôn hỏi người dù debate đồng thuận (ví dụ g3_peer_review nếu muốn người duyệt mọi merge)")
    escalate_on_dissent: bool = Field(
        default=True, description="Còn thành viên hội đồng phản đối ở vòng cuối thì gọi người, kể cả khi trọng tài đồng thuận")


class ProjectConfig(Contract):
    name: str = Field(min_length=1)
    repo: str = Field(pattern=r"^[\w.-]+/[\w.-]+$")
    members: list[Member] = Field(min_length=1)
    debate_max_rounds: int = Field(default=3, ge=1, le=5)
    max_review_loops: int = Field(default=3, ge=1, le=10)
    max_bug_loops: int = Field(default=3, ge=1, le=10)
    plan_review_gate: bool = Field(default=True, description="(Cũ) cổng G1b nay là cổng leo thang sau debate kế hoạch; giữ để file cấu hình cũ vẫn đọc được")
    manual_task_start: bool = Field(default=False, description="True: dev phải bấm Run (H3) mới bắt đầu task. False: task tự chạy ngay sau khi flow dự án xong")
    manual_test_start: bool = Field(default=False, description="True: tester phải bấm Run (H7). False: QA Runner tự chạy sau khi merge")
    autonomy: "AutonomyPolicy" = Field(default_factory=lambda: AutonomyPolicy(),
                                       description="Khi nào kết quả debate được tự đi tiếp, khi nào phải gọi người chốt")

    def logins(self, role: str) -> list[str]:
        return [m.login for m in self.members if m.role == role]


Decision = Literal["approve", "change_request", "reject"]

# Nội dung review ở mọi cổng theo một format chung:
#   Kết quả: Approve | Change request | Reject
#   Nội dung:
#   ...
# Flow đọc quyết định từ dòng "Kết quả:".
_DECISION_KEYWORDS: list[tuple[str, str]] = [
    ("change request", "change_request"), ("change_request", "change_request"), ("yêu cầu sửa", "change_request"),
    ("approve", "approve"), ("duyệt", "approve"),
    ("reject", "reject"), ("dừng", "reject"),
]
_RESULT_LABELS = ("kết quả", "ket qua", "result")
_CONTENT_LABELS = ("nội dung", "noi dung", "content")


def _label_value(line: str, labels: tuple[str, ...]) -> Optional[str]:
    """Trả phần sau dấu ':' nếu dòng bắt đầu bằng một nhãn, ngược lại None."""
    head = line.strip().lstrip("#*-> ").replace("**", "")
    low = head.lower()
    for lb in labels:
        if low.startswith(lb):
            rest = head[len(lb):].lstrip()
            if rest.startswith(":"):
                return rest[1:].strip()
    return None


def parse_review(text: str) -> tuple[str, str]:
    """Tách (quyết định, nội dung) từ text theo format 'Kết quả: ...' / 'Nội dung: ...'."""
    lines = text.splitlines()
    for i, ln in enumerate(lines):
        value = _label_value(ln, _RESULT_LABELS)
        if value is None:
            continue
        v = value.lower().rstrip(".! ")
        decision = next((d for kw, d in _DECISION_KEYWORDS if v.startswith(kw)), None)
        if decision is None:
            raise ValueError("'Kết quả:' phải là Approve, Change request hoặc Reject")
        content: list[str] = []
        for j, other in enumerate(lines[i + 1:]):
            cv = _label_value(other, _CONTENT_LABELS)
            if cv is not None:
                content = ([cv] if cv else []) + lines[i + 2 + j:]
                break
        else:
            content = lines[i + 1:]
        return decision, "\n".join(content).strip()
    # Dự phòng: dòng đầu chỉ có từ khoá (Approve / Change request / Reject)
    idx = next((i for i, ln in enumerate(lines) if ln.strip()), None)
    if idx is not None:
        head = lines[idx].strip().lower().replace("**", "").lstrip("#*-> ").rstrip(":.! ")
        decision = next((d for kw, d in _DECISION_KEYWORDS if head == kw), None)
        if decision:
            rest = lines[idx + 1:]
            for j, other in enumerate(rest):
                cv = _label_value(other, _CONTENT_LABELS)
                if cv is not None:
                    rest = ([cv] if cv else []) + rest[j + 1:]
                    break
            return decision, "\n".join(rest).strip()
    raise ValueError("Thiếu dòng 'Kết quả: Approve | Change request | Reject'")


def parse_decision(text: str) -> str:
    """Đọc quyết định từ dòng 'Kết quả:'."""
    return parse_review(text)[0]


def _check_letter(text: str, what: str) -> None:
    """Thư nội bộ: mở đầu 'Dear @<login>,' mention người cần đọc, kết thúc 'Thanks,' rồi tên người gửi."""
    lines = [ln for ln in text.splitlines() if ln.strip()]
    if not lines or not re.match(r"^Dear @[\w.-]+", lines[0].strip()):
        raise ValueError(f"{what} phải mở đầu bằng 'Dear @<login>,' mention người cần đọc")
    idx = next((i for i, ln in enumerate(lines) if re.match(r"^Thanks,\s*$", ln.strip())), None)
    if idx is None or idx == len(lines) - 1:
        raise ValueError(f"{what} phải kết thúc bằng 'Thanks,' và tên người gửi")


class GateDecision(Contract):
    gate_id: str
    decision: Decision
    actor: str = Field(min_length=1)
    comment: str = Field(default="", description="Phần 'Nội dung:' người đã submit (agent soạn, người sửa); agent bước sau làm theo")
    decided_at: datetime

    @classmethod
    def from_submission(cls, gate_id: str, actor: str, text: str, decided_at: datetime) -> "GateDecision":
        decision, content = parse_review(text)
        return cls(gate_id=gate_id, decision=decision, actor=actor, comment=content, decided_at=decided_at)


class GateContext(Contract):
    """Engine dựng khi người bấm Check ở một cổng: các artifact cổng đó hiển thị."""

    gate_id: str
    question: str = Field(description="Cổng này duyệt điều gì")
    options: list[Decision] = Field(min_length=2)
    artifacts: dict[str, Any] = Field(description="Tên state → nội dung, theo shows của cổng")
    reviewer_name: str = Field(min_length=1, description="Tên người duyệt, ký cuối nhận xét")
    addressee: str = Field(min_length=1, description="Login người làm bước tiếp theo, được mention ở đầu nhận xét")
    cc: list[str] = Field(default=[], description="Login được cc, ví dụ tester khi H6 Approve")


class GateFinding(Contract):
    target: str = Field(description="ID hoặc file:dòng bị góp ý")
    issue: str
    suggestion: str
    blocking: bool


class GateReviewDraft(Contract):
    gate_id: str
    recommendation: Decision
    findings: list[GateFinding] = []
    text: str = Field(min_length=20, description="Nội dung điền sẵn vào ô review, theo format 'Kết quả: ...' rồi 'Nội dung: ...'")

    @model_validator(mode="after")
    def _consistent(self) -> "GateReviewDraft":
        decision, content = parse_review(self.text)
        if decision != self.recommendation:
            raise ValueError("'Kết quả:' trong text phải khớp recommendation")
        if not any(_label_value(ln, _CONTENT_LABELS) is not None for ln in self.text.splitlines()):
            raise ValueError("Text phải có mục 'Nội dung:'")
        if not content:
            raise ValueError("Mục 'Nội dung:' không được rỗng")
        _check_letter(content, "Nội dung")
        if self.recommendation == "approve" and any(f.blocking for f in self.findings):
            raise ValueError("Có góp ý chặn thì không được đề xuất Approve")
        return self


# ---------------------------------------------------------------- ingest


class DocumentSource(Contract):
    """Đầu vào thô: danh sách file người dùng upload."""

    paths: list[str] = Field(min_length=1)


class SourceDocument(Contract):
    path: str
    kind: Literal["docx", "xlsx", "md", "txt", "pdf"]
    sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    chars: int = Field(ge=0)


class DocumentBundle(Contract):
    documents: list[SourceDocument] = Field(min_length=1)
    markdown: str = Field(min_length=1)
    warnings: list[str] = []


# ---------------------------------------------------------------- requirements


class ScopeItem(Contract):
    id: str = Field(pattern=REQ_ID)
    title: str = Field(min_length=3)
    description: str = Field(min_length=3)
    priority: Priority
    source_ref: str = Field(min_length=3, description="Trích dẫn vị trí trong tài liệu gốc")


class Risk(Contract):
    id: str = Field(pattern=RISK_ID)
    description: str
    impact: Literal["high", "medium", "low"]
    mitigation: str


class ScopeAnalysis(Contract):
    goals: list[str] = Field(min_length=1)
    in_scope: list[ScopeItem] = Field(min_length=1)
    out_of_scope: list[str] = []
    assumptions: list[str] = []
    risks: list[Risk] = []
    open_questions: list[str] = []

    @model_validator(mode="after")
    def _unique(self) -> "ScopeAnalysis":
        _require_unique([i.id for i in self.in_scope], "in_scope")
        return self


class AcceptanceCriterion(Contract):
    id: str = Field(pattern=AC_ID)
    given: str = Field(min_length=3)
    when: str = Field(min_length=3)
    then: str = Field(min_length=3)
    kind: Literal["happy", "boundary", "negative", "edge"]


class UserStory(Contract):
    id: str = Field(pattern=US_ID)
    requirement_ids: list[str] = Field(min_length=1)
    as_a: str = Field(min_length=2)
    i_want: str = Field(min_length=3)
    so_that: str = Field(min_length=3)
    priority: Priority
    acceptance_criteria: list[AcceptanceCriterion] = Field(min_length=1)


class BusinessRule(Contract):
    id: str = Field(pattern=BR_ID)
    statement: str = Field(min_length=5)
    source_ref: str = Field(min_length=3)


class Rebuttal(Contract):
    objection_ref: str = Field(description="target_id của objection bị bác")
    reason: str = Field(min_length=5)


class StoryBacklog(Contract):
    stories: list[UserStory] = Field(min_length=1)
    business_rules: list[BusinessRule] = []
    rebuttals: list[Rebuttal] = []

    @model_validator(mode="after")
    def _unique(self) -> "StoryBacklog":
        _require_unique([s.id for s in self.stories], "stories")
        _require_unique([a.id for s in self.stories for a in s.acceptance_criteria], "acceptance_criteria")
        _require_unique([b.id for b in self.business_rules], "business_rules")
        return self

    def ac_ids(self) -> set[str]:
        return {a.id for s in self.stories for a in s.acceptance_criteria}


class Objection(Contract):
    target_id: str = Field(description="REQ/US/AC/BR bị phản biện")
    issue: str = Field(min_length=5)
    proposal: str = Field(min_length=5)
    severity: Severity


class DebateRound(Contract):
    round: int = Field(ge=1)
    objections: list[Objection] = []
    agreed_ids: list[str] = []
    consensus: bool

    @model_validator(mode="after")
    def _consensus(self) -> "DebateRound":
        if self.consensus and any(o.severity == "blocker" for o in self.objections):
            raise ValueError("Không thể consensus=true khi còn objection mức blocker")
        return self


# ---------------------------------------------------------------- debate tự động (hội đồng agent)
#
# Một node `debate` mời một hội đồng agent phản biện kết quả của bước trước (subject).
# Mỗi vòng: từng thành viên nói lần lượt (DebateTurn, thấy lượt của người nói trước),
# rồi trọng tài độc lập chấm (DebateJudgement). Engine gộp thành DebateVerdict,
# áp AutonomyPolicy để quyết: đồng thuận đi tiếp, sửa lại, hoặc gọi người chốt.

DebateOutcome = Literal["consensus", "revise", "escalate"]
DEBATE_POINT_ID = r"^P\d+-\d{2}$"


class DebatePoint(Contract):
    id: str = Field(pattern=DEBATE_POINT_ID, description="P<vòng>-<số>, ví dụ P1-01")
    target: str = Field(min_length=2, description="ID (REQ, US, AC, TASK, TC) hoặc file:dòng bị phản biện")
    claim: str = Field(min_length=5, description="Vấn đề, một câu")
    evidence: str = Field(min_length=5, description="Trích dẫn từ subject chứng minh vấn đề")
    severity: Severity
    suggestion: str = Field(min_length=5, description="Đề xuất sửa làm được ngay")


class DebateTurn(Contract):
    """Một lượt nói của một thành viên hội đồng."""

    stance: Literal["agree", "object"]
    points: list[DebatePoint] = []
    resolved: list[str] = Field(default=[], description="Id điểm của vòng trước mà thành viên này thấy đã được xử lý")
    rebuttals: list[Rebuttal] = Field(default=[], description="Bác điểm của người khác (objection_ref = id điểm) kèm lý do")
    note: str = Field(default="", description="Một hai câu tóm tắt quan điểm")

    @model_validator(mode="after")
    def _stance(self) -> "DebateTurn":
        if self.stance == "agree" and any(p.severity == "blocker" for p in self.points):
            raise ValueError("stance=agree thì không được nêu điểm mức blocker")
        if self.stance == "object" and not self.points and not self.rebuttals:
            raise ValueError("stance=object cần ít nhất một point hoặc rebuttal")
        return self


class DebateSpeech(Contract):
    agent: str
    lens: str
    turn: DebateTurn


class DebateRoundRecord(Contract):
    round: int = Field(ge=1)
    cycle: int = Field(default=1, ge=1, description="Lượt debate; tăng khi người góp ý ở cổng rồi debate lại")
    feedback_at: str = Field(default="", description="Thời điểm góp ý của người mà vòng này đã nghe")
    speeches: list[DebateSpeech] = []
    judgement: Optional["DebateJudgement"] = None


class DebateContext(Contract):
    """Engine dựng cho mỗi lượt nói và cho trọng tài."""

    debate_id: str
    question: str = Field(description="Hội đồng cần trả lời câu hỏi gì")
    round: int = Field(ge=1)
    max_rounds: int = Field(ge=1)
    speaker: str = Field(description="Agent đang nói, hoặc 'judge'")
    lens: str = Field(default="", description="Góc nhìn của người nói (trọng tài để trống)")
    subject: dict[str, Any] = Field(description="Tên state → nội dung đang được debate")
    history: list[DebateRoundRecord] = Field(default=[], description="Các vòng trước, kể cả phán quyết")
    current: list[DebateSpeech] = Field(default=[], description="Lượt đã nói trong vòng này")
    human_feedback: str = Field(default="", description="Góp ý của người ở cổng nếu quay lại từ cổng")
    reserve: list[str] = Field(default=[], description="Agent dự bị trọng tài có thể mời vào vòng sau")


class DebateJudgement(Contract):
    """Trọng tài độc lập (không tham gia tranh luận) chấm sau mỗi vòng."""

    outcome: DebateOutcome
    recommendation: Literal["approve", "change_request"] = Field(
        default="approve", description="Nếu cổng sau debate tự đi: approve hay change_request (ví dụ test fail là bug thật)")
    confidence: float = Field(ge=0, le=1)
    risk: Literal["low", "medium", "high"]
    summary: str = Field(min_length=10, description="Kết luận cho người đọc, 2-4 câu")
    unresolved: list[DebatePoint] = Field(default=[], description="Điểm còn mở sau vòng này")
    invite: list[str] = Field(default=[], description="Agent dự bị cần mời vào vòng sau (chỉ trong context.reserve)")
    escalation_reason: str = Field(default="", description="Bắt buộc khi outcome=escalate: vì sao cần người chốt")

    @model_validator(mode="after")
    def _consistent(self) -> "DebateJudgement":
        if self.outcome == "consensus" and any(p.severity == "blocker" for p in self.unresolved):
            raise ValueError("Không thể consensus khi còn điểm blocker chưa giải quyết")
        if self.outcome == "revise" and not self.unresolved:
            raise ValueError("outcome=revise cần liệt kê điểm phải sửa trong unresolved")
        if self.outcome == "escalate" and len(self.escalation_reason) < 5:
            raise ValueError("outcome=escalate cần escalation_reason")
        return self


class DebateVerdict(Contract):
    """Kết quả cuối của một node debate (engine ghi). Bước sau và cổng người đọc từ đây."""

    debate_id: str
    question: str
    outcome: DebateOutcome = Field(description="Sau khi áp AutonomyPolicy; route theo field này")
    judge_outcome: DebateOutcome = Field(description="Trọng tài đề xuất, trước khi áp luật")
    recommendation: Literal["approve", "change_request"] = "approve"
    confidence: float = Field(ge=0, le=1)
    risk: Literal["low", "medium", "high"]
    summary: str = Field(min_length=10)
    unresolved: list[DebatePoint] = []
    participants: list[str] = Field(default=[], description="Agent đã nói ở vòng cuối")
    rounds: list[DebateRoundRecord] = Field(min_length=1)
    escalation_reasons: list[str] = Field(default=[], description="Vì sao cần người chốt (rỗng khi tự đi tiếp)")

    @model_validator(mode="after")
    def _escalated(self) -> "DebateVerdict":
        if self.outcome == "escalate" and not self.escalation_reasons:
            raise ValueError("outcome=escalate cần escalation_reasons")
        return self

    @property
    def needs_human(self) -> bool:
        return self.outcome != "consensus"


class RequirementsPackage(Contract):
    version: int = Field(ge=1)
    summary: str = Field(min_length=10)
    scope: ScopeAnalysis
    backlog: StoryBacklog
    unresolved: list[Objection] = []
    decisions: list[str] = []


# ---------------------------------------------------------------- planning


class Component(Contract):
    name: str
    responsibility: str
    layer: Literal["fe", "be", "db", "infra"]


class TechSpec(Contract):
    summary: str = Field(min_length=10)
    components: list[Component] = Field(min_length=1)
    data_model: list[str] = []
    api_endpoints: list[str] = []
    non_functional: list[str] = []
    risks: list[Risk] = []


class Task(Contract):
    id: str = Field(pattern=TASK_ID)
    title: str = Field(min_length=5, max_length=120)
    description: str = Field(min_length=10)
    layer: Literal["fe", "be", "db", "infra", "fullstack"] = "fullstack"  # dev mặc định fullstack, task là lát dọc của story
    story_ids: list[str] = Field(min_length=1)
    ac_ids: list[str] = Field(min_length=1)
    estimate_points: Literal[1, 2, 3, 5, 8]
    depends_on: list[str] = []
    definition_of_done: list[str] = Field(min_length=1)


class TaskPlan(Contract):
    tasks: list[Task] = Field(min_length=1)

    @model_validator(mode="after")
    def _graph(self) -> "TaskPlan":
        ids = [t.id for t in self.tasks]
        _require_unique(ids, "tasks")
        known = set(ids)
        for t in self.tasks:
            missing = set(t.depends_on) - known
            if missing:
                raise ValueError(f"{t.id} phụ thuộc task không tồn tại: {sorted(missing)}")
            if t.id in t.depends_on:
                raise ValueError(f"{t.id} tự phụ thuộc chính nó")
        # phát hiện vòng phụ thuộc
        deps = {t.id: set(t.depends_on) for t in self.tasks}
        done: set[str] = set()
        while deps:
            ready = [k for k, v in deps.items() if v <= done]
            if not ready:
                raise ValueError(f"Vòng phụ thuộc giữa các task: {sorted(deps)}")
            for k in ready:
                done.add(k)
                deps.pop(k)
        return self


class PublishedIssue(Contract):
    task_id: str = Field(pattern=TASK_ID)
    number: int = Field(ge=1)
    url: str
    labels: list[str] = []


class IssueSet(Contract):
    issues: list[PublishedIssue] = Field(min_length=1)


class Assignment(Contract):
    task_id: str = Field(pattern=TASK_ID)
    issue_number: int = Field(ge=1)
    developer: str
    tester: str
    reviewer: str
    lead: str = Field(min_length=1, description="Lead phụ trách task: chốt H4 và H9 của task này khi debate leo thang, được mention trong thư đề xuất")

    @model_validator(mode="after")
    def _four_eyes(self) -> "Assignment":
        if self.reviewer == self.developer:
            raise ValueError(f"{self.task_id}: reviewer không được trùng người code")
        return self


class AssignmentPlan(Contract):
    assignments: list[Assignment] = Field(min_length=1)
    load_points: dict[str, int] = Field(description="Tổng point đang giữ của từng người sau khi chia")


# ---------------------------------------------------------------- testing


class TestCase(Contract):
    __test__ = False  # không để pytest nhầm là test class

    id: str = Field(pattern=TC_ID)
    ac_ids: list[str] = Field(min_length=1)
    title: str = Field(min_length=5)
    technique: Literal["happy", "boundary", "negative", "edge", "regression"]
    preconditions: list[str] = []
    steps: list[str] = Field(min_length=1)
    expected: str = Field(min_length=3)
    priority: Literal["p0", "p1", "p2"]


class TestSuite(Contract):
    __test__ = False  # không để pytest nhầm là test class

    task_id: str = Field(pattern=TASK_ID)
    cases: list[TestCase] = Field(min_length=1)

    @model_validator(mode="after")
    def _unique(self) -> "TestSuite":
        _require_unique([c.id for c in self.cases], "test cases")
        return self


class TestExecution(Contract):
    __test__ = False  # không để pytest nhầm là test class

    case_id: str = Field(pattern=TC_ID)
    result: Literal["pass", "fail", "blocked"]
    actual: str
    evidence: str = Field(min_length=3, description="Log hoặc output lệnh")
    screenshots: list[str] = Field(default=[], description="Ảnh chụp màn hình đã khoanh đúng chỗ được test (đường dẫn hoặc URL), theo thứ tự bước; vào cột Evidence của file xlsx")

    @model_validator(mode="after")
    def _has_screenshot(self) -> "TestExecution":
        if self.result in ("pass", "fail") and not self.screenshots:
            raise ValueError(f"{self.case_id}: case đã chạy (pass/fail) phải có ít nhất một ảnh chụp màn hình")
        return self


class BugReport(Contract):
    id: str = Field(pattern=BUG_ID)
    parent_issue: int = Field(ge=1)
    case_id: str = Field(pattern=TC_ID)
    title: str = Field(min_length=5)
    severity: Literal["critical", "major", "minor", "trivial"]
    steps_to_reproduce: list[str] = Field(min_length=1)
    expected: str
    actual: str
    evidence: str = Field(min_length=3)
    screenshots: list[str] = Field(default=[], description="Ảnh đã khoanh chỗ lỗi, đính vào issue bug")


class PostedComment(Contract):
    """Comment engine đã post lên GitHub cho một node; UI hiện summary và link."""

    node_id: str
    target: Literal["issue", "pull_request"]
    number: int = Field(ge=1)
    comment_url: str = Field(min_length=5)
    summary: str = Field(min_length=3, description="Tóm tắt tối đa 3 dòng để hiện trên UI")

    @model_validator(mode="after")
    def _short(self) -> "PostedComment":
        if len(self.summary.splitlines()) > 3:
            raise ValueError("summary tối đa 3 dòng")
        return self


class TestReport(Contract):
    """File xlsx test case xuất ở bước chốt (sau H8 Approve): mỗi dòng một case, cột Evidence nhúng ảnh đã khoanh."""

    __test__ = False

    task_id: str = Field(pattern=TASK_ID)
    report_xlsx: str = Field(min_length=5, description="Đường dẫn hoặc URL file .xlsx")
    case_count: int = Field(ge=1)
    screenshot_count: int = Field(ge=0)


class DebateEvidence(Contract):
    debate_id: str
    outcome: Literal["consensus", "revise", "escalate"]
    rounds: int = Field(ge=1)
    confidence: float = Field(ge=0, le=1)
    risk: Literal["low", "medium", "high"]
    summary: str


class EvidencePack(Contract):
    """Gói bằng chứng cuối task để người verify: src, test tự động, test case kèm ảnh, file xlsx, JSON debate.

    Đủ bằng chứng thì cổng verify tự qua; thiếu thì gọi người (missing nói rõ thiếu gì)."""

    task_id: str = Field(pattern=TASK_ID)
    issue_number: int = Field(ge=1)
    pr_url: str = ""
    branch: str = ""
    merge_sha: str = ""
    commits: list[str] = []
    files_changed: list[str] = []
    test_command: str = ""
    automated_tests_passed: bool = False
    tests_added: list[str] = []
    ac_evidence: dict[str, str] = Field(default={}, description="AC → file:dòng hoặc tên test chứng minh")
    report_xlsx: str = ""
    cases_total: int = Field(default=0, ge=0)
    cases_passed: int = Field(default=0, ge=0)
    screenshots: list[str] = []
    debates: list[DebateEvidence] = []
    bundle_json: str = Field(default="", description="File JSON gom toàn bộ output của các bước, để đối chiếu")
    evidence_branch: str = Field(default="", description="Branch git chứa evidence (evidence/<TASK-ID>)")
    evidence_url: str = Field(default="", description="Link xem evidence trên git, gửi cho người duyệt")
    missing: list[str] = Field(default=[], description="Bằng chứng còn thiếu; rỗng thì complete")
    complete: bool

    @model_validator(mode="after")
    def _complete(self) -> "EvidencePack":
        if self.complete != (not self.missing):
            raise ValueError("complete=true khi và chỉ khi missing rỗng")
        return self


class TestRunResult(Contract):
    __test__ = False  # không để pytest nhầm là test class

    task_id: str = Field(pattern=TASK_ID)
    executions: list[TestExecution] = Field(min_length=1)
    verdict: Literal["pass", "fail"]
    bug_drafts: list[BugReport] = []

    @model_validator(mode="after")
    def _consistent(self) -> "TestRunResult":
        failed = {e.case_id for e in self.executions if e.result != "pass"}
        if (self.verdict == "pass") != (not failed):
            raise ValueError("verdict phải là 'fail' khi và chỉ khi có test case không pass")
        missing = failed - {b.case_id for b in self.bug_drafts}
        if missing:
            raise ValueError(f"Mỗi test case fail/blocked cần một bug draft: thiếu {sorted(missing)}")
        return self


class PublishedBug(Contract):
    bug_id: str = Field(pattern=BUG_ID)
    number: int = Field(ge=1)
    url: str
    parent_issue: int = Field(ge=1)
    fix_pr: int | None = Field(default=None, description="MR riêng sửa bug này (mỗi vòng bug một MR mới, link với issue gốc)")
    closed: bool = Field(default=False, description="Đã đóng sau khi tester test lại pass")


class BugIssueSet(Contract):
    bugs: list[PublishedBug] = Field(min_length=1)


# ---------------------------------------------------------------- code


class FileChange(Contract):
    path: str
    change: Literal["add", "modify", "delete"]
    reason: str = Field(min_length=5)


class SolutionProposal(Contract):
    """Đề xuất hướng xử lý do agent chỉ đọc lập. Hội đồng debate solution phản biện; Lead (H4) chỉ chốt khi leo thang."""

    task_id: str = Field(pattern=TASK_ID)
    approach: str = Field(min_length=20)
    files: list[FileChange] = Field(min_length=1)
    impact: Literal["low", "high"] = Field(
        description="high khi đổi schema DB, API công khai, code dùng chung hoặc > 10 file")
    impact_reasons: list[str] = Field(min_length=1)
    open_questions: list[str] = []
    message: str = Field(min_length=20, description="Thư gửi Lead hiện ở H4: 'Dear @<lead>,', tóm tắt hướng làm, điểm cần Lead confirm (đánh số), 'Thanks,' và tên dev của task")

    @model_validator(mode="after")
    def _impact(self) -> "SolutionProposal":
        if len(self.files) > 10 and self.impact == "low":
            raise ValueError("Đổi hơn 10 file thì impact phải là high")
        _check_letter(self.message, "message")
        return self


class TestCodeResult(Contract):
    """Test do agent viết test (khác agent code) tạo ra trước khi code."""

    __test__ = False
    task_id: str = Field(pattern=TASK_ID)
    branch: str = Field(pattern=r"^[\w./-]+$")
    test_files: list[str] = Field(min_length=1)
    case_map: dict[str, str] = Field(description="TC id hoặc BUG id → tên hàm test")
    red_before_code: bool = Field(description="Test mới phải đỏ trước khi có code (chứng minh test có nghĩa)")
    commit: str = Field(min_length=7)


class ImplementationResult(Contract):
    task_id: str = Field(pattern=TASK_ID)
    branch: str = Field(pattern=r"^[\w./-]+$")
    commits: list[str] = Field(min_length=1)
    files_changed: list[str] = Field(min_length=1)
    tests_added: list[str] = Field(min_length=1)
    test_command: str = Field(min_length=2)
    test_passed: bool
    ac_evidence: dict[str, str] = Field(description="AC id → file:dòng hoặc tên test chứng minh")
    fixed_bugs: list[int] = []
    root_causes: dict[int, str] = Field(default={}, description="Số issue bug → nguyên nhân gốc")
    summary: str = Field(min_length=10)
    message: str = Field(min_length=20, description="Thư gửi reviewer, post lên MR: 'Dear @<reviewer>,', MR làm gì hoặc lần này đã sửa gì theo từng nhận xét, 'Thanks,' và tên dev")

    @model_validator(mode="after")
    def _letter(self) -> "ImplementationResult":
        _check_letter(self.message, "message")
        return self

    @model_validator(mode="after")
    def _root_cause(self) -> "ImplementationResult":
        missing = set(self.fixed_bugs) - set(self.root_causes)
        if missing:
            raise ValueError(f"Bug đã sửa phải ghi nguyên nhân gốc: thiếu {sorted(missing)}")
        return self


class PullRequestRef(Contract):
    number: int = Field(ge=1)
    url: str
    head_branch: str
    created: bool = Field(description="false nếu PR đã tồn tại và chỉ được cập nhật")
    bug_issues: list[int] = Field(default=[], description="MR sửa bug: các bug issue MR này sửa")
    parent_issue: int | None = Field(default=None, description="Issue gốc MR link tới (cả MR của task lẫn MR sửa bug)")


class ReviewFinding(Contract):
    criterion_id: str = Field(pattern=r"^REV-[A-Z]{2,4}-\d{2}$")
    severity: Literal["blocker", "nit"]
    file: str
    line: Optional[int] = None
    problem: str = Field(min_length=5)
    evidence: str = Field(min_length=3)
    fix: str = Field(min_length=5)


REVIEW_CRITERIA_MAX = {
    "REV-DSG-01": 15,
    "REV-TYP-02": 10,
    "REV-FNC-03": 20,
    "REV-BVA-04": 15,
    "REV-DB-05": 15,
    "REV-TST-06": 20,
    "REV-DOC-07": 5,
}
REVIEW_PASS_SCORE = 85


class ReviewResult(Contract):
    status: Literal["PASSED", "FAILED"]
    scores: dict[str, int]
    score: int = Field(ge=0, le=100)
    findings: list[ReviewFinding] = []
    summary: str = Field(min_length=10)

    @model_validator(mode="after")
    def _gate(self) -> "ReviewResult":
        if set(self.scores) != set(REVIEW_CRITERIA_MAX):
            raise ValueError(f"scores phải có đúng các tiêu chí {sorted(REVIEW_CRITERIA_MAX)}")
        for k, v in self.scores.items():
            if not 0 <= v <= REVIEW_CRITERIA_MAX[k]:
                raise ValueError(f"{k} vượt điểm tối đa {REVIEW_CRITERIA_MAX[k]}")
        if sum(self.scores.values()) != self.score:
            raise ValueError("score phải bằng tổng scores")
        blockers = any(f.severity == "blocker" for f in self.findings)
        should_pass = self.score >= REVIEW_PASS_SCORE and not blockers
        if (self.status == "PASSED") != should_pass:
            raise ValueError("status sai: PASSED khi và chỉ khi score >= 85 và không có blocker")
        return self


class ReviewRequest(Contract):
    pr_number: int = Field(ge=1)
    reviewer: str = Field(description="Người được add vào MR, luôn khác người code")
    author: str


class MergeResult(Contract):
    pr_number: int = Field(ge=1)
    merged: bool = Field(default=True, description="false khi CI đỏ: không merge, Dev Agent sửa theo ci_failures")
    merge_sha: str = Field(default="", description="Có khi đã merge")
    tester: str = Field(default="", description="Tester của task (đã assign từ lúc branch sẵn sàng để test)")
    ci_state: Literal["success", "failure", "none"] = Field(default="success", description="Kết quả CI trên commit cuối của MR")
    ci_failures: list[str] = Field(default=[], description="Check CI đỏ: tên check và link log")

    @model_validator(mode="after")
    def _sha(self) -> "MergeResult":
        if self.merged and len(self.merge_sha) < 7:
            raise ValueError("Đã merge thì phải có merge_sha")
        if not self.merged and not self.ci_failures:
            raise ValueError("Không merge thì phải nêu check CI nào đỏ")
        return self


class BranchSync(Contract):
    """Branch của task so với nhánh gốc (develop): tụt bao nhiêu commit, đã kéo develop mới nhất vào chưa."""
    branch: str
    base: str = "develop"
    behind_by: int = Field(default=0, ge=0, description="Số commit của nhánh gốc mà branch chưa có (trước khi cập nhật)")
    action: Literal["none", "updated", "conflict", "checked"] = Field(
        description="none: đã bằng nhánh gốc; updated: vừa merge nhánh gốc vào branch; conflict: merge xung đột, Dev Agent phải tự gộp; checked: chỉ kiểm, không sửa")
    ok: bool = Field(description="false khi xung đột: không đi tiếp, quay về Dev Agent")
    up_to_date: bool = Field(description="Sau bước này branch đã chứa mọi commit của nhánh gốc chưa")
    head_sha: str = ""
    tester: str = Field(default="", description="Tester được assign khi branch sẵn sàng để test")
    note: str = ""

    @model_validator(mode="after")
    def _consistent(self) -> "BranchSync":
        if self.action == "conflict" and (self.ok or self.up_to_date):
            raise ValueError("Xung đột thì ok và up_to_date phải là false")
        if self.action in ("none", "updated") and not self.up_to_date:
            raise ValueError("Đã cập nhật hoặc không cần cập nhật thì up_to_date phải là true")
        return self


class CloseResult(Contract):
    issue_number: int = Field(ge=1)
    closed_bugs: list[int] = []


# ---------------------------------------------------------------- registry

# ---------------------------------------------------------------- nhóm 1: tài liệu, yêu cầu, thiết kế (skill mới)


class BusinessRuleSet(Contract):
    """A2 extract-business-rules: quy tắc nghiệp vụ rút từ tài liệu, có trích nguồn."""

    rules: list[BusinessRule] = Field(min_length=1)
    ambiguous_ids: list[str] = Field(default=[], description="BR mơ hồ, cần A1 hỏi khách")

    @model_validator(mode="after")
    def _ids(self) -> "BusinessRuleSet":
        _require_unique([r.id for r in self.rules], "rules")
        unknown = set(self.ambiguous_ids) - {r.id for r in self.rules}
        if unknown:
            raise ValueError(f"ambiguous_ids không có trong rules: {sorted(unknown)}")
        return self


class ClientQuestion(Contract):
    id: str = Field(pattern=r"^Q-\d{2}$")
    question: str = Field(min_length=10)
    context: str = Field(min_length=5, description="Trích đoạn tài liệu làm phát sinh câu hỏi")
    options: list[str] = Field(min_length=2, max_length=3, description="Phương án gợi ý cho khách chọn")
    blocks: list[str] = Field(default=[], description="REQ bị chặn nếu chưa có câu trả lời")
    source_question: str = Field(min_length=3, description="Câu hỏi mở gốc trong ScopeAnalysis hoặc điểm bất đồng")


class ClientQuestionList(Contract):
    questions: list[ClientQuestion] = Field(min_length=1)

    @model_validator(mode="after")
    def _ids(self) -> "ClientQuestionList":
        _require_unique([q.id for q in self.questions], "questions")
        return self


class DataField(Contract):
    name: str = Field(pattern=r"^[a-z][a-z0-9_]*$")
    type: Literal["string", "text", "integer", "decimal", "boolean", "date", "datetime", "enum", "reference"]
    required: bool
    constraints: list[str] = Field(default=[], description="Độ dài, khoảng giá trị, giá trị hợp lệ, BR liên quan")
    story_ids: list[str] = Field(min_length=1)


class DataEntity(Contract):
    name: str = Field(pattern=r"^[A-Z][A-Za-z0-9]*$")
    description: str = Field(min_length=5)
    fields: list[DataField] = Field(min_length=1)


class DataDictionary(Contract):
    entities: list[DataEntity] = Field(min_length=1)

    @model_validator(mode="after")
    def _unique(self) -> "DataDictionary":
        _require_unique([e.name for e in self.entities], "entities")
        for e in self.entities:
            _require_unique([f.name for f in e.fields], f"{e.name}.fields")
        return self


class ReleaseWave(Contract):
    number: int = Field(ge=1)
    goal: str = Field(min_length=5)
    task_ids: list[str] = Field(min_length=1)
    story_ids: list[str] = Field(min_length=1, description="Story hoàn chỉnh sau đợt này")


class ReleasePlan(Contract):
    waves: list[ReleaseWave] = Field(min_length=1)

    @model_validator(mode="after")
    def _order(self) -> "ReleasePlan":
        if [w.number for w in self.waves] != list(range(1, len(self.waves) + 1)):
            raise ValueError("waves phải đánh số liên tục từ 1")
        _require_unique([t for w in self.waves for t in w.task_ids], "task_ids")
        return self


class DocChange(Contract):
    ref: str = Field(pattern=r"^D-\d{3}$")
    kind: Literal["add", "modify", "remove"]
    heading: str = Field(description="Đường heading, ví dụ 'Tính thuế > Bậc thuế'")
    before: str = ""
    after: str = ""


class DocumentDiff(Contract):
    """W1 diff-documents: tài liệu mới khác baseline ở đâu, theo từng heading."""

    base_version: int = Field(ge=1)
    new_version: int = Field(ge=2)
    changes: list[DocChange] = []

    @model_validator(mode="after")
    def _versions(self) -> "DocumentDiff":
        if self.new_version <= self.base_version:
            raise ValueError("new_version phải lớn hơn base_version")
        return self


class RequirementChange(Contract):
    req_id: Optional[str] = Field(default=None, description="REQ cũ; None khi là REQ mới")
    kind: Literal["add", "modify", "remove"]
    before: str = ""
    after: str = ""
    doc_refs: list[str] = Field(min_length=1, description="D-xxx trong DocumentDiff")


class UnaffectedChange(Contract):
    doc_ref: str = Field(pattern=r"^D-\d{3}$")
    reason: str = Field(min_length=5)


class AffectedIssue(Contract):
    issue_number: int = Field(ge=1)
    task_id: str = Field(pattern=TASK_ID)
    status: str
    action: Literal["update_todo", "flag_in_progress", "new_change_request"]
    story_ids: list[str] = []
    ac_ids: list[str] = []


class ChangeRequest(Contract):
    """A1 compare-versions: change request lập từ diff tài liệu, H1 duyệt."""

    base_version: int = Field(ge=1)
    new_version: int = Field(ge=2)
    requirement_changes: list[RequirementChange] = []
    unaffected: list[UnaffectedChange] = []
    affected_issues: list[AffectedIssue] = []
    rework_points: int = Field(ge=0)
    summary: str = Field(min_length=10)


class StoryChange(Contract):
    story_id: str = Field(pattern=US_ID)
    kind: Literal["add", "modify", "remove"]
    ac_ids: list[str] = []


class RequirementsUpdate(Contract):
    """A2 update-requirements: gói yêu cầu version mới và danh sách story đổi."""

    package: RequirementsPackage
    story_changes: list[StoryChange] = Field(min_length=1)


class DbColumn(Contract):
    name: str = Field(pattern=r"^[a-z][a-z0-9_]*$")
    type: str = Field(min_length=2)
    nullable: bool
    constraints: list[str] = []


class DbTable(Contract):
    name: str = Field(pattern=r"^[a-z][a-z0-9_]*$")
    is_new: bool
    columns: list[DbColumn] = Field(min_length=1)
    indexes: list[str] = []
    entity: str = Field(description="DataEntity tương ứng trong data dictionary")


class Migration(Contract):
    name: str = Field(pattern=r"^\d{4}_[a-z0-9_]+$")
    up: str = Field(min_length=5)
    down: str = Field(min_length=5, description="Rollback, bắt buộc")
    destructive: bool = Field(description="Xoá cột hoặc bảng đang dùng")


class DataModel(Contract):
    tables: list[DbTable] = Field(min_length=1)
    migrations: list[Migration] = []

    @model_validator(mode="after")
    def _safe(self) -> "DataModel":
        _require_unique([t.name for t in self.tables], "tables")
        bad = [m.name for m in self.migrations if m.destructive]
        if bad:
            raise ValueError(f"Migration không được xoá cột hoặc bảng đang dùng: {bad}")
        return self


class ApiEndpoint(Contract):
    method: Literal["GET", "POST", "PUT", "PATCH", "DELETE"]
    path: str = Field(pattern=r"^/[\w/{}\-.]*$")
    summary: str = Field(min_length=5)
    request: dict[str, str] = Field(default={}, description="field → kiểu và ràng buộc")
    response: dict[str, str] = Field(default={})
    errors: dict[str, str] = Field(default={}, description="mã HTTP → khi nào")
    ac_ids: list[str] = Field(min_length=1)
    is_new: bool = True
    breaking: bool = False


class ApiContract(Contract):
    endpoints: list[ApiEndpoint] = Field(min_length=1)

    @model_validator(mode="after")
    def _unique(self) -> "ApiContract":
        _require_unique([f"{e.method} {e.path}" for e in self.endpoints], "endpoints")
        return self


class DesignUpdate(Contract):
    """A3 update-design: thiết kế mới và việc cần làm với task khi yêu cầu đổi."""

    spec: TechSpec
    tasks_add: list[Task] = []
    tasks_modify: list[Task] = []
    tasks_cancel: list[str] = []
    flag_in_progress: list[str] = Field(default=[], description="Task đang làm, chờ A5 đề xuất lại")
    change_request_tasks: list[Task] = Field(default=[], description="Task mới thay cho task đã Done")


# ---------------------------------------------------------------- nhóm 2: W2 đồng bộ issue, W3 cân tải


class SyncedIssue(Contract):
    issue_number: int = Field(ge=1)
    task_id: str = Field(pattern=TASK_ID)
    action: Literal["update_todo", "flag_in_progress", "new_change_request", "cancel"]
    comment_url: str
    new_issue_number: int | None = Field(default=None, ge=1, description="Issue change request mới, chỉ khi task cũ đã Done")

    @model_validator(mode="after")
    def _cr_has_new_issue(self) -> "SyncedIssue":
        if (self.action == "new_change_request") != (self.new_issue_number is not None):
            raise ValueError(f"#{self.issue_number}: chỉ change request cho task Done mới có issue mới")
        return self


class IssueSyncResult(Contract):
    """W2 flag-affected-issues: issue đã cập nhật theo change request, không bao giờ mở lại issue Done."""

    new_version: int = Field(ge=2)
    synced: list[SyncedIssue] = []
    created: list[PublishedIssue] = Field(default=[], description="Issue mới cho task thêm vào và task change request")


class LoadSnapshot(Contract):
    """Đầu vào W3 rebalance-load: ai nghỉ, task đang ở trạng thái nào."""

    absent: list[str] = []
    statuses: dict[str, str] = Field(description="task_id -> trạng thái: todo, in_progress, in_review, need_test, done")
    max_points: int = Field(default=13, ge=1, description="Ngưỡng point đang giữ, vượt là quá tải")


class LoadMove(Contract):
    task_id: str = Field(pattern=TASK_ID)
    issue_number: int = Field(ge=1)
    from_dev: str
    to_dev: str
    points: int = Field(ge=1)
    reason: Literal["absent", "overload"]

    @model_validator(mode="after")
    def _different(self) -> "LoadMove":
        if self.from_dev == self.to_dev:
            raise ValueError(f"{self.task_id}: chuyển cho chính người đang giữ")
        return self


class RebalanceProposal(Contract):
    """W3 rebalance-load: đề xuất chuyển task Todo cho Lead duyệt, tool không tự áp dụng."""

    moves: list[LoadMove] = []
    load_before: dict[str, int]
    load_after: dict[str, int]
    needs_lead: list[str] = Field(default=[], description="Task không tự chuyển được (đang làm dở hoặc hết người nhận), Lead quyết")
    summary: str = Field(min_length=10)


# ---------------------------------------------------------------- nhóm 3: A4, A5, A6, A7


class TestSuiteUpdate(Contract):
    """A4 update-test-cases: bộ test mới khi AC đổi, kèm danh sách case thêm, sửa, bỏ."""

    __test__ = False
    suite: TestSuite
    added: list[str] = []
    modified: list[str] = []
    removed: list[str] = Field(default=[], description="Case của AC bị bỏ; không còn trong suite")

    @model_validator(mode="after")
    def _consistent(self) -> "TestSuiteUpdate":
        ids = {c.id for c in self.suite.cases}
        if missing := set(self.added + self.modified) - ids:
            raise ValueError(f"case thêm hoặc sửa không có trong suite: {sorted(missing)}")
        if kept := set(self.removed) & ids:
            raise ValueError(f"case đã bỏ vẫn còn trong suite: {sorted(kept)}")
        return self


class RootCause(Contract):
    bug_id: str = Field(pattern=BUG_ID)
    file: str = Field(min_length=3)
    line: int = Field(ge=1)
    function: str = Field(min_length=1)
    why: str = Field(min_length=20, description="Vì sao sai, khớp với bước tái hiện")
    reproduced: bool = Field(description="Đã tái hiện được theo bước trong bug")
    same_pattern: list[str] = Field(default=[], description="Chỗ khác cùng lỗi, dạng file:dòng")


class RootCauseReport(Contract):
    """A5 analyze-root-cause: nguyên nhân gốc của từng bug, dùng cho đề xuất sửa ở H4."""

    task_id: str = Field(pattern=TASK_ID)
    causes: list[RootCause] = Field(min_length=1)


class VersionImpact(Contract):
    """A5 assess-version-impact: tài liệu đổi giữa chừng thì task đang làm bị ảnh hưởng tới đâu."""

    task_id: str = Field(pattern=TASK_ID)
    new_version: int = Field(ge=2)
    verdict: Literal["none", "minor", "rework"]
    diff_refs: list[str] = Field(default=[], description="D-xxx chạm tới AC của task")
    touched_acs: list[str] = []
    code_to_change: list[str] = Field(default=[], description="File hoặc hàm phải đổi")
    reason: str = Field(min_length=10)

    @model_validator(mode="after")
    def _evidence(self) -> "VersionImpact":
        if self.verdict != "none" and not (self.diff_refs and self.touched_acs):
            raise ValueError("Kết luận có ảnh hưởng phải trích D-xxx và AC bị chạm")
        if self.verdict == "rework" and not self.code_to_change:
            raise ValueError("Làm lại thì phải nêu phần code phải đổi")
        return self


class E2ETestResult(Contract):
    """A6 write-e2e-tests: test Playwright cho luồng UI, mỗi bước chụp và khoanh phần tử được kiểm."""

    __test__ = False
    task_id: str = Field(pattern=TASK_ID)
    spec_files: list[str] = Field(min_length=1)
    case_map: dict[str, str] = Field(description="TC id -> tên test e2e")
    screenshot_dir: str = Field(min_length=3)
    uses_fixed_sleep: bool = Field(description="true nếu còn sleep cố định thay vì chờ phần tử")
    commit: str = Field(min_length=7)


class MigrationResult(Contract):
    """A7 write-migration: migration có up và down, đã chạy up, down, up trên DB test."""

    task_id: str = Field(pattern=TASK_ID)
    files: list[str] = Field(min_length=1)
    tables: list[str] = Field(min_length=1)
    up_down_up_passed: bool
    keeps_existing_data: bool
    notes: str = ""

    @model_validator(mode="after")
    def _safe(self) -> "MigrationResult":
        if not self.up_down_up_passed:
            raise ValueError("Migration phải chạy được up, down, up")
        if not self.keeps_existing_data:
            raise ValueError("Migration làm mất dữ liệu cũ, cần Lead quyết trước")
        return self


class SelfFix(Contract):
    file: str
    kind: Literal["debug_log", "dead_code", "naming", "duplicate", "commented_code", "other"]
    note: str = Field(min_length=3)


class SelfReviewResult(Contract):
    """A7 self-review: dev tự soát diff trước khi sub-agent A8 review."""

    task_id: str = Field(pattern=TASK_ID)
    fixed: list[SelfFix] = []
    leftovers: list[str] = Field(default=[], description="Log debug hoặc code comment bỏ còn trong diff, phải trống")
    tests_rerun_passed: bool
    commit: str = Field(min_length=7)


# ---------------------------------------------------------------- nhóm 4: A8, A9, A10


class SecurityFinding(Contract):
    category: Literal["A01-access", "A02-crypto", "A03-injection", "A04-design", "A05-config", "A06-components",
                      "A07-auth", "A08-integrity", "A09-logging", "A10-ssrf", "secret", "pii-log"]
    severity: Literal["blocker", "major", "minor"]
    file: str = Field(min_length=3)
    line: int = Field(ge=1)
    problem: str = Field(min_length=10)
    fix: str = Field(min_length=5)


class SecurityReview(Contract):
    """A8 review-security: sub-agent soát bảo mật của diff, chạy trước review-pull-request."""

    task_id: str = Field(pattern=TASK_ID)
    sensitive_areas: list[str] = Field(default=[], description="Xác thực, phân quyền, thanh toán, dữ liệu cá nhân... mà diff đụng tới")
    findings: list[SecurityFinding] = []
    summary: str = Field(min_length=10)


class WeakTest(Contract):
    test: str = Field(min_length=3, description="file::tên hàm test")
    case_id: Optional[str] = Field(default=None, pattern=TC_ID)
    problem: Literal["no_assert", "always_pass", "mocks_everything", "wrong_expectation", "weak_assert"]
    severity: Literal["blocker", "major", "minor"]
    fix: str = Field(min_length=5)


class TestQualityReview(Contract):
    """A8 review-test-quality: test có thật sự chứng minh AC không."""

    __test__ = False
    task_id: str = Field(pattern=TASK_ID)
    ac_proven: dict[str, str] = Field(description="AC id -> test assert đúng mong đợi của AC đó")
    weak_tests: list[WeakTest] = []
    summary: str = Field(min_length=10)


class BugReportSet(Contract):
    """A9 draft-bug-report: bug viết lại cho tái hiện được, mỗi bug một lỗi, kèm ảnh đã khoanh."""

    task_id: str = Field(pattern=TASK_ID)
    bugs: list[BugReport] = Field(min_length=1)

    @model_validator(mode="after")
    def _unique(self) -> "BugReportSet":
        _require_unique([b.id for b in self.bugs], "bugs")
        missing = [b.id for b in self.bugs if not b.screenshots]
        if missing:
            raise ValueError(f"Bug phải có ảnh đã khoanh: {missing}")
        return self


class BugFixCheck(Contract):
    bug_number: int = Field(ge=1)
    case_id: str = Field(pattern=TC_ID)
    result: Literal["fixed", "still_failing", "blocked"]
    screenshots: list[str] = Field(min_length=1, description="Ảnh đã khoanh chỗ kiểm")
    evidence: str = Field(min_length=3)


class BugFixVerification(Contract):
    """A9 verify-bug-fix: chạy lại case của bug cũ và case hồi quy liên quan."""

    task_id: str = Field(pattern=TASK_ID)
    checks: list[BugFixCheck] = []
    regression_cases: list[str] = Field(default=[], description="Case hồi quy đã chạy lại")
    all_fixed: bool

    @model_validator(mode="after")
    def _consistent(self) -> "BugFixVerification":
        if self.all_fixed != all(c.result == "fixed" for c in self.checks):
            raise ValueError("all_fixed phải đúng khi và chỉ khi mọi bug đã fixed")
        if self.checks and not self.regression_cases:
            raise ValueError("Có bug thì phải chạy lại case hồi quy, không chỉ case của bug")
        return self


class RunEvent(Contract):
    skill_id: str = Field(min_length=3)
    kind: Literal["check_failed", "change_request", "bug_reopened", "escalated"]
    detail: str = Field(min_length=5)
    link: str = Field(min_length=5, description="Link comment, issue hoặc log")
    at: str = Field(description="Thời điểm ISO-8601")


class RunFeedbackLog(Contract):
    """Đầu vào A10: sự kiện từ các lần chạy gần nhất (check fail, Change request ở cổng, bug quay lại)."""

    since: str
    events: list[RunEvent] = Field(min_length=1)


class FeedbackExample(Contract):
    detail: str = Field(min_length=5)
    link: str = Field(min_length=5)


class SkillIssue(Contract):
    skill_id: str = Field(min_length=3)
    pattern: str = Field(min_length=10, description="Lỗi lặp lại, mô tả một câu")
    count: int = Field(ge=2)
    cause: Literal["skill", "client_doc", "unclear"] = Field(description="client_doc thì không sửa skill")
    examples: list[FeedbackExample] = Field(min_length=2)


class SkillFeedback(Contract):
    """A10 analyze-run-feedback: lỗi lặp lại theo từng skill."""

    since: str
    issues: list[SkillIssue] = []


class PatchChange(Contract):
    file: str = Field(description="SKILL.md, skill.yaml hoặc rules/<tên>.md")
    diff: str = Field(min_length=5, description="Unified diff")
    reason: str = Field(min_length=10)
    example_links: list[str] = Field(min_length=1)


class SkillPatch(Contract):
    """A10 propose-skill-patch: đề xuất sửa skill, người sở hữu duyệt ở H10, không tự áp dụng."""

    skill_id: str = Field(min_length=3)
    from_version: str = Field(pattern=r"^\d+\.\d+\.\d+$")
    to_version: str = Field(pattern=r"^\d+\.\d+\.\d+$")
    changes: list[PatchChange] = Field(min_length=1)
    summary: str = Field(min_length=10)

    @model_validator(mode="after")
    def _bumped(self) -> "SkillPatch":
        v = lambda s: tuple(int(x) for x in s.split("."))
        if v(self.to_version) <= v(self.from_version):
            raise ValueError("to_version phải lớn hơn from_version")
        return self


class RegressionResult(Contract):
    """A10 run-skill-regression: chạy skill cũ và mới trên cùng bộ ví dụ, chấm bằng checks của skill."""

    skill_id: str
    from_version: str
    to_version: str
    examples: int = Field(ge=1)
    better: int = Field(ge=0)
    same: int = Field(ge=0)
    worse: int = Field(ge=0)
    worse_examples: list[str] = []

    @model_validator(mode="after")
    def _sum(self) -> "RegressionResult":
        if self.better + self.same + self.worse != self.examples:
            raise ValueError("better + same + worse phải bằng số ví dụ")
        if self.worse != len(self.worse_examples):
            raise ValueError("Phải liệt kê từng ví dụ tệ hơn")
        return self


CONTRACTS: dict[str, type[Contract]] = {
    cls.__name__: cls
    for cls in [
        ProjectConfig, GateDecision, GateContext, GateReviewDraft, DebateContext, DebateTurn, DebateJudgement, DebateVerdict, EvidencePack, DocumentSource, DocumentBundle, ScopeAnalysis, StoryBacklog,
        RequirementsPackage, TechSpec, Task, TaskPlan, PublishedIssue, IssueSet, Assignment,
        AssignmentPlan, ReviewRequest, TestSuite, TestRunResult, TestReport, PostedComment,
        BusinessRuleSet, ClientQuestionList, DataDictionary, ReleasePlan, DocumentDiff, ChangeRequest,
        RequirementsUpdate, DataModel, ApiContract, DesignUpdate, BugIssueSet, ImplementationResult,
        PullRequestRef, ReviewResult, MergeResult, BranchSync, CloseResult, SolutionProposal, TestCodeResult,
        IssueSyncResult, LoadSnapshot, RebalanceProposal,
        TestSuiteUpdate, RootCauseReport, VersionImpact, E2ETestResult, MigrationResult, SelfReviewResult,
        SecurityReview, TestQualityReview, BugReportSet, BugFixVerification, RunFeedbackLog, SkillFeedback, SkillPatch, RegressionResult,
    ]
}


DebateRoundRecord.model_rebuild()
ProjectConfig.model_rebuild()
