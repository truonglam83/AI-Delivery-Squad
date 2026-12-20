"""Schema cho file khai báo skill, agent, workflow, tool, trạng thái.

Đây là lớp kiểm tra thứ nhất (từng file đúng cấu trúc). Lớp thứ hai, kiểm tra chéo
giữa các file, nằm ở `validator.py`.
"""

from __future__ import annotations

from typing import Literal, Optional, Union

from pydantic import BaseModel, ConfigDict, Field, model_validator

Role = Literal["pm", "ba", "lead", "dev", "tester"]
ROLES: tuple[str, ...] = ("pm", "ba", "lead", "dev", "tester")

SLUG = r"^[a-z][a-z0-9]*(-[a-z0-9]+)*$"
SNAKE = r"^[a-z][a-z0-9_]*$"
SEMVER = r"^\d+\.\d+\.\d+$"
CHECK_ID = r"^[A-Z]{2,5}-[A-Z]{2,6}-\d{2}$"


class Spec(BaseModel):
    model_config = ConfigDict(extra="forbid")


# ---------------------------------------------------------------- tools


class ToolSpec(Spec):
    id: str = Field(pattern=r"^[a-z]+\.[a-z_]+$")
    description: str = Field(min_length=5)
    effect: Literal["read", "write"]


class ToolRegistry(Spec):
    tools: list[ToolSpec] = Field(min_length=1)


# ---------------------------------------------------------------- skills


class SkillInput(Spec):
    name: str = Field(pattern=SNAKE)
    contract: str
    required: bool = True
    description: str = Field(min_length=3)


class SkillOutput(Spec):
    contract: str
    description: str = Field(min_length=3)


class SkillStep(Spec):
    id: int = Field(ge=1)
    action: str = Field(min_length=5)


class QualityCheck(Spec):
    id: str = Field(pattern=CHECK_ID)
    description: str = Field(min_length=5)
    severity: Literal["blocker", "major", "minor"]
    method: Literal["schema", "script", "llm"]
    script: Optional[str] = Field(default=None, description="module:function trong src/checks")
    evidence_required: bool = False

    @model_validator(mode="after")
    def _method(self) -> "QualityCheck":
        if self.method == "script" and not self.script:
            raise ValueError(f"{self.id}: method=script cần khai báo script")
        if self.method != "script" and self.script:
            raise ValueError(f"{self.id}: chỉ method=script mới có script")
        if self.method == "llm" and not self.evidence_required:
            raise ValueError(f"{self.id}: check do LLM tự đánh giá bắt buộc evidence_required=true")
        return self


class FailurePolicy(Spec):
    max_attempts: int = Field(ge=1, le=5)
    on_exhausted: Literal["escalate", "fail"]
    escalate_to: Optional[Role] = None

    @model_validator(mode="after")
    def _escalate(self) -> "FailurePolicy":
        if (self.on_exhausted == "escalate") != (self.escalate_to is not None):
            raise ValueError("on_exhausted=escalate cần escalate_to, và ngược lại")
        return self


class SkillSpec(Spec):
    id: str = Field(pattern=SLUG)
    version: str = Field(pattern=SEMVER)
    name: str = Field(min_length=3)
    description: str = Field(min_length=10)
    kind: Literal["llm", "deterministic"]
    inputs: list[SkillInput] = Field(min_length=1)
    output: SkillOutput
    preconditions: list[str] = []
    steps: list[SkillStep] = Field(min_length=1)
    rules: list[str] = []
    knowledge: list[str] = []
    tools: list[str] = []
    checks: list[QualityCheck] = Field(min_length=1)
    definition_of_done: list[str] = Field(min_length=1)
    failure: FailurePolicy
    implementation: Optional[str] = Field(default=None, description="module:function cho skill deterministic")
    model: Optional[Literal["light", "analysis", "worker"]] = Field(
        default=None, description="Ghi đè tầng model của agent cho riêng skill này (vd light: soạn nháp review, soạn bug)")

    @model_validator(mode="after")
    def _shape(self) -> "SkillSpec":
        if [s.id for s in self.steps] != list(range(1, len(self.steps) + 1)):
            raise ValueError("steps phải đánh số liên tục từ 1")
        names = [i.name for i in self.inputs]
        if len(names) != len(set(names)):
            raise ValueError("inputs bị trùng tên")
        if self.kind == "deterministic" and not self.implementation:
            raise ValueError("skill deterministic cần implementation")
        if self.kind == "deterministic" and self.model:
            raise ValueError("skill deterministic không dùng LLM, không khai model")
        if self.kind == "llm" and self.implementation:
            raise ValueError("skill llm không có implementation (engine gọi LLM)")
        if not any(c.method == "schema" for c in self.checks):
            raise ValueError("mỗi skill cần ít nhất một check method=schema (output parse được)")
        return self


# ---------------------------------------------------------------- agents


