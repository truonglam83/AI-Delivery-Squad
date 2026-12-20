# Engine: phần chạy workflow

Tài liệu này ghi lại engine là gì, vì sao còn thiếu, thiết kế đã chốt và thứ tự làm. Đọc cùng [`SKILL_SYSTEM.md`](SKILL_SYSTEM.md) (cách khai báo agent, skill, workflow) và [`DECISIONS.md`](DECISIONS.md) (mọi quyết định đã chốt).

Cập nhật: 2026-12-13.

## 1. Engine là gì

Anh em hay hỏi "đã có YAML, có Claude Agent SDK rồi thì thiếu gì?". So sánh với quay phim:

| Vai | Trong hệ thống | Trạng thái |
|---|---|---|
| **Kịch bản**: cảnh nào ai diễn, diễn thế nào, cảnh nào sếp phải duyệt | `agents/`, `skills/`, `workflows/`, contract, check | Đã xong |
| **Diễn viên**: được gọi ra thì diễn đúng một cảnh | Claude (qua API hoặc Agent SDK), worker Python | Có sẵn, chỉ cần gọi |
| **Đạo diễn**: cầm kịch bản, gọi diễn viên, kiểm cảnh đạt chưa, chuyển cảnh, hô dừng chờ sếp duyệt | **Engine** (`src/engine/`) | **Bước 1 xong** (tập dượt với agent giả), xem mục 6 |

Hôm nay với một file docx:

1. Đọc docx ra Markdown: chạy được (`src/workers/ingest.py`).
2. In prompt hoàn chỉnh cho A1: chạy được (`python -m src.registry prompt pm analyze-scope`).
3. Gửi prompt cho Claude, nhận câu trả lời: chưa có code.
4. Kiểm câu trả lời đúng contract và check: có hàm, chưa ai gọi.
5. Đọc workflow biết bước tiếp theo, gọi agent kế tiếp: chưa có code.
6. Tới cổng thì dừng, báo người, đợi bấm rồi chạy tiếp: chưa có code.

Engine là đoạn nối các mảnh đó lại, chạy tự động từ đầu tới cuối.

## 2. Engine chạy thế nào

Một vòng lặp:

```
run = tạo_run("project", input={tài liệu, dự án})
node = workflow.start
while node không phải end:
    if node là skill LLM:
        prompt = ghép_prompt(agent, skill, state)
        output = gọi_Claude(prompt)               # Claude API hoặc Agent SDK
        kiểm_contract_và_check(output)            # sai thì chạy lại theo failure của skill
    elif node là worker:
        output = gọi_hàm_python(state)            # implementation trong skill.yaml
    elif node là cổng:
        A8 soạn sẵn nhận xét (assist)
        lưu_state(); báo_người_duyệt(); DỪNG       # chờ bao lâu cũng được
        # người bấm Approve / Change request / Reject thì chạy tiếp từ đây
    lưu output vào state; post lên GitHub nếu node có post_to; đổi label theo sets_status
    node = bước_tiếp_theo(node, output)           # next hoặc route, đếm max_visits
node end có spawns: mỗi issue tạo một run workflow task
```

State của mỗi run được lưu sau từng node, nên run dừng ở cổng nhiều ngày rồi chạy tiếp đúng chỗ.

## 3. Thiết kế đã đề xuất: hai tầng

| Tầng | Lo việc gì | Dùng gì |
|---|---|---|
| Ngoài: điều phối | Đi theo YAML, lưu state, dừng ở cổng, đếm vòng, spawn run task, post GitHub | **LangGraph** (đã có trong `requirements.txt`): đồ thị trạng thái, checkpointer SQLite, `interrupt` để dừng ở cổng |
| Trong: một bước của agent | Suy nghĩ, đọc và sửa code, chạy test, gọi sub-agent | **Claude API** cho skill chỉ cần JSON; **Claude Agent SDK** cho agent cần tool (A5, A6, A7, A9); Gemini cho verifier khác họ |