class AgentSpec(Spec):
    id: str = Field(pattern=SNAKE)
    name: str
    kind: Literal["ai", "worker"]
    persona: str = Field(min_length=10)
    model: Literal["reasoning", "analysis", "worker", "verifier", "light", "none"] = Field(
        description="reasoning: model suy luận mạnh (thiết kế); analysis: phân tích yêu cầu (PM, BA); worker: model thực thi; "
                    "verifier: model KHÁC họ với worker để kiểm tra độc lập; light: model rẻ cho việc soạn chữ; none: worker không dùng LLM")
    access: Literal["read", "write"] = Field(description="read: chỉ được dùng tool effect=read")
    temperature: float = Field(default=0.2, ge=0, le=1)
    triggered_by: Literal["system", "pm", "ba", "lead", "dev", "tester"]
    skills: list[str] = Field(min_length=1)
    tools_allowed: list[str] = []

    @model_validator(mode="after")
    def _kind(self) -> "AgentSpec":
        if (self.kind == "worker") != (self.model == "none"):
            raise ValueError("worker dùng model=none, agent AI phải có model")
        return self


# ---------------------------------------------------------------- statuses


class StatusSpec(Spec):
    statuses: list[str] = Field(min_length=2)
    labels: dict[str, str]
    transitions: list[tuple[str, str]] = Field(min_length=1)

    @model_validator(mode="after")
    def _closed(self) -> "StatusSpec":
        s = set(self.statuses)
        if set(self.labels) != s:
            raise ValueError("labels phải khai báo đủ cho mọi trạng thái")
        for a, b in self.transitions:
            if a not in s or b not in s:
                raise ValueError(f"transition {a}->{b} dùng trạng thái không tồn tại")
        return self


# ---------------------------------------------------------------- workflows


class Route(Spec):
    field: str = Field(description="Tên field trong output (hoặc 'decision' với gate)")
    cases: dict[str, str] = Field(min_length=1)


class AutoWhen(Spec):
    """Checkpoint tự duyệt khi state[state].field thuộc values (ví dụ impact thấp)."""

    state: str
    field: str
    values: list[str] = Field(min_length=1)


class GateAssist(Spec):
    """Agent soạn sẵn nội dung review khi người bấm Check ở cổng; người sửa rồi submit."""

    agent: str
    skill: str
    question: str = Field(min_length=5, description="Cổng này duyệt điều gì, đưa cho agent soạn review")


class Panelist(Spec):
    """Thành viên hội đồng debate. Có `when` thì chỉ được mời khi điều kiện đúng (hội đồng thay đổi theo dữ liệu)."""

    agent: str
    lens: str = Field(min_length=5, description="Góc nhìn phản biện của thành viên này")
    when: Optional[AutoWhen] = Field(default=None, description="Chỉ mời khi state[state].field thuộc values")
    reserve: bool = Field(default=False, description="Dự bị: chỉ vào khi trọng tài mời (invite) ở vòng sau")


DEBATE_CRITIQUE_SKILL = "debate-critique"
DEBATE_JUDGE_SKILL = "debate-judge"