Vì sao không để một agent SDK tự đọc YAML rồi điều phối hết: LLM có thể bỏ qua cổng duyệt, đi sai nhánh, và một phiên SDK không treo chờ người qua ngày được. Những thứ cần chắc chắn nhất (cổng, số vòng, GitHub) phải do code điều khiển.

Agent SDK làm được: vòng tool, sub-agent song song, giới hạn độ sâu sub-agent, số chạy cùng lúc, ngân sách tiền. Không làm: đi theo workflow, chờ người nhiều ngày, lưu state nhiều run, kiểm contract, GitHub.

## 4. Dynamic agent và agent team

- **Dynamic agent:** engine tạo `AgentDefinition` lúc chạy từ `agents/*.yaml` và skill, không viết cứng. Mọi dự án dùng chung bộ agent và skill; muốn đổi model, rule, thêm skill thì sửa YAML một lần cho mọi dự án sau. Tech Lead có thể xin thêm agent chuyên môn từ danh mục mẫu. Mọi agent sinh ra lúc chạy đều qua validator: quyền không rộng hơn mẫu, model kiểm tra khác model code.
- **Sub-agent:** A8 soát bảo mật và chất lượng test ngay trong một lượt review; A7 chia task lớn theo AC; A9 mỗi test case một runner; A1 và A2 debate. Giới hạn đề xuất: 1 tầng sub-agent, 5 chạy cùng lúc, có ngân sách tiền mỗi task.
- **Agent team:** [agent teams của Claude Code](https://code.claude.com/docs/en/agent-teams) đang là thử nghiệm và chỉ chạy trong phiên Claude Code tương tác, không chạy qua Agent SDK hay headless, nên không dùng làm engine trên server. Squad làm "team" theo cùng mô hình nhưng tự quản:

| Agent team của Claude Code | Squad |
|---|---|
| Team lead | Engine và Lead của task |
| Task list chung, tự nhận việc | GitHub issue, W3 chia việc, task tự chạy |
| Mailbox giữa agent | Comment trên issue và MR (`post_to`) |
| Hook chặn khi xong việc | Check của skill và cổng người duyệt |

Nguồn: [Agent SDK subagents](https://code.claude.com/docs/en/agent-sdk/subagents), [Agent teams](https://code.claude.com/docs/en/agent-teams).

## 5. Ví dụ một task đi qua flow

Issue #12 "[TASK-003] Tính thuế theo bậc". Dev An, reviewer Chi, Lead Lan, tester Bình. [LangGraph] = điều phối, [SDK] = agent Claude, [Worker] = code Python, [Hội đồng] = node debate, [Người].

**Thứ hai 9:00** (ngay sau khi flow dự án tạo issue)
1. [LangGraph] Tạo run cho #12, node đầu `design_tests`. [SDK] A4 viết 6 test case dạng spec, comment lên #12.
2. [LangGraph] `dev_run` tự qua (`manual_task_start: false`). [SDK] A5 chỉ đọc code, đề xuất sửa `app/tax/brackets.py` và thêm migration.
3. [Hội đồng] `debate_solution` vòng 1: Tech Lead phản đối vì thiếu index cho cột bậc thuế (blocker); QA đồng ý; Review Agent vào vì impact cao, không có điểm chặn; A5 nhận điểm của Tech Lead. Moderator: revise.
4. [SDK] A5 sửa đề xuất. [Hội đồng] vòng 2: mọi người đồng ý, Moderator consensus, tin cậy 0.86, rủi ro medium. H4 tự qua, biên bản debate được comment lên #12.

**Thứ hai 11:00**

5. [SDK] A4 thêm case hồi quy; A6 viết test, test đỏ; A7 code tới khi xanh; A8 một lượt AI review (gồm bảo mật, chất lượng test) PASSED.
6. [Worker] W2 mở MR vào `develop`, assign An, add Chi làm reviewer.
7. [Hội đồng] `debate_code`: Review Agent chỉ ra một chỗ làm tròn sai (blocker), Dev Agent nhận; Moderator revise. [SDK] A7 tự sửa, push cùng MR. Vòng 2 consensus. H6 tự qua. [Worker] W2 kéo `develop` mới nhất vào branch (chưa merge), assign Bình, label "Need test".

**Thứ hai 14:00**

8. [LangGraph] `tester_run` tự qua. [SDK] A9 pull branch (đã bằng `develop`), chạy app, 7 case, chụp ảnh khoanh chỗ kiểm. 1 case fail.
9. [Hội đồng] `debate_test`: QA Runner, Dev và QA Designer vào vì có case fail. Dev chỉ ra case TC-005 viết sai mong đợi so với AC-004; QA Designer đồng ý một phần. Moderator escalate: "cần người chốt AC-004 nói gì". #12 gắn `need: confirm`, **Bình được mention trên GitHub ở H8**, kèm lý do và biên bản.
10. [Người] Bình xác nhận đó là bug thật (Change request). [SDK] A9 viết bug kèm ảnh, [Worker] W2 tạo bug #31, [SDK] A5 tìm nguyên nhân gốc. A7 sửa ngay trên branch của task, push lên cùng MR (link #31); các hội đồng tự chốt.

**Thứ ba**

11. Lần test sau pass hết, hội đồng test consensus, H8 tự qua. [Worker] W4 xuất xlsx có ảnh, gom **evidence** (MR, commit, test, ảnh, xlsx, `evidence.json`), đẩy lên branch `evidence/TASK-002`, post link lên #12. Lan được mention ở **H11**, mở trang **Duyệt evidence**, xem link rồi approve. W2 đóng #31 trước, #12 sau cùng.

Cả task có hai lần người được gọi: bước 9 (hội đồng không tự chốt) và H11 (Lead duyệt evidence, luôn luôn). Cách cũ có 5 lần chờ: H3, H4, H6, H7, H8.

## 6. Thứ tự làm

Mỗi bước xong đều chạy thử được.

| # | Bước | Làm gì | Xong thì thấy gì |
|---|---|---|---|
| 1 ✅ | Đạo diễn tập dượt | Dựng đồ thị LangGraph từ YAML; agent giả trả dữ liệu mẫu trong `SKILL.md`; lưu state SQLite; lệnh CLI | `python -m src.engine demo` in từng bước, dừng ở cổng, duyệt bằng lệnh rồi chạy tiếp tới Done |
| 2 | Diễn viên thật cho bước suy nghĩ | A1 tới A5, A8 gọi Claude thật; check sai thì chạy lại, hết lượt thì escalate | Đưa tài liệu mẫu trong `samples/` vào, nhận story, task, test case thật, dừng ở H1 |
| 3 | GitHub thật | Client REST theo `GitHubClient`: issue, label, comment, MR, merge; `post_to`, `sets_status` | Issue và comment "Dear @…" trên repo thử |
| 4 | Agent viết và chạy code | Worktree mỗi task; A6, A7, A9 chạy Agent SDK trong đó, tool theo `tools_allowed` | MR có code và test thật, file xlsx có ảnh |
| 5 | Log cho vòng học | Mỗi node ghi `RunEvent`; output được duyệt lưu vào `skills/<id>/examples/` | A10, W5, H10 chạy được |
| 6 | Nối UI | `server/` FastAPI theo [`project-api.md`](project-api.md); `web/` chuyển mock sang http | Bấm Run và duyệt trên giao diện |

Sau đó chạy thử một project thật nhỏ (repo riêng, tài liệu tính thuế, 3 đến 5 task) để lấy dữ liệu sửa skill.

## 6b. Bước 1 đã có gì (chạy thử ngay)

```bash
pip install -r requirements.txt
python -m src.engine demo                      # flow project trên tài liệu mẫu, dừng ở H1
python -m src.engine runs                      # các run và trạng thái
python -m src.engine decide <run_id> approve   # duyệt cổng, chạy tiếp tới cổng sau
python -m src.engine decide <run_id> change_request --comment "Thiếu AC cho thu nhập âm"
python -m src.engine decide <run_id> run       # cổng Run (dev, tester bấm nhận việc)
python -m src.engine status <run_id> --all     # toàn bộ lịch sử của run
python -m src.engine show <run_id> solution    # xem JSON một kết quả
```

Run project duyệt xong H1 và H2 sẽ tự mở một run `task` cho mỗi issue. State lưu ở `.runs/engine.sqlite`, tắt máy mở lại vẫn chạy tiếp được.

| File | Việc |
|---|---|
| `src/engine/graph.py` | Mỗi node YAML thành một node LangGraph. Node skill: lấy input theo `bind`, gọi runner, kiểm contract và check script, ghi `writes`, đi theo `route`/`next`, đổi `sets_status`, ghi comment `post_to`. Node cổng: tắt theo `optional_flag`, tự duyệt theo `auto_when`, A8 soạn review (`assist`), rồi `interrupt` chờ người. `max_visits` quá thì chuyển `on_max_visits`; cổng H9 duyệt tiếp tục thì đếm lại vòng |
| `src/engine/core.py` | Tạo run, chạy tới cổng, nhận quyết định, sinh run con, lưu SQLite |
| `src/engine/runners.py` | `FakeSkillRunner` (agent giả). `fake-happy` chỉnh để PM/BA đồng thuận và AI review đạt, đi thẳng tới Done; `fake` dùng nguyên mẫu nên thấy vòng lặp và escalate |
| `src/engine/samples.py` | Đọc "Đầu ra mẫu" trong `SKILL.md`, điền chỗ viết tắt "…" bằng mẫu của skill khác |
| `tests/test_engine.py` | Đường suôn sẻ tới Done, Change request quay lại, vượt vòng, cổng tắt, state còn sau khi khởi động lại |

**Giới hạn của bước 1:** agent giả trả dữ liệu mẫu viết rời cho từng skill nên các check vẫn báo lỗi (ví dụ test case tham chiếu AC không có trong task). Đó là check đang chạy đúng; dữ liệu sẽ khớp khi có LLM thật ở bước 2. Comment `post_to` chỉ ghi vào lịch sử run, chưa post lên GitHub (bước 3). Check có lỗi blocker chưa chạy lại skill (bước 2 thêm, vì agent giả chạy lại cũng ra như cũ).

## 6c. Từ màn hình tới kết quả

**Đã có `server/` (bản demo với agent giả).** Chạy thử:

```bash
pip install -r requirements.txt
uvicorn server.app:app --port 8080                 # lần đầu tự chạy flow dự án, tạo issue #12, #13
cd web && npm ci && npm run dev  # mở http://localhost:5173
```

Với agent giả, mọi hội đồng đồng thuận nên #12, #13 tự chạy tới H11 ngay khi server bật và chờ Lead duyệt evidence. Mở issue để xem sơ đồ, biên bản từng hội đồng và evidence. Muốn thử các cổng người: trong `config/project.demo.yaml` đặt `manual_task_start: true` (dev bấm Run) hoặc thêm cổng vào `autonomy.always_human`, rồi xoá `.runs/server.sqlite` và chạy lại.

Ảnh dưới chụp từ flow cũ (dev bấm Run, dừng ở H4); giờ chỉ thấy cảnh này khi bật `manual_task_start` và `always_human: [g_solution_review]`.

![Bấm Run trên UI, engine chạy A5 rồi dừng ở H4 chờ Lan](img/server-demo.png)

Chế độ local này không ghi GitHub thật và chưa có preview, đổi reviewer (hai việc này chỉ bản demo `npm run dev:demo` mô phỏng). Flow dự án mẫu tự duyệt H1, H2 lúc khởi tạo cho có sẵn issue (`ADS_AUTO_APPROVE_PROJECT`, mặc định bật khi dùng agent giả); khi PM tải tài liệu trên UI, H1, H2 dừng ở My Tasks nếu hội đồng gọi người. Dữ liệu local nằm chung `.runs/server.sqlite`: đổi file dự án thì xoá file này rồi chạy lại.

```mermaid
sequenceDiagram
    autonumber
    actor Dev as Dev An (trình duyệt)
    participant Web as Web UI (web/)
    participant API as Server API (server/, FastAPI)
    participant Eng as Engine (src/engine, LangGraph)
    participant DB as SQLite (.runs/engine.sqlite)
    participant Ag as Agent (A5, A6, A7, A8)
    participant GH as GitHub
    actor Lead as Lead Lan

    Note over Eng: Flow dự án xong, engine mở run cho #12 và chạy luôn (không chờ dev bấm Run)
    Eng->>Ag: A5 propose-solution (task, spec, test case)
    Ag-->>Eng: SolutionProposal (JSON)
    Eng->>GH: Comment hướng xử lý lên issue, label In progress
    loop Hội đồng debate_solution, mỗi vòng
        Eng->>Ag: Tech Lead, QA, (Review nếu impact cao), A5 bảo vệ: debate-critique
        Eng->>Ag: Moderator: debate-judge
        Eng->>Eng: Áp luật autonomy (vòng, tin cậy, rủi ro, phản đối)
    end
    Eng->>GH: Comment biên bản debate
    Eng->>DB: Hội đồng gọi người: dừng ở H4 (interrupt), kèm lý do
    Eng-->>API: Đang chờ g_solution_review, người chốt: lan
    API-->>Web: SSE snapshot: sơ đồ sáng tới H4, hiện lý do
    Web-->>Dev: "Hội đồng chưa tự chốt được, chờ Lead"

    Lead->>Web: Mở "Việc cần duyệt", đọc lý do và biên bản, bấm Check
    Web->>API: GET /issues/12/run
    API-->>Web: Bản review A8 soạn sẵn
    Lead->>Web: Sửa Nội dung, bấm Submit (Approve)
    Web->>API: POST /issues/12/gates/g_solution_review {approve, lan, comment}
    API->>Eng: decide(run, "approve", actor=lan)
    Eng->>GH: Comment nhận xét của Lead
    loop Mỗi bước tới cổng tiếp theo
        Eng->>Ag: A6 viết test → A7 code → A7 tự review → A8 soát
        Ag-->>Eng: Kết quả từng bước
        Eng->>DB: Lưu state sau mỗi bước
        Eng-->>API: SSE: bước nào đang chạy
        API-->>Web: Sơ đồ sống cập nhật
    end
    Eng->>GH: Mở MR, assign An, add reviewer Chi
    Eng->>Ag: Hội đồng debate_code (Tech Lead, Review, Dev bảo vệ; Moderator)
    Eng->>DB: Đồng thuận: H6 tự qua; không đồng thuận: dừng ở H6, mention Chi trên GitHub
    API-->>Web: Chi chỉ thấy MR trong "Việc cần duyệt" khi hội đồng gọi
    Eng->>GH: Kéo develop mới nhất vào branch (chưa merge), assign tester
    Eng->>Ag: A9 chạy test trên branch đó
    Eng->>GH: Kiểm branch tụt develop? Tụt: Change request trên MR, quay lại cập nhật MR
    Eng->>Ag: Hội đồng debate_test
    Eng->>GH: Đẩy evidence lên branch evidence/TASK-xxx, comment link, mention Lead
    Lead->>Web: Trang "Duyệt evidence": mở link, approve một hoặc nhiều task
    Web->>API: POST /issues/12/gates/g_evidence {approve, lan}
    API->>Eng: decide(run, "approve") → kiểm tụt develop, chờ CI xanh, merge MR → đóng bug, rồi đóng issue gốc, label Done
```

Tóm tắt từng tầng:

| Tầng | Làm gì | Không làm gì |
|---|---|---|
| Web | Hiện việc cần duyệt, sơ đồ sống, nút Run/Check/Submit | Không giữ state, không quyết bước tiếp |
| Server API | Kiểm đúng người được chờ (`waitingFor`), chuyển nút bấm thành `engine.decide`, đẩy SSE | Không chứa logic flow |
| Engine | Đọc YAML, gọi agent, kiểm kết quả, chọn bước tiếp, dừng ở cổng | Không vẽ UI |
| SQLite | Giữ state từng run, dừng nhiều ngày vẫn chạy tiếp được | |
| Agent | Làm đúng một skill, trả JSON theo contract | Không biết bước trước bước sau |
| GitHub | Nguồn sự thật: issue, label, comment, MR | |

## 6d. Chạy thật lần đầu

Bảy bước chuẩn bị đã xong (đều test bằng Claude giả, GitHub giả):

| Bước | Có gì | File |
|---|---|---|
| 1 | Runner gọi Claude cho agent trả JSON, sửa JSON sai contract, chạy lại khi check báo blocker | `src/engine/llm.py`, `config/models.yaml` |
| 2 | Ghi token, chi phí từng bước; chạm trần thì dừng ở cổng `budget_limit` chờ duyệt | `src/engine/graph.py` |
| 3 | Ước tính chi phí trước khi chạy | `python -m src.engine estimate --docs <file...>` |
| 4 | Worker ghi GitHub thật (issue, label, comment, PR, merge) | `src/engine/runners.py`, `src/mcp_gateway/github_rest.py` |
| 5 | Agent viết code (A6, A7, A9) chạy qua Claude Agent SDK, mỗi task một worktree, tool qua lớp MCP | `src/engine/agent_sdk.py`, `src/mcp_gateway/connect.py` |
| 6 | Duyệt H1, H2 trên UI (xem kết quả, sửa nháp, Approve / Change request) | `web/src/components/ProjectGate.tsx` |
| 7 | Kiểm tra trước khi chạy, không tốn token | `python -m src.engine preflight [--online]` |

![Duyệt H1 trên UI](img/project-gate-h1.png)

**Cần chuẩn bị:**

1. Đăng nhập Anthropic: `ant auth login` (hoặc đặt `ANTHROPIC_API_KEY`).
2. Một repo **private** để chạy thử, có branch `develop`, và một clone của repo đó trên máy.
3. GitHub token có quyền issues, pull requests, contents cho repo đó.
4. Trần chi phí mỗi run, ví dụ 15 USD.
5. Hai, ba tài liệu yêu cầu thật (docx, xlsx, md).

**Lệnh** (cách chính là đăng nhập GitHub, repo và thành viên lấy từ `ADS_PROJECT_FILE`: xem mục B của [GETTING_STARTED.md](GETTING_STARTED.md) và đoạn cuối mục này. Cách dưới đây chạy không đăng nhập, repo đặt bằng biến môi trường; `GITHUB_REPO` phải trùng `repo` trong file dự án):

```bash
export ADS_PROJECT_FILE=config/project.yaml   # tên, repo, thành viên của dự án
export GITHUB_REPO=<owner>/<repo-thu> GITHUB_TOKEN=<token>
export ADS_REPO_DIR=/duong/dan/clone ADS_BUDGET_USD=15
export ADS_DOCS=/duong/dan/yeu_cau.docx,/duong/dan/user_stories.xlsx
export ADS_RUNNER=claude ADS_AUTO_APPROVE_PROJECT=0

python -m src.engine estimate --docs ${ADS_DOCS//,/ }   # xem trước chi phí
python -m src.engine preflight --online                 # phải ra "Sẵn sàng chạy thật."
uvicorn server.app:app --port 8080                      # server từ chối chạy nếu thiếu trần chi phí
cd web && npm run dev                # mở http://localhost:5173
```

**Thao tác git khi chạy thật** (`ADS_RUNNER=claude`, token của PM đăng nhập đầu tiên, hoặc `GITHUB_TOKEN`):

| Lúc | Trên GitHub |
|---|---|
| PM đăng nhập lần đầu | Tạo label hệ thống (status, type, severity, doc-changed, change-request), tạo branch `develop` từ branch mặc định nếu chưa có. Server clone repo vào `.runs/repos/<repo>` |
| PM chạy flow dự án, hội đồng kế hoạch chốt (H2 khi cần) | Tạo issue `[TASK-xxx]` label `status: Todo`, `type: task`; assign dev (reviewer, tester, lead ghi trong issue và gắn vào PR, issue khi tới lượt) |
| Task bắt đầu (tự chạy, hoặc dev bấm Run nếu bật `manual_task_start`) | Tạo branch `task/TASK-xxx` từ `develop` và push ngay; agent code, commit, push trên branch đó |
| Mỗi bước | Comment kết quả lên issue/PR; đổi label status theo `workflows/statuses.yaml` |
| Mở MR | Kéo `develop` mới nhất vào branch trước (GitHub merge API; xung đột thì A7 tự gộp). PR `task/TASK-xxx → develop`, `Refs #issue`, assign dev, request review người khác |
| Task dừng chờ người | Label `need: confirm`, comment mention người cần chốt (cổng H6 mention cả trên MR) |
| Hội đồng code review chốt (H6 khi cần) | **Chưa merge.** Kéo `develop` mới nhất vào branch, assign tester, label `status: Need test` |
| Trước debate kết quả test | So branch với `develop`: tụt thì comment **Kết quả: Change request** lên MR, task quay lại bước cập nhật MR, review và test lại |
| Hội đồng test chốt bug thật (H8 khi cần) | Tạo issue `type: bug`, `severity: …`, link issue gốc; issue gốc về In progress; sửa trên cùng MR của task (MR link tới bug) |
| Pass hết | Đẩy evidence lên branch `evidence/TASK-xxx`, comment link, chờ Lead duyệt ở H11 |
| Lead approve H11 | So branch với `develop` lần nữa (tụt thì Change request, quay lại cập nhật MR), chờ CI xanh rồi squash merge (CI đỏ: comment check đỏ, A7 sửa cùng MR). Đóng bug còn mở trước, đóng issue gốc sau cùng, label `status: Done` |

Claude thật chạy nền: bấm chạy hay chốt cổng thì UI trả lời ngay, run hiện "Agent đang chạy…" tới khi xong bước.

Muốn đăng nhập GitHub thật: tạo OAuth App (callback `http://localhost:5173/api/auth/github/callback`), đặt thêm `GITHUB_CLIENT_ID`, `GITHUB_CLIENT_SECRET` cho server, đặt `ADS_PROJECT_FILE` trỏ tới file dự án (repo thật, `members` viết bằng GitHub login). Chi tiết ở `web/README.md`.

![Đăng nhập GitHub](img/login-github.png)
![Repo & thành viên: dự án lấy từ file cấu hình, PM sửa role](img/project-settings.png)

Trong dự án: Mai (PM) tải tài liệu và bấm chạy. Các hội đồng tự debate; Mai chỉ chốt H1, Lan chỉ chốt H2 khi hội đồng gọi. Engine tạo issue, task tự chạy. Run chỉ dừng khi một hội đồng cần người chốt, ở H11 (Lead duyệt evidence), ở H9, hoặc ở `budget_limit` nếu chạm trần.

`preflight --online` chỉ gọi API miễn phí: `models.retrieve` của Anthropic và đọc repo, branch trên GitHub. Không gọi model sinh chữ.

## 7. Điểm còn chờ quyết

- Chỗ chạy thử: repo thử mới với tài liệu mẫu (đề xuất) hay hệ thống thật.
- Verifier dùng Gemini như đã chốt, hay Claude bản khác cho đơn giản giai đoạn đầu.
- Ngân sách tiền LLM mỗi task khi chạy thử.
- Engine chạy ở đâu khi chạy thật: máy cá nhân, server riêng hay container cloud.