class Node(Spec):
    id: str = Field(pattern=SNAKE)
    type: Literal["skill", "gate", "end", "debate"]
    # skill
    agent: Optional[str] = None
    skill: Optional[str] = None
    bind: dict[str, str] = {}
    writes: Optional[str] = None
    # gate
    # escalation: cổng chỉ hỏi người khi debate trước đó cần người chốt (xem field debate)
    mode: Optional[Literal["trigger", "approval", "checkpoint", "escalation"]] = None
    role: Optional[Role] = None
    actor: Optional[Literal["assignee", "reviewer", "tester", "lead", "any"]] = None  # lead = assignment.lead của task
    shows: list[str] = []
    labels: list[str] = Field(default=[], description="gate: label gắn thêm lên issue khi đang chờ người (vd. blocked), gỡ cùng need: confirm")
    options: list[Literal["approve", "change_request", "reject"]] = []
    assist: Optional[GateAssist] = Field(default=None, description="Bắt buộc cho cổng duyệt: agent soạn review")
    optional_flag: Optional[str] = Field(default=None, description="Tên field ProjectConfig bật/tắt cổng")
    auto_when: Optional[AutoWhen] = Field(default=None, description="Chỉ cho checkpoint: điều kiện agent tự quyết")
    independent_of: list[str] = Field(default=[], description="Node mà skill này kiểm tra độc lập (khác model, chỉ đọc)")
    # GitHub là nguồn sự thật: sau khi node ghi kết quả, engine post nội dung thành comment lên issue hoặc MR
    post_to: Optional[Literal["issue", "pull_request"]] = Field(
        default=None, description="Tên state (issue hoặc pull_request) để engine post kết quả node thành comment")
    # debate: hội đồng agent tranh luận về subject, trọng tài độc lập chấm, engine áp AutonomyPolicy
    subject: list[str] = Field(default=[], description="debate: các state key được đem ra tranh luận")
    question: Optional[str] = Field(default=None, description="debate: hội đồng cần trả lời câu hỏi gì")
    panel: list[Panelist] = Field(default=[], description="debate: thành viên, nói theo thứ tự khai báo")
    judge: Optional[str] = Field(default=None, description="debate: agent trọng tài, không được ngồi trong panel")
    feedback: Optional[Union[str, list[str]]] = Field(default=None, description="debate: state GateDecision (một hoặc nhiều cổng sau), vòng debate lại nghe góp ý mới nhất của người")
    # escalation gate
    debate: Optional[str] = Field(default=None, description="escalation: state DebateVerdict quyết cổng có cần người không")
    # end
    outcome: Optional[Literal["success", "blocked"]] = None
    spawns: Optional[str] = Field(default=None, description="workflow con chạy cho từng issue")
    # flow
    sets_status: Optional[str] = None
    next: Optional[str] = None
    route: Optional[Route] = None
    max_visits: Optional[int] = Field(default=None, ge=1, le=10)
    on_max_visits: Optional[str] = None

    @model_validator(mode="after")
    def _shape(self) -> "Node":
        def forbid(*fields: str) -> None:
            bad = [f for f in fields if getattr(self, f) not in (None, [], {})]
            if bad:
                raise ValueError(f"node {self.id} ({self.type}) không được có {bad}")

        debate_fields = ("subject", "question", "panel", "judge", "feedback")
        if self.type == "skill":
            if not (self.agent and self.skill and self.writes):
                raise ValueError(f"node {self.id}: skill cần agent, skill, writes")
            forbid("mode", "role", "actor", "options", "outcome", "spawns", "optional_flag", "auto_when", "assist",
                   "debate", *debate_fields)
        elif self.type == "debate":
            if not (self.subject and self.question and self.panel and self.judge and self.writes and self.route):
                raise ValueError(f"node {self.id}: debate cần subject, question, panel, judge, writes, route theo outcome")
            if self.route.field != "outcome":
                raise ValueError(f"node {self.id}: debate phải route theo 'outcome'")
            if not self.max_visits:
                raise ValueError(f"node {self.id}: debate cần max_visits (trần số vòng)")
            if self.judge in {p.agent for p in self.panel}:
                raise ValueError(f"node {self.id}: trọng tài '{self.judge}' không được ngồi trong panel")
            if all(p.reserve or p.when for p in self.panel):
                raise ValueError(f"node {self.id}: panel cần ít nhất một thành viên luôn có mặt")
            forbid("agent", "skill", "bind", "mode", "role", "actor", "options", "outcome", "spawns",
                   "optional_flag", "auto_when", "assist", "independent_of", "debate")
        elif self.type == "gate":
            if not (self.mode and self.role and self.actor):
                raise ValueError(f"node {self.id}: gate cần mode, role, actor")
            forbid("agent", "skill", "bind", "outcome", "spawns", "independent_of", *debate_fields)
            if (self.mode == "escalation") != (self.debate is not None):
                raise ValueError(f"node {self.id}: field debate bắt buộc với mode escalation và chỉ dùng cho escalation")
            if self.mode in ("approval", "checkpoint", "escalation"):
                if not self.options or not self.writes or not self.route:
                    raise ValueError(f"node {self.id}: cổng duyệt cần options, writes, route theo decision")
                if self.assist is None:
                    raise ValueError(f"node {self.id}: cổng duyệt cần assist (agent soạn review khi bấm Check)")
                if (self.mode == "checkpoint") != (self.auto_when is not None):
                    raise ValueError(f"node {self.id}: auto_when bắt buộc với checkpoint và chỉ dùng cho checkpoint")
            else:
                # trigger: optional_flag=false thì engine tự bấm Run (task tự chạy, không chờ người)
                forbid("options", "writes", "route", "auto_when", "assist", "post_to")
        else:
            if not self.outcome:
                raise ValueError(f"node {self.id}: end cần outcome")
            forbid("agent", "skill", "bind", "writes", "mode", "role", "actor", "next", "route",
                   "max_visits", "on_max_visits", "optional_flag", "auto_when", "independent_of", "assist", "post_to",
                   "debate", *debate_fields)
        if self.type != "end" and bool(self.next) == bool(self.route):
            raise ValueError(f"node {self.id}: cần đúng một trong next hoặc route")
        if bool(self.max_visits) != bool(self.on_max_visits):
            raise ValueError(f"node {self.id}: max_visits và on_max_visits đi cùng nhau")
        return self

    def targets(self) -> list[str]:
        out = []
        if self.next:
            out.append(self.next)
        if self.route:
            out.extend(self.route.cases.values())
        if self.on_max_visits:
            out.append(self.on_max_visits)
        return out


class WorkflowSpec(Spec):
    id: str = Field(pattern=SNAKE)
    version: str = Field(pattern=SEMVER)
    description: str = Field(min_length=10)
    scope: Literal["project", "issue"]
    state: dict[str, str] = Field(min_length=1, description="state key → contract")
    inputs: list[str] = Field(min_length=1, description="state key có sẵn khi bắt đầu")
    initial_status: Optional[str] = None
    start: str
    nodes: list[Node] = Field(min_length=2)

    @model_validator(mode="after")
    def _unique(self) -> "WorkflowSpec":
        ids = [n.id for n in self.nodes]
        if len(ids) != len(set(ids)):
            raise ValueError("node id bị trùng")
        return self

    def node(self, node_id: str) -> Node:
        return next(n for n in self.nodes if n.id == node_id)
