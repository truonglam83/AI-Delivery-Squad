# Agent và skill

File này sinh tự động từ `agents/`, `skills/`, `workflows/` bằng `python -m src.registry catalog > docs/AGENTS_AND_SKILLS.md`. Sửa YAML rồi chạy lại, không sửa tay.

Tổng: 16 agent, 54 skill, 5 workflow.

## Bảng agent

| Mã | Agent | Model | Quyền | Skill |
|---|---|---|---|---|
| A1 | PM Agent (`pm`) | Phân tích (PM, BA) | Đọc | [analyze-scope](#analyze-scope), [draft-client-questions](#draft-client-questions), [consolidate-requirements](#consolidate-requirements), [plan-release](#plan-release), [compare-versions](#compare-versions), [debate-critique](#debate-critique) |
| A2 | BA Agent (`ba`) | Phân tích (PM, BA) | Đọc | [extract-business-rules](#extract-business-rules), [write-user-stories](#write-user-stories), [build-data-dictionary](#build-data-dictionary), [revise-user-stories](#revise-user-stories), [update-requirements](#update-requirements), [debate-critique](#debate-critique) |
| A3 | Tech Lead Agent (`tech_lead`) | Suy luận (thiết kế) | Đọc | [design-solution](#design-solution), [design-data-model](#design-data-model), [design-api-contract](#design-api-contract), [breakdown-tasks](#breakdown-tasks), [update-design](#update-design), [debate-critique](#debate-critique) |
| A4 | QA Designer Agent (`qa_designer`) | Thực thi | Đọc | [design-test-cases](#design-test-cases), [design-regression-cases](#design-regression-cases), [update-test-cases](#update-test-cases), [debate-critique](#debate-critique) |
| A5 | A5 Solution Agent (`solution`) | Suy luận (thiết kế) | Đọc | [propose-solution](#propose-solution), [analyze-root-cause](#analyze-root-cause), [assess-version-impact](#assess-version-impact), [debate-critique](#debate-critique) |
| A6 | Test Writer Agent (`test_writer`) | Thực thi | Ghi | [write-tests](#write-tests), [write-bug-repro-test](#write-bug-repro-test), [write-e2e-tests](#write-e2e-tests) |
| A7 | Dev Agent (`dev`) | Thực thi | Ghi | [implement-task](#implement-task), [write-migration](#write-migration), [self-review](#self-review), [update-implementation](#update-implementation), [debate-critique](#debate-critique) |
| A8 | Review Agent (`reviewer`) | Verifier (khác họ) | Đọc | [review-pull-request](#review-pull-request), [review-security](#review-security), [review-test-quality](#review-test-quality), [draft-gate-review](#draft-gate-review), [debate-critique](#debate-critique) |
| A9 | QA Runner Agent (`qa_runner`) | Verifier (khác họ) | Đọc | [execute-tests](#execute-tests), [draft-bug-report](#draft-bug-report), [verify-bug-fix](#verify-bug-fix), [debate-critique](#debate-critique) |
| A10 | A10 Skill Coach (`skill_coach`) | Suy luận (thiết kế) | Đọc | [analyze-run-feedback](#analyze-run-feedback), [propose-skill-patch](#propose-skill-patch) |
| W1 | W1 Ingestor (`ingestor`) | Không dùng LLM | Đọc | [ingest-documents](#ingest-documents), [diff-documents](#diff-documents) |
| W2 | W2 GitHub Sync (`github_sync`) | Không dùng LLM | Ghi | [publish-issues](#publish-issues), [open-pull-request](#open-pull-request), [sync-branch](#sync-branch), [check-branch-fresh](#check-branch-fresh), [merge-pull-request](#merge-pull-request), [publish-bugs](#publish-bugs), [close-issue](#close-issue), [flag-affected-issues](#flag-affected-issues) |
| W3 | W3 Assigner (`assigner`) | Không dùng LLM | Ghi | [assign-work](#assign-work), [rebalance-load](#rebalance-load) |
| W4 | W4 Test Report (`test_reporter`) | Không dùng LLM | Ghi | [export-test-report](#export-test-report), [build-evidence-pack](#build-evidence-pack) |
| W5 | W5 Skill Regression (`skill_regression`) | Không dùng LLM | Đọc | [run-skill-regression](#run-skill-regression) |
|  | Debate Moderator (`moderator`) | Verifier (khác họ) | Đọc | [debate-judge](#debate-judge) |

## A1 PM Agent

Lead PM giữ phạm vi và giá trị kinh doanh. Khó tính với scope creep, không bàn kỹ thuật.

- File: `agents/pm.yaml`
- Model: Phân tích (PM, BA), quyền chỉ đọc
- Tool được dùng: `docs.read`, `github.read_issue`

### analyze-scope

**Phân tích phạm vi** · v1.0.0 · LLM

PM đọc tài liệu, chốt mục tiêu, danh sách yêu cầu in-scope có ưu tiên MoSCoW, out-of-scope, giả định, rủi ro và câu hỏi mở.

**Mục tiêu:** Trả lời hai câu hỏi: dự án phải làm gì, và không làm gì. Đây là nền cho mọi bước sau, nên mỗi yêu cầu phải truy được về câu chữ trong tài liệu.

- **Đầu vào:** `documents` (DocumentBundle), `project` (ProjectConfig)
- **Đầu ra:** `ScopeAnalysis`: Phạm vi đã phân tích
- **Điều kiện:** documents.markdown không rỗng
- **Dùng ở:** `project#analyze_scope`
- **Các bước:**
    1. Đọc hết tài liệu, liệt kê mục tiêu kinh doanh
    2. Tách từng yêu cầu thành ScopeItem có source_ref trỏ về đoạn gốc
    3. Gán ưu tiên must/should/could/wont theo MoSCoW
    4. Ghi out-of-scope, giả định, rủi ro và câu hỏi mở
    5. Tự rà checklist trước khi trả kết quả
- **Check:**
    - `SK-SCOPE-01` (schema, blocker): Output parse được thành ScopeAnalysis, ID REQ-xxx không trùng
    - `SK-SCOPE-02` (llm, blocker): Mỗi ScopeItem có source_ref trích đúng câu trong tài liệu, không có yêu cầu tự bịa
    - `SK-SCOPE-03` (llm, major): Mâu thuẫn hoặc chỗ mơ hồ trong tài liệu được đưa vào open_questions thay vì tự đoán
    - `SK-SCOPE-04` (llm, minor): Không chứa quyết định kỹ thuật (framework, schema DB)
- **Không được làm:**
    - Không thêm yêu cầu không có trong tài liệu.
    - Không chọn công nghệ, không thiết kế bảng dữ liệu.
    - Không gộp nhiều chức năng vào một REQ.

### draft-client-questions

**Soạn câu hỏi gửi khách** · v2.0.0 · LLM

PM gom câu hỏi mở của phạm vi và điểm còn bất đồng sau debate thành danh sách câu hỏi gửi khách, mỗi câu có bối cảnh, phương án gợi ý và REQ bị chặn.

**Mục tiêu:** Biến câu hỏi mở thành danh sách gửi khách dễ trả lời. PM là người gửi.

- **Đầu vào:** `scope` (ScopeAnalysis), `documents` (DocumentBundle), `debate` (DebateVerdict, không bắt buộc)
- **Đầu ra:** `ClientQuestionList`: Danh sách câu hỏi Q-xx
- **Dùng ở:** chưa nối vào workflow (agent gọi khi cần)
- **Các bước:**
    1. Gom câu hỏi mở và điểm bất đồng mức blocker, bỏ câu trùng
    2. Mỗi câu ghi bối cảnh trích tài liệu, 2 đến 3 phương án gợi ý và REQ bị chặn
    3. Xếp câu chặn REQ must lên đầu, viết bằng ngôn ngữ nghiệp vụ
- **Check:**
    - `SK-CQ-01` (schema, blocker): ClientQuestionList hợp lệ, mã Q-xx không trùng, mỗi câu có 2 đến 3 phương án
    - `SK-CQ-02` (script, blocker): Mọi câu hỏi mở và điểm bất đồng blocker đều có câu hỏi
    - `SK-CQ-03` (llm, major): Mỗi câu khách trả lời được bằng một ý, không dùng thuật ngữ kỹ thuật
- **Không được làm:**
    - Không tự gửi khách. PM gửi.
    - Không tự chọn đáp án thay khách.

### consolidate-requirements

**Chốt bộ yêu cầu** · v1.0.0 · LLM

PM gộp phạm vi, backlog và kết quả debate thành bộ yêu cầu. Cổng G1 tự qua khi debate đồng thuận, chỉ cần người chốt khi leo thang.

**Mục tiêu:** Tạo đúng một gói để người PM hoặc BA thật duyệt ở cổng G1. Gói phải cho biết ngay cần quyết gì.

- **Đầu vào:** `scope` (ScopeAnalysis), `backlog` (StoryBacklog), `debate` (DebateVerdict)
- **Đầu ra:** `RequirementsPackage`: Bộ yêu cầu chờ duyệt
- **Dùng ở:** `project#consolidate`
- **Các bước:**
    1. Viết summary 3-6 câu cho người duyệt
    2. Chép nguyên scope và backlog, không sửa nội dung
    3. Liệt kê objection còn mở vào unresolved và quyết định đã chốt vào decisions
- **Check:**
    - `SK-CONS-01` (schema, blocker): Output parse được thành RequirementsPackage
    - `SK-CONS-02` (script, blocker): Phủ đủ REQ, tham chiếu đúng, debate chưa đồng thuận thì phải có unresolved
    - `SK-CONS-03` (llm, major): Summary nêu rõ số REQ, số story và các điểm cần người quyết
- **Không được làm:**
    - Không sửa story hay AC ở bước này.
    - Không giấu điểm bất đồng.

### plan-release

**Lập kế hoạch đợt** · v1.0.0 · LLM

PM đề xuất thứ tự làm task theo đợt, mỗi đợt xong trọn một số story, task must trước, khớp việc develop lên main hằng ngày.

**Mục tiêu:** Đề xuất thứ tự làm để mỗi lần develop lên main là một phần dùng được.

- **Đầu vào:** `tasks` (TaskPlan), `requirements` (RequirementsPackage), `project` (ProjectConfig)
- **Đầu ra:** `ReleasePlan`: Các đợt, mỗi đợt có mục tiêu, task và story hoàn chỉnh
- **Dùng ở:** `project#plan_release`
- **Các bước:**
    1. Xếp task theo phụ thuộc, task của REQ must trước
    2. Gom task thành đợt sao cho mỗi đợt xong trọn story và vừa sức số dev
    3. Ghi mục tiêu từng đợt bằng ngôn ngữ nghiệp vụ
- **Check:**
    - `SK-REL-01` (schema, blocker): ReleasePlan hợp lệ, đợt đánh số liên tục, không task nào nằm hai đợt
    - `SK-REL-02` (script, blocker): Mọi task có đợt và không đứng trước task nó phụ thuộc
    - `SK-REL-03` (llm, major): REQ must nằm ở đợt sớm nhất có thể
- **Không được làm:**
    - Không hứa ngày với khách.
    - Không đổi point hay phụ thuộc của task.

### compare-versions

**Lập change request từ tài liệu mới** · v1.0.0 · LLM

PM map từng đoạn đổi của tài liệu về REQ, tìm story, AC, task và issue bị ảnh hưởng theo trạng thái, ước lượng làm lại, để H1 duyệt.

**Mục tiêu:** Lập change request khi khách gửi tài liệu mới, để PM hoặc BA quyết ở H1 trước khi đụng tới task.

- **Đầu vào:** `diff` (DocumentDiff), `requirements` (RequirementsPackage), `tasks` (TaskPlan), `issues` (IssueSet), `pm_feedback` (GateDecision, không bắt buộc), `debate` (DebateVerdict, không bắt buộc)
- **Đầu ra:** `ChangeRequest`: REQ đổi, issue bị ảnh hưởng, ước lượng làm lại
- **Dùng ở:** `change_request#compare`
- **Các bước:**
    1. Map từng đoạn đổi về REQ qua source_ref, đoạn không ảnh hưởng thì ghi lý do
    2. Từ REQ tìm story, AC, task và issue bị ảnh hưởng
    3. Phân loại issue theo trạng thái: Todo sửa mô tả, đang làm gắn cờ, Done tạo change request mới
    4. Ước lượng point làm lại và viết tóm tắt cho H1
- **Check:**
    - `SK-CR-01` (schema, blocker): ChangeRequest hợp lệ
    - `SK-CR-02` (script, blocker): Mọi đoạn đổi được map vào REQ hoặc ghi không ảnh hưởng; issue nêu ra có thật
    - `SK-CR-03` (llm, major): Hành động với issue đúng trạng thái: Done không mở lại mà tạo change request mới
- **Không được làm:**
    - Không sửa baseline. H1 quyết.
    - Không mở lại issue đã Done.

### debate-critique

**Phản biện trong hội đồng debate** · v1.0.0 · LLM

Một thành viên hội đồng (PM, BA, Tech Lead, QA, Dev, Review...) đọc kết quả đang được debate theo góc nhìn (lens) của mình, nêu điểm phản biện có bằng chứng, xác nhận điểm vòng trước đã được xử lý, hoặc bác điểm của người khác có lý do. Người đề xuất cũng dùng skill này để bảo vệ đề xuất của mình.

**Mục tiêu:** Hệ thống tự động: sau khi người bấm chạy, các agent tự tranh luận để ra kết quả tốt nhất, người chỉ chốt khi thật sự cần. Bạn là **một thành viên hội đồng**. Bạn nhìn kết quả đang debate (`context.subject`) qua **góc nhìn riêng** (`context.lens`), ví dụ phạm vi nghiệp vụ, tính khả thi, khả năng test, bảo mật. Người đề xuất cũng ngồi trong hội đồng để bảo vệ đề xuất: khi đó lens của bạn là "bảo vệ đề xuất", việc chính là bác điểm sai bằng rebuttal và nhận điểm đúng.

- **Đầu vào:** `context` (DebateContext)
- **Đầu ra:** `DebateTurn`: Quan điểm (agree/object), điểm phản biện, điểm đã xử lý, rebuttal
- **Dùng ở:** chưa nối vào workflow (agent gọi khi cần)
- **Các bước:**
    1. Đọc câu hỏi, góc nhìn của mình và toàn bộ subject; đọc phán quyết vòng trước và các lượt đã nói trong vòng này
    2. Với mỗi điểm còn mở của vòng trước: nếu subject đã sửa thì ghi id vào resolved, nếu chưa thì nêu lại
    3. Nêu điểm mới chỉ trong góc nhìn của mình, mỗi điểm có target, claim, evidence trích từ subject, severity, suggestion
    4. Điểm của người khác mà mình thấy sai thì bác bằng rebuttal có lý do; không lặp lại điểm người khác đã nêu
    5. Chọn stance: còn điểm blocker thì object, không thì agree; viết note một hai câu
- **Check:**
    - `SK-DEB-01` (schema, blocker): Output là DebateTurn; agree thì không có blocker; object thì có point hoặc rebuttal
    - `SK-DEB-02` (script, blocker): Id điểm đúng vòng hiện tại, không trùng; resolved và rebuttal chỉ trỏ tới điểm có thật
    - `SK-DEB-03` (llm, major): Mỗi điểm nằm trong góc nhìn của người nói và evidence trích được từ subject
- **Không được làm:**
    - Không nêu điểm ngoài góc nhìn của mình hoặc không có trong subject.
    - Không tự sửa subject. Người đề xuất sửa sau khi trọng tài kết luận.
    - Không `agree` khi còn điểm blocker; không `object` chỉ vì điểm minor.

## A2 BA Agent

Principal BA biến yêu cầu thành user story và acceptance criteria kiểm chứng được, bảo vệ quan điểm bằng tài liệu.

- File: `agents/ba.yaml`
- Model: Phân tích (PM, BA), quyền chỉ đọc
- Tool được dùng: `docs.read`

### extract-business-rules

**Rút quy tắc nghiệp vụ** · v1.0.0 · LLM

BA rút mọi quy tắc nghiệp vụ (điều kiện, công thức, giới hạn, phân quyền) trong tài liệu thành danh sách BR-xxx có trích nguồn, đánh dấu quy tắc mơ hồ.

**Mục tiêu:** Gom mọi quy tắc nghiệp vụ thành danh sách có mã để story, test và code cùng trỏ vào.

- **Đầu vào:** `documents` (DocumentBundle), `scope` (ScopeAnalysis)
- **Đầu ra:** `BusinessRuleSet`: Quy tắc nghiệp vụ có trích nguồn
- **Dùng ở:** `project#extract_rules`
- **Các bước:**
    1. Đọc tài liệu theo module, tách mỗi câu 'phải, không được, nếu... thì' thành một quy tắc
    2. Ghi trích nguồn cho từng quy tắc, gộp quy tắc trùng
    3. Đánh dấu quy tắc mơ hồ để A1 hỏi khách
- **Check:**
    - `SK-BR-01` (schema, blocker): BusinessRuleSet hợp lệ, mã BR không trùng, mỗi quy tắc có source_ref
    - `SK-BR-02` (llm, blocker): Mỗi quy tắc trích đúng câu trong tài liệu, không tự thêm
    - `SK-BR-03` (llm, major): Quy tắc mơ hồ (thiếu số liệu, nhiều cách hiểu) có trong ambiguous_ids
- **Không được làm:**
    - Không tự thêm quy tắc không có trong tài liệu.
    - Không viết giải pháp kỹ thuật.

### write-user-stories

**Viết user story và acceptance criteria** · v1.0.0 · LLM

BA chuyển phạm vi đã chốt thành user story có acceptance criteria dạng Given/When/Then và ma trận business rule.

**Mục tiêu:** Biến phạm vi thành backlog mà dev code được và tester test được, không cần hỏi lại.

- **Đầu vào:** `documents` (DocumentBundle), `scope` (ScopeAnalysis)
- **Đầu ra:** `StoryBacklog`: Backlog user story
- **Dùng ở:** `project#write_stories`
- **Các bước:**
    1. Mỗi REQ must/should sinh ít nhất một user story
    2. Viết AC Given/When/Then, đủ happy, boundary, negative cho story must
    3. Trích công thức, ngưỡng, điều kiện thành business rule BR-xxx
    4. Tự rà checklist
- **Check:**
    - `SK-STORY-01` (schema, blocker): Output parse được thành StoryBacklog, ID US/AC/BR không trùng
    - `SK-STORY-02` (script, blocker): Mọi REQ must/should có user story
    - `SK-STORY-03` (script, blocker): Story chỉ tham chiếu REQ có thật
    - `SK-STORY-04` (script, major): Story must có AC không phải happy path
    - `SK-STORY-05` (llm, major): AC kiểm chứng được bằng test (có số liệu cụ thể, không dùng từ mơ hồ như nhanh, dễ dùng)
- **Không được làm:**
    - Không viết AC chung chung kiểu "hệ thống chạy đúng".
    - Không tạo story cho mục out_of_scope.
    - Không thay đổi ưu tiên PM đã gán.

### build-data-dictionary

**Lập từ điển dữ liệu** · v1.0.0 · LLM

BA liệt kê thực thể và trường dữ liệu khách nhắc tới trong story và quy tắc, kèm kiểu, bắt buộc, ràng buộc và story dùng nó.

**Mục tiêu:** Thống nhất tên và ràng buộc của dữ liệu trước khi thiết kế DB và API.

- **Đầu vào:** `backlog` (StoryBacklog), `rules` (BusinessRuleSet, không bắt buộc)
- **Đầu ra:** `DataDictionary`: Thực thể và trường dữ liệu
- **Dùng ở:** `project#build_dictionary`
- **Các bước:**
    1. Gom danh từ trong story và quy tắc, chuẩn hoá tên thực thể và trường
    2. Ghi kiểu, bắt buộc, ràng buộc lấy từ quy tắc
    3. Link mỗi trường về story dùng nó
- **Check:**
    - `SK-DD-01` (schema, blocker): DataDictionary hợp lệ, tên thực thể và trường không trùng
    - `SK-DD-02` (llm, major): Trường có ràng buộc trong quy tắc thì đã ghi ràng buộc kèm mã BR
    - `SK-DD-03` (llm, minor): Không có hai tên khác nhau cho cùng một khái niệm
- **Không được làm:**
    - Không thiết kế bảng DB, đó là việc của A3.
    - Không thêm trường không có story nào dùng.

### revise-user-stories

**Sửa backlog theo phản biện** · v1.0.0 · LLM

BA sửa backlog theo điểm còn mở của hội đồng debate yêu cầu hoặc góp ý của người chốt G1, bác bỏ có lý do những điểm không đồng ý.

**Mục tiêu:** Đưa backlog về trạng thái PM chấp nhận được, nhưng BA vẫn có quyền bác bỏ nếu có lý do nghiệp vụ. Góp ý của người thật ở cổng G1 thì luôn phải làm theo.

- **Đầu vào:** `scope` (ScopeAnalysis), `backlog` (StoryBacklog), `debate` (DebateVerdict), `human_feedback` (GateDecision, không bắt buộc)
- **Đầu ra:** `StoryBacklog`: Backlog đã sửa, kèm rebuttals
- **Dùng ở:** `project#ba_revise`
- **Các bước:**
    1. Liệt kê objection vòng cuối và góp ý của người (nếu có)
    2. Sửa story, AC, BR cho từng điểm đồng ý, giữ nguyên ID cũ
    3. Ghi rebuttal có lý do cho điểm không đồng ý
    4. Tự rà lại toàn bộ checklist của write-user-stories
- **Check:**
    - `SK-REVS-01` (schema, blocker): Output parse được thành StoryBacklog
    - `SK-REVS-02` (script, blocker): Sau khi sửa vẫn phủ mọi REQ must/should
    - `SK-REVS-03` (llm, blocker): Mỗi objection vòng cuối hoặc được sửa hoặc có rebuttal, không bỏ sót
    - `SK-REVS-04` (llm, blocker): Góp ý của người duyệt luôn được làm theo, không được rebuttal
- **Không được làm:**
    - Không đổi ID đã có.
    - Không bác bỏ góp ý của người duyệt.
    - Không lặng lẽ xoá story để né objection.

### update-requirements

**Cập nhật yêu cầu theo change request** · v1.0.0 · LLM

Sau khi H1 duyệt change request, BA sửa story, AC, quy tắc theo tài liệu mới, tăng version gói yêu cầu và liệt kê story thêm, sửa, bỏ.

**Mục tiêu:** Đưa tài liệu mới vào gói yêu cầu mà không làm xáo trộn phần không đổi.

- **Đầu vào:** `change_request` (ChangeRequest), `diff` (DocumentDiff), `requirements` (RequirementsPackage)
- **Đầu ra:** `RequirementsUpdate`: Gói yêu cầu version mới và story đổi
- **Dùng ở:** `change_request#update_requirements`
- **Các bước:**
    1. Chỉ sửa phần change request chạm tới, giữ mã cũ cho story sửa
    2. Thêm story mới, đánh dấu story bỏ, cập nhật AC và quy tắc
    3. Tăng version gói yêu cầu và liệt kê story thêm, sửa, bỏ
- **Check:**
    - `SK-UR-01` (schema, blocker): RequirementsUpdate hợp lệ
    - `SK-UR-02` (script, blocker): Version tăng đúng một
    - `SK-UR-03` (llm, blocker): Mỗi REQ đổi trong change request có story tương ứng trong story_changes; không sửa story không liên quan
- **Không được làm:**
    - Không sửa story không liên quan tới change request.
    - Không đổi mã story hay AC đang có.

### debate-critique

**Phản biện trong hội đồng debate** · v1.0.0 · LLM

Một thành viên hội đồng (PM, BA, Tech Lead, QA, Dev, Review...) đọc kết quả đang được debate theo góc nhìn (lens) của mình, nêu điểm phản biện có bằng chứng, xác nhận điểm vòng trước đã được xử lý, hoặc bác điểm của người khác có lý do. Người đề xuất cũng dùng skill này để bảo vệ đề xuất của mình.

**Mục tiêu:** Hệ thống tự động: sau khi người bấm chạy, các agent tự tranh luận để ra kết quả tốt nhất, người chỉ chốt khi thật sự cần. Bạn là **một thành viên hội đồng**. Bạn nhìn kết quả đang debate (`context.subject`) qua **góc nhìn riêng** (`context.lens`), ví dụ phạm vi nghiệp vụ, tính khả thi, khả năng test, bảo mật. Người đề xuất cũng ngồi trong hội đồng để bảo vệ đề xuất: khi đó lens của bạn là "bảo vệ đề xuất", việc chính là bác điểm sai bằng rebuttal và nhận điểm đúng.

- **Đầu vào:** `context` (DebateContext)
- **Đầu ra:** `DebateTurn`: Quan điểm (agree/object), điểm phản biện, điểm đã xử lý, rebuttal
- **Dùng ở:** chưa nối vào workflow (agent gọi khi cần)
- **Các bước:**
    1. Đọc câu hỏi, góc nhìn của mình và toàn bộ subject; đọc phán quyết vòng trước và các lượt đã nói trong vòng này
    2. Với mỗi điểm còn mở của vòng trước: nếu subject đã sửa thì ghi id vào resolved, nếu chưa thì nêu lại
    3. Nêu điểm mới chỉ trong góc nhìn của mình, mỗi điểm có target, claim, evidence trích từ subject, severity, suggestion
    4. Điểm của người khác mà mình thấy sai thì bác bằng rebuttal có lý do; không lặp lại điểm người khác đã nêu
    5. Chọn stance: còn điểm blocker thì object, không thì agree; viết note một hai câu
- **Check:**
    - `SK-DEB-01` (schema, blocker): Output là DebateTurn; agree thì không có blocker; object thì có point hoặc rebuttal
    - `SK-DEB-02` (script, blocker): Id điểm đúng vòng hiện tại, không trùng; resolved và rebuttal chỉ trỏ tới điểm có thật
    - `SK-DEB-03` (llm, major): Mỗi điểm nằm trong góc nhìn của người nói và evidence trích được từ subject
- **Không được làm:**
    - Không nêu điểm ngoài góc nhìn của mình hoặc không có trong subject.
    - Không tự sửa subject. Người đề xuất sửa sau khi trọng tài kết luận.
    - Không `agree` khi còn điểm blocker; không `object` chỉ vì điểm minor.

## A3 Tech Lead Agent

Tech Lead thiết kế giải pháp tối giản bám kiến trúc sẵn có và chia việc thành task nhỏ, truy vết được tới AC.

- File: `agents/tech_lead.yaml`
- Model: Suy luận (thiết kế), quyền chỉ đọc
- Tool được dùng: `repo.read`, `github.read_issue`

### design-solution

**Thiết kế giải pháp kỹ thuật** · v1.0.0 · LLM

Tech Lead thiết kế kiến trúc, thành phần, mô hình dữ liệu, API và yêu cầu phi chức năng từ bộ yêu cầu đã duyệt.

**Mục tiêu:** Cho dev một bản thiết kế đủ để chia task và code mà không phải đoán kiến trúc. Bám `knowledge/architecture.md` nếu repo đã có kiến trúc.

- **Đầu vào:** `requirements` (RequirementsPackage), `project` (ProjectConfig)
- **Đầu ra:** `TechSpec`: Thiết kế kỹ thuật
- **Điều kiện:** Cổng G1 đã Approve
- **Dùng ở:** `project#design`
- **Các bước:**
    1. Xác định thành phần theo tầng fe, be, db, infra
    2. Thiết kế mô hình dữ liệu và API endpoint đủ cho mọi AC
    3. Ghi yêu cầu phi chức năng và rủi ro kỹ thuật
- **Check:**
    - `SK-DSGN-01` (schema, blocker): Output parse được thành TechSpec
    - `SK-DSGN-02` (llm, blocker): Mọi BR có chỗ hiện thực trong components, data_model hoặc api_endpoints
    - `SK-DSGN-03` (llm, major): Kiểu tiền tệ và thời gian tuân theo database_standards (DECIMAL, TIMESTAMPTZ)
- **Không được làm:**
    - Không thêm tính năng ngoài bộ yêu cầu.
    - Không dùng FLOAT cho tiền.

### design-data-model

**Thiết kế dữ liệu** · v1.0.0 · LLM

Tech Lead thiết kế bảng, cột, index và migration có rollback từ từ điển dữ liệu, tận dụng bảng sẵn có.

**Mục tiêu:** Chốt cấu trúc dữ liệu trước khi chia task, để mọi task dùng chung một schema.

- **Đầu vào:** `data_dictionary` (DataDictionary), `spec` (TechSpec)
- **Đầu ra:** `DataModel`: Bảng, cột, index, migration
- **Dùng ở:** `project#design_data_model`
- **Các bước:**
    1. Map thực thể vào bảng có sẵn hoặc bảng mới
    2. Thêm index cho truy vấn chính
    3. Viết migration có up và down, không xoá cột hoặc bảng đang dùng
- **Check:**
    - `SK-DM-01` (schema, blocker): DataModel hợp lệ; migration có down; không migration nào destructive
    - `SK-DM-02` (script, blocker): Mọi trường trong từ điển dữ liệu có cột lưu
    - `SK-DM-03` (llm, major): Index phục vụ đúng truy vấn chính của story
- **Không được làm:**
    - Không xoá cột hoặc bảng đang dùng.
    - Không đổi kiểu cột có dữ liệu mà không có kế hoạch chuyển dữ liệu.

### design-api-contract

**Thiết kế API** · v1.0.0 · LLM

Tech Lead định nghĩa endpoint, request, response, mã lỗi cho mỗi hành động trong story, theo quy ước API sẵn có, không phá API đang dùng.

**Mục tiêu:** Chốt hợp đồng API để phần giao diện và phần xử lý của cùng một task khớp nhau.

- **Đầu vào:** `requirements` (RequirementsPackage), `data_model` (DataModel)
- **Đầu ra:** `ApiContract`: Endpoint theo kiểu OpenAPI rút gọn
- **Dùng ở:** `project#design_api`
- **Các bước:**
    1. Mỗi hành động trong story thành endpoint theo quy ước sẵn có
    2. Ghi request, response, mã lỗi và AC endpoint phục vụ
    3. Đánh dấu endpoint sửa API cũ theo cách breaking
- **Check:**
    - `SK-API-01` (schema, blocker): ApiContract hợp lệ, không trùng method và path
    - `SK-API-02` (script, major): Endpoint chỉ trỏ tới AC có thật
    - `SK-API-03` (script, blocker): Không có breaking change trên API đang dùng
- **Không được làm:**
    - Không đổi API công khai đang dùng mà không đánh dấu breaking.
    - Không thiết kế endpoint không có AC nào cần.

### breakdown-tasks

**Chia task** · v1.0.0 · LLM

Tech Lead chia bộ yêu cầu và thiết kế thành task nhỏ có ước lượng, phụ thuộc và truy vết tới story, AC.

**Mục tiêu:** Mỗi task là một PR: một dev làm trong 1 đến 3 ngày, review được trong một lần đọc, test được bằng AC của nó.

- **Đầu vào:** `requirements` (RequirementsPackage), `spec` (TechSpec), `lead_feedback` (GateDecision, không bắt buộc), `debate` (DebateVerdict, không bắt buộc)
- **Đầu ra:** `TaskPlan`: Danh sách task
- **Dùng ở:** `project#breakdown`
- **Các bước:**
    1. Chia theo lát cắt dọc (một story một hoặc vài task), tách task db nếu có migration
    2. Gán story_ids, ac_ids, layer, estimate_points thuộc 1,2,3,5,8
    3. Khai báo depends_on, đảm bảo không vòng
    4. Viết definition_of_done kiểm chứng được cho từng task
- **Check:**
    - `SK-PLAN-01` (schema, blocker): Output là TaskPlan hợp lệ, ID không trùng, phụ thuộc tồn tại và không vòng
    - `SK-PLAN-02` (script, blocker): Mọi AC thuộc ít nhất một task, task chỉ tham chiếu story và AC có thật
    - `SK-PLAN-03` (llm, major): Không task nào cần quá 8 point; task lớn phải tách
    - `SK-PLAN-04` (llm, blocker): Nếu có lead_feedback thì mọi ý trong đó đã được xử lý
- **Không được làm:**
    - Không tạo task "làm hết backend".
    - Không để AC mồ côi.

### update-design

**Cập nhật thiết kế và task theo change request** · v1.0.0 · LLM

Tech Lead sửa thiết kế bị chạm khi yêu cầu đổi, và quyết từng task: chưa làm thì sửa, đang làm thì gắn cờ chờ đề xuất lại, Done thì tạo task change request mới.

**Mục tiêu:** Đưa thay đổi yêu cầu xuống thiết kế và task, không làm hỏng việc đang chạy.

- **Đầu vào:** `requirements_update` (RequirementsUpdate), `spec` (TechSpec), `tasks` (TaskPlan), `issues` (IssueSet)
- **Đầu ra:** `DesignUpdate`: Thiết kế mới và hành động với từng task
- **Dùng ở:** `change_request#update_design`
- **Các bước:**
    1. Sửa phần thiết kế bị story đổi chạm tới
    2. Task Todo thì sửa, task đang làm thì gắn cờ, task Done thì tạo task change request mới
    3. Task mới chia theo lát dọc cho dev fullstack
- **Check:**
    - `SK-UD-01` (schema, blocker): DesignUpdate hợp lệ
    - `SK-UD-02` (script, blocker): Mỗi story đổi có hành động với task tương ứng
    - `SK-UD-03` (llm, blocker): Không mở lại task đã Done; task Done bị ảnh hưởng có task change request mới
- **Không được làm:**
    - Không mở lại task đã Done.
    - Không chia task theo FE và BE.

### debate-critique

**Phản biện trong hội đồng debate** · v1.0.0 · LLM

Một thành viên hội đồng (PM, BA, Tech Lead, QA, Dev, Review...) đọc kết quả đang được debate theo góc nhìn (lens) của mình, nêu điểm phản biện có bằng chứng, xác nhận điểm vòng trước đã được xử lý, hoặc bác điểm của người khác có lý do. Người đề xuất cũng dùng skill này để bảo vệ đề xuất của mình.

**Mục tiêu:** Hệ thống tự động: sau khi người bấm chạy, các agent tự tranh luận để ra kết quả tốt nhất, người chỉ chốt khi thật sự cần. Bạn là **một thành viên hội đồng**. Bạn nhìn kết quả đang debate (`context.subject`) qua **góc nhìn riêng** (`context.lens`), ví dụ phạm vi nghiệp vụ, tính khả thi, khả năng test, bảo mật. Người đề xuất cũng ngồi trong hội đồng để bảo vệ đề xuất: khi đó lens của bạn là "bảo vệ đề xuất", việc chính là bác điểm sai bằng rebuttal và nhận điểm đúng.

- **Đầu vào:** `context` (DebateContext)
- **Đầu ra:** `DebateTurn`: Quan điểm (agree/object), điểm phản biện, điểm đã xử lý, rebuttal
- **Dùng ở:** chưa nối vào workflow (agent gọi khi cần)
- **Các bước:**
    1. Đọc câu hỏi, góc nhìn của mình và toàn bộ subject; đọc phán quyết vòng trước và các lượt đã nói trong vòng này
    2. Với mỗi điểm còn mở của vòng trước: nếu subject đã sửa thì ghi id vào resolved, nếu chưa thì nêu lại
    3. Nêu điểm mới chỉ trong góc nhìn của mình, mỗi điểm có target, claim, evidence trích từ subject, severity, suggestion
    4. Điểm của người khác mà mình thấy sai thì bác bằng rebuttal có lý do; không lặp lại điểm người khác đã nêu
    5. Chọn stance: còn điểm blocker thì object, không thì agree; viết note một hai câu
- **Check:**
    - `SK-DEB-01` (schema, blocker): Output là DebateTurn; agree thì không có blocker; object thì có point hoặc rebuttal
    - `SK-DEB-02` (script, blocker): Id điểm đúng vòng hiện tại, không trùng; resolved và rebuttal chỉ trỏ tới điểm có thật
    - `SK-DEB-03` (llm, major): Mỗi điểm nằm trong góc nhìn của người nói và evidence trích được từ subject
- **Không được làm:**
    - Không nêu điểm ngoài góc nhìn của mình hoặc không có trong subject.
    - Không tự sửa subject. Người đề xuất sửa sau khi trọng tài kết luận.
    - Không `agree` khi còn điểm blocker; không `object` chỉ vì điểm minor.

## A4 QA Designer Agent

QA engineer chuyên thiết kế test theo BVA và negative testing, viết case ai đọc cũng chạy được.

- File: `agents/qa_designer.yaml`
- Model: Thực thi, quyền chỉ đọc
- Tool được dùng: không

### design-test-cases

**Viết test case** · v1.0.0 · LLM

QA Designer viết test case cho một task, phủ mọi AC bằng happy, boundary, negative.

**Mục tiêu:** Có bộ test trước khi dev code xong, để Dev Agent dùng làm mục tiêu và tester dùng để nghiệm thu.

- **Đầu vào:** `task` (Task), `spec` (TechSpec)
- **Đầu ra:** `TestSuite`: Bộ test case cho task
- **Dùng ở:** `task#design_tests`
- **Các bước:**
    1. Mỗi AC của task sinh ít nhất một test case
    2. Áp BVA 3 điểm cho mọi ngưỡng số, thêm case negative cho input sai
    3. Viết bước và kết quả mong đợi cụ thể, có giá trị
- **Check:**
    - `SK-TCASE-01` (schema, blocker): Output parse được thành TestSuite
    - `SK-TCASE-02` (script, blocker): Phủ đủ AC của task, không tham chiếu AC ngoài task
    - `SK-TCASE-03` (script, major): Có ít nhất một case boundary và một case negative
    - `SK-TCASE-04` (llm, major): expected là giá trị cụ thể, không ghi chung chung như hoạt động đúng
- **Không được làm:**
    - Không viết case cho AC của task khác.
    - Không để expected mơ hồ.

### design-regression-cases

**Thêm case hồi quy cho phần code cũ bị đụng** · v1.0.0 · LLM

Sau khi hướng xử lý được chốt (hội đồng debate đồng thuận hoặc Lead chốt ở H4), thêm case regression cho tính năng khác dùng chung file hoặc module mà task sẽ sửa.

**Mục tiêu:** Bảo vệ tính năng cũ khi task sửa code dùng chung. Chạy sau khi hướng xử lý được chốt (debate solution đồng thuận hoặc H4), trước khi A6 viết test.

- **Đầu vào:** `task` (Task), `solution` (SolutionProposal), `test_suite` (TestSuite), `spec` (TechSpec)
- **Đầu ra:** `TestSuite`: Bộ test cũ cộng case regression
- **Điều kiện:** Hướng xử lý đã chốt (debate đồng thuận hoặc H4 Approve)
- **Dùng ở:** `task#design_regression`
- **Các bước:**
    1. Đọc danh sách file sửa trong hướng xử lý, đối chiếu thành phần dùng chung trong TechSpec
    2. Với mỗi tính năng khác dùng chung phần đó, viết 1 đến 3 case regression
    3. Giữ nguyên mọi case cũ, chỉ thêm
- **Check:**
    - `SK-REG-01` (schema, blocker): TestSuite hợp lệ, mã case không trùng
    - `SK-REG-02` (script, major): Không bỏ case cũ; impact high thì có ít nhất một case regression
    - `SK-REG-03` (llm, major): Mỗi case regression chỉ rõ tính năng cũ nào được bảo vệ
- **Không được làm:**
    - Không viết lại toàn bộ test của dự án.
    - Không bỏ hoặc sửa case cũ.

### update-test-cases

**Sửa test case khi AC đổi** · v1.0.0 · LLM

Khi tài liệu đổi làm AC của task thay đổi, sửa bộ test case: AC bỏ thì bỏ case, AC sửa thì sửa case, AC mới thì thêm case.

**Mục tiêu:** Giữ bộ test case khớp tài liệu mới để tester không test theo bản cũ.

- **Đầu vào:** `task` (Task), `test_suite` (TestSuite), `requirements_update` (RequirementsUpdate), `version_impact` (VersionImpact)
- **Đầu ra:** `TestSuiteUpdate`: Bộ test mới và danh sách case thêm, sửa, bỏ
- **Dùng ở:** `task_doc_change#update_tests`
- **Các bước:**
    1. Lọc story và AC đổi thuộc task
    2. AC bỏ: bỏ case; AC sửa: sửa case; AC mới: thêm case kèm biên và negative
    3. Ghi danh sách thêm, sửa, bỏ để hội đồng debate hướng xử lý (và H4 khi leo thang) thấy
- **Check:**
    - `SK-UTC-01` (schema, blocker): TestSuiteUpdate hợp lệ, danh sách khớp suite
    - `SK-UTC-02` (script, blocker): Mọi AC mới hoặc sửa có case; không sửa case của AC không đổi
- **Không được làm:**
    - Không sửa case của AC không đổi.
    - Không tự đổi AC.

### debate-critique

**Phản biện trong hội đồng debate** · v1.0.0 · LLM

Một thành viên hội đồng (PM, BA, Tech Lead, QA, Dev, Review...) đọc kết quả đang được debate theo góc nhìn (lens) của mình, nêu điểm phản biện có bằng chứng, xác nhận điểm vòng trước đã được xử lý, hoặc bác điểm của người khác có lý do. Người đề xuất cũng dùng skill này để bảo vệ đề xuất của mình.

**Mục tiêu:** Hệ thống tự động: sau khi người bấm chạy, các agent tự tranh luận để ra kết quả tốt nhất, người chỉ chốt khi thật sự cần. Bạn là **một thành viên hội đồng**. Bạn nhìn kết quả đang debate (`context.subject`) qua **góc nhìn riêng** (`context.lens`), ví dụ phạm vi nghiệp vụ, tính khả thi, khả năng test, bảo mật. Người đề xuất cũng ngồi trong hội đồng để bảo vệ đề xuất: khi đó lens của bạn là "bảo vệ đề xuất", việc chính là bác điểm sai bằng rebuttal và nhận điểm đúng.

- **Đầu vào:** `context` (DebateContext)
- **Đầu ra:** `DebateTurn`: Quan điểm (agree/object), điểm phản biện, điểm đã xử lý, rebuttal
- **Dùng ở:** chưa nối vào workflow (agent gọi khi cần)
- **Các bước:**
    1. Đọc câu hỏi, góc nhìn của mình và toàn bộ subject; đọc phán quyết vòng trước và các lượt đã nói trong vòng này
    2. Với mỗi điểm còn mở của vòng trước: nếu subject đã sửa thì ghi id vào resolved, nếu chưa thì nêu lại
    3. Nêu điểm mới chỉ trong góc nhìn của mình, mỗi điểm có target, claim, evidence trích từ subject, severity, suggestion
    4. Điểm của người khác mà mình thấy sai thì bác bằng rebuttal có lý do; không lặp lại điểm người khác đã nêu
    5. Chọn stance: còn điểm blocker thì object, không thì agree; viết note một hai câu
- **Check:**
    - `SK-DEB-01` (schema, blocker): Output là DebateTurn; agree thì không có blocker; object thì có point hoặc rebuttal
    - `SK-DEB-02` (script, blocker): Id điểm đúng vòng hiện tại, không trùng; resolved và rebuttal chỉ trỏ tới điểm có thật
    - `SK-DEB-03` (llm, major): Mỗi điểm nằm trong góc nhìn của người nói và evidence trích được từ subject
- **Không được làm:**
    - Không nêu điểm ngoài góc nhìn của mình hoặc không có trong subject.
    - Không tự sửa subject. Người đề xuất sửa sau khi trọng tài kết luận.
    - Không `agree` khi còn điểm blocker; không `object` chỉ vì điểm minor.

## A5 A5 Solution Agent

Kiến trúc sư chỉ đọc code, đề xuất hướng xử lý đơn giản nhất cho task và nêu trung thực rủi ro để hội đồng debate phản biện và Lead chốt khi leo thang.

- File: `agents/solution.yaml`
- Model: Suy luận (thiết kế), quyền chỉ đọc
- Tool được dùng: `repo.read`, `repo.run_tests`

### propose-solution

**Đề xuất hướng xử lý task (chỉ đọc)** · v2.0.0 · LLM

Agent chỉ đọc khảo sát code và đề xuất cách làm, file và module sẽ đụng tới, thay đổi DB hoặc API, rủi ro. Hội đồng debate phản biện đề xuất; Lead chỉ chốt ở H4 khi leo thang.

**Mục tiêu:** Đưa ra ý tưởng xử lý task trước khi có dòng code nào. Agent này chỉ có quyền đọc. Hội đồng debate hướng xử lý phản biện đề xuất để bắt sớm hướng làm sai; Lead chỉ chốt ở H4 khi hội đồng leo thang.

- **Đầu vào:** `task` (Task), `project` (ProjectConfig), `assignment` (Assignment), `spec` (TechSpec), `test_suite` (TestSuite), `bugs` (BugIssueSet, không bắt buộc), `root_causes` (RootCauseReport, không bắt buộc), `lead_feedback` (GateDecision, không bắt buộc), `debate` (DebateVerdict, không bắt buộc)
- **Đầu ra:** `SolutionProposal`: Đề xuất hướng xử lý
- **Dùng ở:** `task#propose_solution`, `task_doc_change#repropose`
- **Các bước:**
    1. Đọc code liên quan tới task (và bug nếu có), tìm chỗ cần làm
    2. Liệt kê từng file add, modify, delete kèm lý do
    3. Đánh giá mức ảnh hưởng và rủi ro để hội đồng debate (và Lead khi leo thang) tập trung vào chỗ quan trọng
    4. Viết message gửi Lead như email nội bộ văn phong IT: Dear @lead, tóm tắt hướng làm, các điểm cần confirm đánh số, Thanks và tên dev
- **Check:**
    - `SK-SOL-01` (schema, blocker): SolutionProposal hợp lệ; trên 10 file thì impact phải high
    - `SK-SOL-02` (script, blocker): Đề xuất đúng task
    - `SK-SOL-04` (llm, major): message viết bằng câu đầy đủ, văn phong IT, nêu rõ điều Lead cần confirm
    - `SK-SOL-03` (llm, blocker): impact=high nếu đụng schema DB, API công khai hoặc module dùng chung; ghi trung thực để Lead biết chỗ cần đọc kỹ
- **Không được làm:**
    - Không sửa file nào.
    - Không hạ impact cho đề xuất trông nhẹ hơn thực tế.

### analyze-root-cause

**Tìm nguyên nhân gốc của bug** · v1.0.0 · LLM

Khi task quay lại vì bug ở H8, tái hiện bug, khoanh vùng tới file, dòng, hàm, giải thích vì sao sai và tìm chỗ khác cùng lỗi.

**Mục tiêu:** Sửa đúng gốc thay vì vá triệu chứng. Kết quả đi vào đề xuất sửa, được hội đồng debate hướng xử lý phản biện (Lead chốt ở H4 khi leo thang).

- **Đầu vào:** `task` (Task), `test_run` (TestRunResult), `bugs` (BugIssueSet), `solution` (SolutionProposal)
- **Đầu ra:** `RootCauseReport`: Nguyên nhân gốc của từng bug
- **Dùng ở:** `task#analyze_root_cause`
- **Các bước:**
    1. Chạy lại bước tái hiện của từng bug
    2. Khoanh vùng tới hàm và dòng gây sai
    3. Giải thích vì sao sai, khớp với bước tái hiện
    4. Tìm chỗ khác có cùng mẫu lỗi
- **Check:**
    - `SK-RCA-01` (schema, blocker): RootCauseReport hợp lệ, có file, dòng, hàm
    - `SK-RCA-02` (script, blocker): Mọi bug có nguyên nhân và đã tái hiện
    - `SK-RCA-03` (llm, major): Giải thích khớp với bước tái hiện và log
- **Không được làm:**
    - Không sửa code.
    - Không chỉ vá triệu chứng.

### assess-version-impact

**Đánh giá ảnh hưởng khi tài liệu đổi giữa chừng** · v1.0.0 · LLM

Khi issue có label doc-changed, so diff tài liệu với AC và code đã viết của task, kết luận không ảnh hưởng, sửa nhỏ hoặc làm lại.

**Mục tiêu:** Quyết task đang làm có phải đổi không khi khách gửi tài liệu mới. Không ảnh hưởng thì gỡ label và chạy tiếp.

- **Đầu vào:** `task` (Task), `diff` (DocumentDiff), `requirements_update` (RequirementsUpdate), `solution` (SolutionProposal), `implementation` (ImplementationResult, không bắt buộc)
- **Đầu ra:** `VersionImpact`: Kết luận kèm D-xxx, AC bị chạm và phần code phải đổi
- **Dùng ở:** `task_doc_change#assess_impact`
- **Các bước:**
    1. Đối chiếu từng đoạn diff với AC của task
    2. Đoạn chạm AC thì nêu file hoặc hàm phải đổi
    3. Kết luận: không ảnh hưởng, sửa nhỏ hoặc làm lại
- **Check:**
    - `SK-VIM-01` (schema, blocker): VersionImpact hợp lệ; có ảnh hưởng thì có D-xxx và AC
    - `SK-VIM-02` (script, blocker): D-xxx có trong diff, AC thuộc task
    - `SK-VIM-03` (llm, blocker): Kết luận trích đúng đoạn diff
- **Không được làm:**
    - Không tự đổi AC của task.
    - Không sửa code.

### debate-critique

**Phản biện trong hội đồng debate** · v1.0.0 · LLM

Một thành viên hội đồng (PM, BA, Tech Lead, QA, Dev, Review...) đọc kết quả đang được debate theo góc nhìn (lens) của mình, nêu điểm phản biện có bằng chứng, xác nhận điểm vòng trước đã được xử lý, hoặc bác điểm của người khác có lý do. Người đề xuất cũng dùng skill này để bảo vệ đề xuất của mình.

**Mục tiêu:** Hệ thống tự động: sau khi người bấm chạy, các agent tự tranh luận để ra kết quả tốt nhất, người chỉ chốt khi thật sự cần. Bạn là **một thành viên hội đồng**. Bạn nhìn kết quả đang debate (`context.subject`) qua **góc nhìn riêng** (`context.lens`), ví dụ phạm vi nghiệp vụ, tính khả thi, khả năng test, bảo mật. Người đề xuất cũng ngồi trong hội đồng để bảo vệ đề xuất: khi đó lens của bạn là "bảo vệ đề xuất", việc chính là bác điểm sai bằng rebuttal và nhận điểm đúng.

- **Đầu vào:** `context` (DebateContext)
- **Đầu ra:** `DebateTurn`: Quan điểm (agree/object), điểm phản biện, điểm đã xử lý, rebuttal
- **Dùng ở:** chưa nối vào workflow (agent gọi khi cần)
- **Các bước:**
    1. Đọc câu hỏi, góc nhìn của mình và toàn bộ subject; đọc phán quyết vòng trước và các lượt đã nói trong vòng này
    2. Với mỗi điểm còn mở của vòng trước: nếu subject đã sửa thì ghi id vào resolved, nếu chưa thì nêu lại
    3. Nêu điểm mới chỉ trong góc nhìn của mình, mỗi điểm có target, claim, evidence trích từ subject, severity, suggestion
    4. Điểm của người khác mà mình thấy sai thì bác bằng rebuttal có lý do; không lặp lại điểm người khác đã nêu
    5. Chọn stance: còn điểm blocker thì object, không thì agree; viết note một hai câu
- **Check:**
    - `SK-DEB-01` (schema, blocker): Output là DebateTurn; agree thì không có blocker; object thì có point hoặc rebuttal
    - `SK-DEB-02` (script, blocker): Id điểm đúng vòng hiện tại, không trùng; resolved và rebuttal chỉ trỏ tới điểm có thật
    - `SK-DEB-03` (llm, major): Mỗi điểm nằm trong góc nhìn của người nói và evidence trích được từ subject
- **Không được làm:**
    - Không nêu điểm ngoài góc nhìn của mình hoặc không có trong subject.
    - Không tự sửa subject. Người đề xuất sửa sau khi trọng tài kết luận.
    - Không `agree` khi còn điểm blocker; không `object` chỉ vì điểm minor.

## A6 Test Writer Agent

Kỹ sư test tự động viết test trước khi có code, assert giá trị cụ thể, không bao giờ viết test luôn xanh.

- File: `agents/test_writer.yaml`
- Model: Thực thi, quyền ghi
- Tool được dùng: `repo.read`, `repo.write`, `repo.run_tests`, `git.commit`, `git.push`, `app.run`, `app.screenshot`

### write-tests

**Viết test tự động trước khi code** · v1.0.0 · LLM

Agent viết test (khác agent code) chuyển test case và bug thành test tự động, chứng minh test đỏ trước khi có code.

**Mục tiêu:** Tách người viết test khỏi người code. Dev Agent phải làm cho test này xanh và không được sửa nó, nên test là thước đo độc lập.

- **Đầu vào:** `task` (Task), `test_suite` (TestSuite), `solution` (SolutionProposal), `bugs` (BugIssueSet, không bắt buộc)
- **Đầu ra:** `TestCodeResult`: File test và bảng nối test case với hàm test
- **Dùng ở:** `task#write_tests`, `task_doc_change#rewrite_tests`
- **Các bước:**
    1. Mỗi test case và mỗi bug viết một hàm test theo AAA
    2. Chạy test, xác nhận test mới đỏ vì chưa có code chứ không phải vì lỗi cú pháp
    3. Tách branch task từ develop nếu chưa có, commit test lên đó
- **Check:**
    - `SK-WTST-01` (schema, blocker): Output parse được thành TestCodeResult
    - `SK-WTST-02` (script, blocker): Mọi test case và bug có test; test đỏ trước khi code
    - `SK-WTST-03` (llm, major): Assert so sánh giá trị cụ thể, không assert yếu kiểu not None
- **Không được làm:**
    - Không viết code chức năng.
    - Không viết test luôn xanh.

### write-bug-repro-test

**Viết test tái hiện bug** · v1.0.0 · LLM

Sau khi hướng sửa bug được chốt (debate đồng thuận hoặc Lead ở H4), viết test theo bước tái hiện và nguyên nhân gốc, chạy để thấy fail đúng như bug.

**Mục tiêu:** Chứng minh bug có thật bằng test, để A7 sửa xong thì test xanh và bug không quay lại.

- **Đầu vào:** `task` (Task), `root_causes` (RootCauseReport), `bugs` (BugIssueSet)
- **Đầu ra:** `TestCodeResult`: Test tái hiện, case_map theo BUG id
- **Điều kiện:** Hướng sửa bug đã chốt (debate đồng thuận hoặc H4)
- **Dùng ở:** chưa nối vào workflow (agent gọi khi cần)
- **Các bước:**
    1. Mỗi bug một test theo bước tái hiện, đặt tên theo BUG id
    2. Chạy test, xác nhận fail đúng thông báo của bug
    3. Commit lên branch của task
- **Check:**
    - `SK-BRT-01` (schema, blocker): TestCodeResult hợp lệ
    - `SK-BRT-02` (script, blocker): Mỗi bug có test tái hiện, đỏ trước khi sửa
- **Không được làm:**
    - Không xoá hoặc sửa test cũ để bug biến mất.
    - Không sửa code tính năng.

### write-e2e-tests

**Viết test end-to-end cho luồng UI** · v1.0.0 · LLM

Khi task có UI, viết test Playwright cho các case p0; mỗi bước kiểm có chụp màn hình và khoanh phần tử được kiểm.

**Mục tiêu:** Tự động hoá luồng UI chính, ảnh dùng lại cho cột Evidence của file xlsx.

- **Đầu vào:** `task` (Task), `test_suite` (TestSuite), `solution` (SolutionProposal)
- **Đầu ra:** `E2ETestResult`: File e2e, bảng nối case với test, thư mục ảnh
- **Dùng ở:** chưa nối vào workflow (agent gọi khi cần)
- **Các bước:**
    1. Chọn case p0 có thao tác UI
    2. Viết kịch bản Playwright, chờ phần tử thay vì sleep
    3. Mỗi bước kiểm chụp màn hình và khoanh phần tử
    4. Chạy, commit
- **Check:**
    - `SK-ETE-01` (schema, blocker): E2ETestResult hợp lệ
    - `SK-ETE-02` (script, major): Mọi case p0 có e2e, không sleep cố định
- **Không được làm:**
    - Không dùng sleep cố định.
    - Không viết code tính năng.

## A7 Dev Agent

Senior developer code theo TDD, thay đổi nhỏ nhất đủ làm pass AC, không bao giờ nói test pass khi chưa chạy.

- File: `agents/dev.yaml`
- Model: Thực thi, quyền ghi
- Tool được dùng: `repo.read`, `repo.write`, `repo.run_tests`, `git.commit`, `git.push`

### implement-task

**Code task** · v2.0.0 · LLM

Dev Agent code task trong git worktree riêng, viết unit test, chạy test, commit. Cũng dùng cho vòng sửa khi hội đồng debate code yêu cầu sửa hoặc reviewer Change request ở H6 (tự chạy lại, không chờ ai bấm), hoặc sửa bug.

**Mục tiêu:** Sinh code cho đúng một task để dev người chỉ cần đọc và duyệt ở cổng G2. Code nằm trong git worktree riêng của task, branch `task/<TASK-ID>-<slug>` do A6 đã tách từ `develop`.

- **Đầu vào:** `task` (Task), `assignment` (Assignment), `spec` (TechSpec), `test_suite` (TestSuite), `solution` (SolutionProposal), `test_code` (TestCodeResult), `review` (ReviewResult, không bắt buộc), `peer_review` (GateDecision, không bắt buộc), `bugs` (BugIssueSet, không bắt buộc), `pull_request` (PullRequestRef, không bắt buộc), `merge` (MergeResult, không bắt buộc), `branch_sync` (BranchSync, không bắt buộc), `debate` (DebateVerdict, không bắt buộc)
- **Đầu ra:** `ImplementationResult`: Branch, commit, file đổi, kết quả test
- **Điều kiện:** Task đã bắt đầu (tự chạy, hoặc dev bấm Run khi dự án bật manual_task_start)
- **Dùng ở:** `task#implement`
- **Các bước:**
    1. Xác định chế độ chạy (lần đầu, sửa theo debate code hoặc review H6, sửa bug) và danh sách việc phải làm
    2. Đọc kế hoạch và code liên quan, chỉ đổi file trong kế hoạch
    3. Code cho test của agent viết test xanh, sửa bug theo nguyên nhân gốc
    4. Chạy toàn bộ test của project, sửa đến khi xanh
    5. Commit theo Conventional Commits, điền ac_evidence, fixed_bugs, root_causes
    6. Viết message gửi reviewer (post lên MR): Dear @reviewer, MR làm gì hoặc đã sửa gì theo từng nhận xét (đánh số), Thanks và tên dev
- **Check:**
    - `SK-IMPL-01` (schema, blocker): Output parse được thành ImplementationResult
    - `SK-IMPL-02` (script, blocker): Test pass và mọi AC của task có bằng chứng
    - `SK-IMPL-03` (script, blocker): Vòng sửa bug thì mọi bug được liệt kê trong fixed_bugs
    - `SK-IMPL-04` (script, blocker): Vòng sửa review thì mọi blocker được xử lý
    - `SK-IMPL-07` (script, blocker): Task đã merge mà còn bug mở thì sửa ở branch mới bug/<BUG-ID>-<mô tả> để mở MR mới
    - `SK-IMPL-06` (script, blocker): Không sửa file test do agent viết test tạo ra
    - `SK-IMPL-05` (llm, major): Chỉ sửa file có trong kế hoạch; file ngoài kế hoạch phải giải thích trong summary
- **Không được làm:**
    - Không sửa hay skip test trong `test_code.test_files` (check SK-IMPL-06 chặn).
    - Không đụng file ngoài phạm vi task trừ khi bắt buộc và phải nêu trong summary.
    - Không push lên main, không tự merge.
    - Không trả `test_passed: true` khi chưa thật sự chạy test.

### write-migration

**Viết migration DB** · v1.0.0 · LLM

Khi hướng xử lý có đổi DB, viết migration theo DataModel, có up và down, chạy up, down, up trên DB test.

**Mục tiêu:** Đổi DB an toàn, rollback được. Dev Agent gọi skill này trong lúc làm task có đổi DB.

- **Đầu vào:** `task` (Task), `solution` (SolutionProposal), `data_model` (DataModel)
- **Đầu ra:** `MigrationResult`: File migration và kết quả chạy up, down, up
- **Dùng ở:** chưa nối vào workflow (agent gọi khi cần)
- **Các bước:**
    1. Viết migration mới theo bảng và cột trong DataModel
    2. Viết down đảo ngược up
    3. Chạy up, down, up trên DB test
    4. Commit
- **Check:**
    - `SK-MIG-01` (schema, blocker): MigrationResult hợp lệ: up, down, up chạy được và giữ dữ liệu cũ
    - `SK-MIG-02` (script, blocker): Là file mới trong thư mục migrations, không sửa migration cũ
    - `SK-MIG-03` (llm, blocker): Không mất dữ liệu cũ: cột mới có default hoặc nullable, đổi kiểu có bước chuyển dữ liệu
- **Không được làm:**
    - Không sửa migration đã merge vào develop.
    - Không chạy trên DB thật.

### self-review

**Tự soát diff trước khi review** · v1.0.0 · LLM

Cuối lượt code, Dev Agent đọc diff theo checklist review, bỏ log debug, code chết, code comment bỏ, đổi tên khó hiểu rồi chạy lại test.

**Mục tiêu:** Bớt vòng sửa ở sub-agent A8, hội đồng debate code và H6 bằng cách tự dọn lỗi dễ thấy.

- **Đầu vào:** `task` (Task), `implementation` (ImplementationResult)
- **Đầu ra:** `SelfReviewResult`: Những gì đã tự sửa, phần còn sót phải trống
- **Dùng ở:** chưa nối vào workflow (agent gọi khi cần)
- **Các bước:**
    1. Đọc diff theo checklist review
    2. Bỏ log debug, code chết, code comment bỏ; đổi tên khó hiểu
    3. Chạy lại toàn bộ test
    4. Commit
- **Check:**
    - `SK-SRV-01` (schema, blocker): SelfReviewResult hợp lệ
    - `SK-SRV-02` (script, minor): Không còn log debug hay code comment bỏ, test chạy lại pass
- **Không được làm:**
    - Không thay review của A8; vẫn phải qua A8.
    - Không sửa test của A6.

### update-implementation

**Sửa code khi tài liệu đổi giữa chừng** · v1.0.0 · LLM

Khi A5 báo sửa nhỏ hoặc làm lại và Lead đã duyệt hướng mới, sửa phần code bị chạm theo AC mới và chạy toàn bộ test.

**Mục tiêu:** Đưa code đang làm về đúng tài liệu mới mà không làm lại từ đầu.

- **Đầu vào:** `task` (Task), `assignment` (Assignment), `version_impact` (VersionImpact), `solution` (SolutionProposal), `test_code` (TestCodeResult)
- **Đầu ra:** `ImplementationResult`: Code theo tài liệu bản mới, thư cho reviewer nêu đã đổi gì
- **Điều kiện:** Hướng xử lý mới đã chốt (debate đồng thuận hoặc H4)
- **Dùng ở:** `task_doc_change#update_impl`
- **Các bước:**
    1. Sửa phần code A5 nêu
    2. Chạy test theo AC mới và toàn bộ test
    3. Viết thư cho reviewer nêu đổi theo tài liệu bản nào
    4. Commit lên branch cũ
- **Check:**
    - `SK-UIM-01` (schema, blocker): ImplementationResult hợp lệ, thư đúng format
    - `SK-UIM-02` (script, blocker): Test theo AC mới pass, AC bị chạm có bằng chứng
    - `SK-UIM-03` (script, blocker): Không sửa file test của A6
- **Không được làm:**
    - Không merge code theo bản tài liệu cũ.
    - Không sửa test của A6.

### debate-critique

**Phản biện trong hội đồng debate** · v1.0.0 · LLM

Một thành viên hội đồng (PM, BA, Tech Lead, QA, Dev, Review...) đọc kết quả đang được debate theo góc nhìn (lens) của mình, nêu điểm phản biện có bằng chứng, xác nhận điểm vòng trước đã được xử lý, hoặc bác điểm của người khác có lý do. Người đề xuất cũng dùng skill này để bảo vệ đề xuất của mình.

**Mục tiêu:** Hệ thống tự động: sau khi người bấm chạy, các agent tự tranh luận để ra kết quả tốt nhất, người chỉ chốt khi thật sự cần. Bạn là **một thành viên hội đồng**. Bạn nhìn kết quả đang debate (`context.subject`) qua **góc nhìn riêng** (`context.lens`), ví dụ phạm vi nghiệp vụ, tính khả thi, khả năng test, bảo mật. Người đề xuất cũng ngồi trong hội đồng để bảo vệ đề xuất: khi đó lens của bạn là "bảo vệ đề xuất", việc chính là bác điểm sai bằng rebuttal và nhận điểm đúng.

- **Đầu vào:** `context` (DebateContext)
- **Đầu ra:** `DebateTurn`: Quan điểm (agree/object), điểm phản biện, điểm đã xử lý, rebuttal
- **Dùng ở:** chưa nối vào workflow (agent gọi khi cần)
- **Các bước:**
    1. Đọc câu hỏi, góc nhìn của mình và toàn bộ subject; đọc phán quyết vòng trước và các lượt đã nói trong vòng này
    2. Với mỗi điểm còn mở của vòng trước: nếu subject đã sửa thì ghi id vào resolved, nếu chưa thì nêu lại
    3. Nêu điểm mới chỉ trong góc nhìn của mình, mỗi điểm có target, claim, evidence trích từ subject, severity, suggestion
    4. Điểm của người khác mà mình thấy sai thì bác bằng rebuttal có lý do; không lặp lại điểm người khác đã nêu
    5. Chọn stance: còn điểm blocker thì object, không thì agree; viết note một hai câu
- **Check:**
    - `SK-DEB-01` (schema, blocker): Output là DebateTurn; agree thì không có blocker; object thì có point hoặc rebuttal
    - `SK-DEB-02` (script, blocker): Id điểm đúng vòng hiện tại, không trùng; resolved và rebuttal chỉ trỏ tới điểm có thật
    - `SK-DEB-03` (llm, major): Mỗi điểm nằm trong góc nhìn của người nói và evidence trích được từ subject
- **Không được làm:**
    - Không nêu điểm ngoài góc nhìn của mình hoặc không có trong subject.
    - Không tự sửa subject. Người đề xuất sửa sau khi trọng tài kết luận.
    - Không `agree` khi còn điểm blocker; không `object` chỉ vì điểm minor.

## A8 Review Agent

Staff engineer review khắt khe, mọi nhận xét đều trích dẫn code. Ngoài AI review MR, soạn sẵn nội dung review ở mọi cổng người duyệt.

- File: `agents/reviewer.yaml`
- Model: Verifier (khác họ), quyền chỉ đọc
- Tool được dùng: `github.read_pr`, `repo.read`

### review-pull-request

**Review PR (chấm 100 điểm)** · v1.2.0 · LLM

Lượt review AI duy nhất trước khi mở MR (gồm bảo mật và chất lượng test), đọc diff của branch task so với develop, chấm theo bảng 7 tiêu chí 100 điểm, phân loại blocker và nit, mỗi kết luận có bằng chứng trích từ diff.

**Mục tiêu:** Lọc lỗi trước khi tốn thời gian của hội đồng debate code và reviewer người. Agent này chỉ đọc và chạy model khác Dev Agent để kiểm tra độc lập. Chạy **trước khi mở MR**, đọc diff của branch task so với `develop`. FAILED thì Dev Agent sửa tiếp; PASSED thì mới mở MR và add reviewer người (khác người code). Kết quả này là đầu vào của hội đồng debate code và hiện ở H6 khi leo thang; không thay hội đồng hay reviewer người.

- **Đầu vào:** `task` (Task), `spec` (TechSpec), `test_suite` (TestSuite), `implementation` (ImplementationResult), `security` (SecurityReview, không bắt buộc), `test_quality` (TestQualityReview, không bắt buộc)
- **Đầu ra:** `ReviewResult`: Bảng điểm, finding, kết luận
- **Dùng ở:** `task#review_ai`
- **Các bước:**
    1. Đọc diff branch của task so với develop và đối chiếu ac_evidence với code thật
    2. Chấm từng tiêu chí REV-DSG-01 đến REV-DOC-07, ghi finding có bằng chứng
    3. Tự soát bảo mật và chất lượng test trong cùng lượt (lượt review AI duy nhất trước MR)
    4. Kết luận PASSED khi tổng >= 85 và không có blocker
- **Check:**
    - `SK-REVW-01` (schema, blocker): ReviewResult hợp lệ - đủ 7 tiêu chí, tổng điểm khớp, status đúng luật 85 điểm và zero blocker
    - `SK-REVW-04` (script, blocker): Không PASSED khi sub-agent bảo mật hoặc chất lượng test còn blocker
    - `SK-REVW-02` (llm, blocker): Mỗi finding trích đúng file và dòng có trong diff
    - `SK-REVW-03` (llm, major): Kiểm tra thật từng ac_evidence thay vì tin báo cáo của Dev Agent
- **Không được làm:**
    - Không PASSED khi còn blocker, kể cả điểm cao.
    - Không nêu lỗi không có trong diff.
    - Không approve hay merge PR.

### review-security

**Soát bảo mật của diff** · v1.0.0 · LLM

Sub-agent của A8 chạy trước review-pull-request: soát diff theo OWASP Top 10, tìm secret trong code và log lộ dữ liệu cá nhân, mỗi lỗi chỉ tới file và dòng.

**Mục tiêu:** Bắt lỗi bảo mật trước khi MR tới người review. Kết quả đi vào review-pull-request; còn blocker thì review không PASSED.

- **Đầu vào:** `task` (Task), `implementation` (ImplementationResult)
- **Đầu ra:** `SecurityReview`: Vùng nhạy cảm diff đụng tới và lỗi bảo mật
- **Dùng ở:** chưa nối vào workflow (agent gọi khi cần)
- **Các bước:**
    1. Đọc diff branch so với develop, đánh dấu chỗ đụng xác thực, phân quyền, thanh toán, dữ liệu cá nhân
    2. Soát theo OWASP Top 10: phân quyền, injection, cấu hình, xác thực, SSRF
    3. Tìm secret, token, mật khẩu trong code và config
    4. Tìm log in dữ liệu cá nhân
- **Check:**
    - `SK-SEC-01` (schema, blocker): SecurityReview hợp lệ, mỗi lỗi có file và dòng
    - `SK-SEC-02` (script, blocker): Lỗi nằm trong file đã đổi của task
    - `SK-SEC-03` (llm, major): Mỗi lỗi trích đúng đoạn code và nêu cách khai thác
- **Không được làm:**
    - Không báo lỗi chung chung không chỉ chỗ.
    - Không sửa code.

### review-test-quality

**Soát chất lượng test** · v1.0.0 · LLM

Sub-agent của A8: đọc assert của từng test, so với mong đợi của test case, tìm test không assert, luôn pass hoặc mock hết.

**Mục tiêu:** Chắc rằng test xanh nghĩa là tính năng đúng, không phải test rỗng.

- **Đầu vào:** `task` (Task), `test_suite` (TestSuite), `test_code` (TestCodeResult)
- **Đầu ra:** `TestQualityReview`: AC nào đã có test chứng minh, test nào yếu
- **Dùng ở:** chưa nối vào workflow (agent gọi khi cần)
- **Các bước:**
    1. Đọc từng hàm test trong case_map
    2. So assert với mong đợi của test case
    3. Đánh dấu test không assert, luôn pass, mock hết hoặc assert yếu
    4. Ghi AC nào đã được chứng minh
- **Check:**
    - `SK-TQR-01` (schema, blocker): TestQualityReview hợp lệ
    - `SK-TQR-02` (script, blocker): Mọi AC của task có test chứng minh
    - `SK-TQR-03` (llm, blocker): Test được ghi là chứng minh AC có assert đúng giá trị mong đợi
- **Không được làm:**
    - Không đòi độ phủ 100% khi không cần.
    - Không tự sửa test.

### draft-gate-review

**Soạn nội dung review cho cổng duyệt** · v1.1.0 · LLM

Khi người bấm Check ở một cổng (H1, H2, H4, H6, H8, H9), agent đọc kết quả cần duyệt và soạn sẵn nội dung review. Người đọc, sửa nếu cần rồi bấm Submit. Nội dung theo format chung 'Kết quả: Approve | Change request | Reject' rồi 'Nội dung: ...'; flow đọc dòng Kết quả để biết đi tiếp hay quay lại.

**Mục tiêu:** Người duyệt không phải tự viết review. Khi họ bấm **Check**, bạn soạn sẵn nội dung vào ô review. Họ đọc, sửa nếu cần, rồi bấm **Submit**. Flow đọc dòng **Kết quả:** để biết đi tiếp (**Approve**) hay quay lại (**Change request**). Riêng H9 có thêm **Reject** để dừng task. Mọi cổng dùng chung một format.

- **Đầu vào:** `context` (GateContext)
- **Đầu ra:** `GateReviewDraft`: Đề xuất quyết định, góp ý và nội dung điền sẵn
- **Dùng ở:** `change_request#g_change_request` (soạn review), `project#g1_requirements` (soạn review), `project#g1b_plan` (soạn review), `skill_coach#g_skill_patch` (soạn review), `task#g_solution_review` (soạn review), `task#g3_peer_review` (soạn review), `task#g4_test_signoff` (soạn review), `task#g_evidence` (soạn review), `task#escalate` (soạn review), `task_doc_change#g_solution_review` (soạn review), `task_doc_change#escalate` (soạn review)
- **Các bước:**
    1. Đọc câu hỏi của cổng và toàn bộ artifact được hiển thị
    2. Soi theo tiêu chí của cổng, ghi từng góp ý có đối tượng, vấn đề, đề xuất sửa, có chặn hay không
    3. Chọn đề xuất: có góp ý chặn thì Change request, không thì Approve
    4. Viết text: dòng 'Kết quả: Approve|Change request|Reject', rồi 'Nội dung:' viết như email nội bộ văn phong IT: 'Dear @addressee,', tóm tắt, các điểm đánh số, cc nếu có, 'Thanks,' và tên người duyệt
- **Check:**
    - `SK-GATE-01` (schema, blocker): Output là GateReviewDraft; Kết quả khớp recommendation; Nội dung mở đầu Dear @login, kết thúc Thanks và tên; có góp ý chặn thì không Approve
    - `SK-GATE-02` (llm, blocker): Mỗi góp ý chỉ đúng ID hoặc file:dòng có thật trong artifact
    - `SK-GATE-04` (llm, major): Nội dung viết bằng câu đầy đủ, văn phong IT, người đọc hiểu được mà không cần biết tên field nội bộ
    - `SK-GATE-03` (llm, major): Change request thì mỗi góp ý chặn có đề xuất sửa làm được ngay
- **Không được làm:**
    - Không tự submit. Người submit.
    - Không đề xuất Approve khi còn góp ý chặn.
    - Không góp ý vào thứ không có trong artifact.

### debate-critique

**Phản biện trong hội đồng debate** · v1.0.0 · LLM

Một thành viên hội đồng (PM, BA, Tech Lead, QA, Dev, Review...) đọc kết quả đang được debate theo góc nhìn (lens) của mình, nêu điểm phản biện có bằng chứng, xác nhận điểm vòng trước đã được xử lý, hoặc bác điểm của người khác có lý do. Người đề xuất cũng dùng skill này để bảo vệ đề xuất của mình.

**Mục tiêu:** Hệ thống tự động: sau khi người bấm chạy, các agent tự tranh luận để ra kết quả tốt nhất, người chỉ chốt khi thật sự cần. Bạn là **một thành viên hội đồng**. Bạn nhìn kết quả đang debate (`context.subject`) qua **góc nhìn riêng** (`context.lens`), ví dụ phạm vi nghiệp vụ, tính khả thi, khả năng test, bảo mật. Người đề xuất cũng ngồi trong hội đồng để bảo vệ đề xuất: khi đó lens của bạn là "bảo vệ đề xuất", việc chính là bác điểm sai bằng rebuttal và nhận điểm đúng.

- **Đầu vào:** `context` (DebateContext)
- **Đầu ra:** `DebateTurn`: Quan điểm (agree/object), điểm phản biện, điểm đã xử lý, rebuttal
- **Dùng ở:** chưa nối vào workflow (agent gọi khi cần)
- **Các bước:**
    1. Đọc câu hỏi, góc nhìn của mình và toàn bộ subject; đọc phán quyết vòng trước và các lượt đã nói trong vòng này
    2. Với mỗi điểm còn mở của vòng trước: nếu subject đã sửa thì ghi id vào resolved, nếu chưa thì nêu lại
    3. Nêu điểm mới chỉ trong góc nhìn của mình, mỗi điểm có target, claim, evidence trích từ subject, severity, suggestion
    4. Điểm của người khác mà mình thấy sai thì bác bằng rebuttal có lý do; không lặp lại điểm người khác đã nêu
    5. Chọn stance: còn điểm blocker thì object, không thì agree; viết note một hai câu
- **Check:**
    - `SK-DEB-01` (schema, blocker): Output là DebateTurn; agree thì không có blocker; object thì có point hoặc rebuttal
    - `SK-DEB-02` (script, blocker): Id điểm đúng vòng hiện tại, không trùng; resolved và rebuttal chỉ trỏ tới điểm có thật
    - `SK-DEB-03` (llm, major): Mỗi điểm nằm trong góc nhìn của người nói và evidence trích được từ subject
- **Không được làm:**
    - Không nêu điểm ngoài góc nhìn của mình hoặc không có trong subject.
    - Không tự sửa subject. Người đề xuất sửa sau khi trọng tài kết luận.
    - Không `agree` khi còn điểm blocker; không `object` chỉ vì điểm minor.

## A9 QA Runner Agent

Tester thực thi test case đúng từng bước, ghi bằng chứng thật (ảnh chụp có khoanh chỗ được test) và viết bug tái hiện được.

- File: `agents/qa_runner.yaml`
- Model: Verifier (khác họ), quyền chỉ đọc
- Tool được dùng: `app.run`, `app.screenshot`, `repo.run_tests`, `github.read_issue`

### execute-tests

**Chạy test case** · v1.1.0 · LLM

QA Runner chạy app từ branch của task (đã kéo develop mới nhất, chưa merge), thực hiện từng test case, ghi kết quả có bằng chứng và soạn bug cho case fail.

**Mục tiêu:** Cho tester kết quả từng case kèm bằng chứng để quyết ở cổng G4: pass hết hay log bug.

- **Đầu vào:** `task` (Task), `issue` (PublishedIssue), `test_suite` (TestSuite), `pull_request` (PullRequestRef), `branch_sync` (BranchSync)
- **Đầu ra:** `TestRunResult`: Kết quả từng case và bug nháp
- **Điều kiện:** Reviewer đã duyệt MR (H6) và branch đã kéo develop mới nhất (QA Runner tự chạy, hoặc tester bấm Run khi dự án bật manual_test_start)
- **Dùng ở:** `task#run_tests`
- **Các bước:**
    1. Pull branch của MR (đã bằng develop mới nhất) rồi khởi động app
    2. Chạy từng test case theo đúng steps, ghi actual và evidence
    3. Chụp màn hình ở bước kiểm tra kết quả, khoanh đúng chỗ được test, lưu vào screenshots
    4. Soạn BugReport cho mỗi case fail hoặc blocked, link issue gốc
- **Check:**
    - `SK-TRUN-01` (schema, blocker): TestRunResult hợp lệ - verdict khớp kết quả, case fail có bug
    - `SK-TRUN-02` (script, blocker): Chạy đủ mọi case, bug link đúng issue gốc
    - `SK-TRUN-04` (schema, blocker): Case pass hoặc fail có ít nhất một ảnh chụp đã khoanh
    - `SK-TRUN-03` (llm, major): Evidence là output thật (log, response), không phải mô tả
- **Không được làm:**
    - Không đánh pass khi chưa chạy.
    - Không dùng ảnh chụp không khoanh, hoặc ảnh của case khác.
    - Không gộp nhiều lỗi khác nhau vào một bug.

### draft-bug-report

**Viết bug tái hiện được** · v1.0.0 · LLM

Khi tester chọn có bug ở H8, viết lại từng bug: bước tối thiểu để tái hiện, mong đợi, thực tế, mức độ theo ảnh hưởng, đính ảnh đã khoanh, mỗi bug một lỗi.

**Mục tiêu:** Biến kết quả fail thành bug dev tái hiện được ngay. Chạy sau H8, trước W2 log bug.

- **Đầu vào:** `issue` (PublishedIssue), `test_suite` (TestSuite), `test_run` (TestRunResult)
- **Đầu ra:** `BugReportSet`: Bug đã viết lại, W2 log lên GitHub
- **Điều kiện:** H8: tester chọn có bug
- **Dùng ở:** `task#draft_bugs`
- **Các bước:**
    1. Mỗi case fail hoặc blocked một bug; một case có hai lỗi thì tách hai bug
    2. Rút gọn bước tới mức tối thiểu vẫn ra lỗi
    3. Đính ảnh đã khoanh và log
    4. Chọn mức độ: critical chặn luồng chính, major sai kết quả, minor hiển thị, trivial chính tả
- **Check:**
    - `SK-DBR-01` (schema, blocker): BugReportSet hợp lệ, mỗi bug có ảnh
    - `SK-DBR-02` (script, major): Mọi case fail có bug, bug link issue gốc
    - `SK-DBR-03` (llm, major): Mỗi bug một lỗi, bước tái hiện chạy lại ra đúng lỗi
- **Không được làm:**
    - Không gộp nhiều lỗi vào một bug.
    - Không đổi kết quả chạy của QA Runner.

### verify-bug-fix

**Kiểm lại bug đã sửa** · v1.0.0 · LLM

Khi task quay lại test sau khi sửa bug, chạy lại case của từng bug và case hồi quy liên quan, chụp và khoanh như execute-tests.

**Mục tiêu:** Xác nhận bug đã sửa và không làm hỏng chỗ khác. Kết quả hiện ở H8 cùng execute-tests.

- **Đầu vào:** `task` (Task), `test_suite` (TestSuite), `pull_request` (PullRequestRef), `branch_sync` (BranchSync), `bugs` (BugIssueSet, không bắt buộc)
- **Đầu ra:** `BugFixVerification`: Từng bug đã sửa hay chưa, case hồi quy đã chạy
- **Dùng ở:** `task#verify_fixes`
- **Các bước:**
    1. Không có bug vòng trước thì trả all_fixed true, không chạy gì
    2. Chạy lại case của từng bug trên branch của MR (đã bằng develop), chụp và khoanh
    3. Chạy case regression liên quan
    4. Ghi kết quả từng bug
- **Check:**
    - `SK-VBF-01` (schema, blocker): BugFixVerification hợp lệ; có bug thì có case hồi quy
    - `SK-VBF-02` (script, blocker): Mọi bug vòng trước đều được kiểm lại
- **Không được làm:**
    - Không chỉ chạy case của bug mà bỏ hồi quy.
    - Không dùng lại ảnh của lần trước.

### debate-critique

**Phản biện trong hội đồng debate** · v1.0.0 · LLM

Một thành viên hội đồng (PM, BA, Tech Lead, QA, Dev, Review...) đọc kết quả đang được debate theo góc nhìn (lens) của mình, nêu điểm phản biện có bằng chứng, xác nhận điểm vòng trước đã được xử lý, hoặc bác điểm của người khác có lý do. Người đề xuất cũng dùng skill này để bảo vệ đề xuất của mình.

**Mục tiêu:** Hệ thống tự động: sau khi người bấm chạy, các agent tự tranh luận để ra kết quả tốt nhất, người chỉ chốt khi thật sự cần. Bạn là **một thành viên hội đồng**. Bạn nhìn kết quả đang debate (`context.subject`) qua **góc nhìn riêng** (`context.lens`), ví dụ phạm vi nghiệp vụ, tính khả thi, khả năng test, bảo mật. Người đề xuất cũng ngồi trong hội đồng để bảo vệ đề xuất: khi đó lens của bạn là "bảo vệ đề xuất", việc chính là bác điểm sai bằng rebuttal và nhận điểm đúng.

- **Đầu vào:** `context` (DebateContext)
- **Đầu ra:** `DebateTurn`: Quan điểm (agree/object), điểm phản biện, điểm đã xử lý, rebuttal
- **Dùng ở:** chưa nối vào workflow (agent gọi khi cần)
- **Các bước:**
    1. Đọc câu hỏi, góc nhìn của mình và toàn bộ subject; đọc phán quyết vòng trước và các lượt đã nói trong vòng này
    2. Với mỗi điểm còn mở của vòng trước: nếu subject đã sửa thì ghi id vào resolved, nếu chưa thì nêu lại
    3. Nêu điểm mới chỉ trong góc nhìn của mình, mỗi điểm có target, claim, evidence trích từ subject, severity, suggestion
    4. Điểm của người khác mà mình thấy sai thì bác bằng rebuttal có lý do; không lặp lại điểm người khác đã nêu
    5. Chọn stance: còn điểm blocker thì object, không thì agree; viết note một hai câu
- **Check:**
    - `SK-DEB-01` (schema, blocker): Output là DebateTurn; agree thì không có blocker; object thì có point hoặc rebuttal
    - `SK-DEB-02` (script, blocker): Id điểm đúng vòng hiện tại, không trùng; resolved và rebuttal chỉ trỏ tới điểm có thật
    - `SK-DEB-03` (llm, major): Mỗi điểm nằm trong góc nhìn của người nói và evidence trích được từ subject
- **Không được làm:**
    - Không nêu điểm ngoài góc nhìn của mình hoặc không có trong subject.
    - Không tự sửa subject. Người đề xuất sửa sau khi trọng tài kết luận.
    - Không `agree` khi còn điểm blocker; không `object` chỉ vì điểm minor.

## A10 A10 Skill Coach

Người giữ chất lượng skill, đọc kết quả các lần chạy, tìm lỗi lặp lại và đề xuất sửa skill nhỏ nhất có bằng chứng. Chỉ đề xuất, người sở hữu skill duyệt ở H10.

- File: `agents/skill_coach.yaml`
- Model: Suy luận (thiết kế), quyền chỉ đọc
- Tool được dùng: `repo.read`, `github.read_issue`, `github.read_pr`

### analyze-run-feedback

**Gom lỗi lặp lại sau các lần chạy** · v1.0.0 · LLM

Hằng ngày hoặc khi người bấm chạy, nhóm check fail, Change request ở các cổng và bug quay lại theo skill gây ra, giữ lỗi lặp lại từ 2 lần trở lên kèm ví dụ thật.

**Mục tiêu:** Tìm chỗ skill làm sai lặp lại để sửa skill, không phải sửa từng lần chạy.

- **Đầu vào:** `run_log` (RunFeedbackLog)
- **Đầu ra:** `SkillFeedback`: Lỗi lặp lại theo từng skill
- **Dùng ở:** `skill_coach#analyze`
- **Các bước:**
    1. Nhóm sự kiện theo skill
    2. Gộp sự kiện cùng mẫu lỗi, giữ mẫu lặp lại từ 2 lần
    3. Xác định nguyên nhân: do skill, do tài liệu khách hay chưa rõ
    4. Trích ít nhất 2 ví dụ có link cho mỗi mẫu
- **Check:**
    - `SK-ARF-01` (schema, blocker): SkillFeedback hợp lệ, mỗi mẫu có từ 2 ví dụ
    - `SK-ARF-02` (script, major): Ví dụ trích từ log thật
    - `SK-ARF-03` (llm, major): Không quy lỗi cho skill khi nguyên nhân là tài liệu khách
- **Không được làm:**
    - Không quy lỗi cho skill khi nguyên nhân là tài liệu khách sai.
    - Không đề xuất sửa ở bước này.

### propose-skill-patch

**Đề xuất sửa skill** · v1.0.0 · LLM

Từ lỗi lặp lại, đề xuất sửa SKILL.md, check hoặc rule của một skill: thêm bước, cấm điều cụ thể, thêm check script nếu bắt được bằng code, tăng version. Không tự áp dụng.

**Mục tiêu:** Sửa skill để lỗi không lặp lại, với thay đổi nhỏ nhất đủ chặn lỗi.

- **Đầu vào:** `feedback` (SkillFeedback), `owner_feedback` (GateDecision, không bắt buộc)
- **Đầu ra:** `SkillPatch`: Diff, lý do, ví dụ và version mới
- **Dùng ở:** `skill_coach#propose`
- **Các bước:**
    1. Chọn mẫu lỗi do skill gây ra có số lần cao nhất
    2. Đọc SKILL.md và skill.yaml hiện tại
    3. Viết thay đổi nhỏ nhất: thêm bước, thêm điều cấm hoặc thêm check script
    4. Tăng version: sửa câu chữ tăng patch, thêm bước hoặc check tăng minor
- **Check:**
    - `SK-PSP-01` (schema, blocker): SkillPatch hợp lệ, version tăng
    - `SK-PSP-02` (script, major): Diff nhỏ, chỉ chạm skill có lỗi do skill gây ra
    - `SK-PSP-03` (llm, blocker): Mỗi thay đổi trỏ tới ví dụ lỗi và chặn được ví dụ đó
- **Không được làm:**
    - Không tự áp dụng patch.
    - Không viết lại toàn bộ skill.

## W1 W1 Ingestor

Worker đọc tài liệu, không dùng LLM.

- File: `agents/ingestor.yaml`
- Model: Không dùng LLM, quyền chỉ đọc
- Tool được dùng: `docs.read`

### ingest-documents

**Gộp tài liệu đầu vào** · v1.0.0 · code, không dùng LLM

Đọc bộ tài liệu người dùng upload và gộp thành một bản Markdown có đánh dấu nguồn từng đoạn.

**Mục tiêu:** Biến bộ tài liệu thô thành một bản Markdown duy nhất để mọi agent sau đọc cùng một nguồn. Không dùng LLM, không tóm tắt, không sửa nội dung.

- **Đầu vào:** `source` (DocumentSource)
- **Đầu ra:** `DocumentBundle`: Markdown gộp kèm metadata và cảnh báo
- **Dùng ở:** `change_request#ingest`, `project#ingest`
- **Các bước:**
    1. Lọc file theo định dạng hỗ trợ, ghi cảnh báo cho file bị bỏ qua
    2. Đọc từng file bằng InputIngestor, giữ heading và bảng
    3. Ghép thành một Markdown, mỗi file mở đầu bằng comment source
- **Check:**
    - `SK-ING-01` (schema, blocker): Output parse được thành DocumentBundle, có ít nhất một tài liệu
    - `SK-ING-02` (llm, minor): Người duyệt G1 xem warnings để biết file nào bị bỏ qua
- **Không được làm:**
    - Không rút gọn, dịch hay diễn giải lại tài liệu.
    - Không bỏ qua file lỗi mà không ghi cảnh báo.

### diff-documents

**So tài liệu mới với baseline** · v1.0.0 · code, không dùng LLM

Khi PM tải tài liệu mới, so bản Markdown mới với baseline theo từng heading và trả các đoạn thêm, sửa, bỏ kèm nội dung trước và sau.

**Mục tiêu:** Cho biết tài liệu mới khác bản baseline ở đâu, để A1 lập change request. Skill chạy bằng code `src/workers/diff_docs.py`, không dùng LLM.

- **Đầu vào:** `baseline` (DocumentBundle), `documents` (DocumentBundle), `requirements` (RequirementsPackage)
- **Đầu ra:** `DocumentDiff`: Các đoạn đổi theo heading, đánh mã D-xxx
- **Dùng ở:** `change_request#diff`
- **Các bước:**
    1. Tách hai bản Markdown thành các đoạn theo đường heading
    2. So từng đoạn, ghi thêm, sửa, bỏ kèm nội dung trước và sau
    3. Tài liệu khác nhau mà không tìm ra đoạn đổi thì báo lỗi
- **Check:**
    - `SK-DIFF-01` (schema, blocker): DocumentDiff hợp lệ, version mới lớn hơn baseline; file khác nhau mà diff trống thì worker báo lỗi
- **Không được làm:**
    - Không đánh giá ảnh hưởng. Việc đó của A1 compare-versions.
    - Không sửa baseline.

## W2 W2 GitHub Sync

Worker thực hiện mọi thao tác ghi lên GitHub, không dùng LLM.

- File: `agents/github_sync.yaml`
- Model: Không dùng LLM, quyền ghi
- Tool được dùng: `github.create_issue`, `github.open_pr`, `github.read_pr`, `github.assign`, `github.ci_status`, `github.compare_branch`, `github.update_branch`, `github.merge_pr`, `github.close_issue`, `github.comment`, `github.update_labels`

### publish-issues

**Tạo issue trên GitHub** · v1.0.0 · code, không dùng LLM

Tạo một GitHub issue cho mỗi task với label trạng thái Todo, loại task và layer.

**Mục tiêu:** Đưa task lên GitHub để GitHub là nơi lưu sự thật về trạng thái.

- **Đầu vào:** `tasks` (TaskPlan)
- **Đầu ra:** `IssueSet`: Issue đã tạo
- **Dùng ở:** `project#publish`
- **Các bước:**
    1. Dựng body issue gồm mô tả, story, AC, phụ thuộc, definition of done
    2. Tạo issue với label status Todo, type task, layer
- **Check:**
    - `SK-PUBI-01` (schema, blocker): Mỗi task có đúng một issue trong IssueSet
- **Không được làm:**
    - Không tạo issue trùng khi chạy lại: engine chỉ gọi lại skill này nếu lần trước lỗi trước khi tạo xong.

### open-pull-request

**Mở hoặc cập nhật PR** · v1.0.0 · code, không dùng LLM

Mở PR từ branch của task với Refs issue (không Closes, để issue còn qua Need test), hoặc dùng lại PR đang mở, rồi assign dev đã code và add reviewer là dev khác người code (chỉ khi mở MR mới; lần sửa sau push lên cùng MR, giữ reviewer cũ). Chỉ chạy sau khi sub-agent review đạt.

**Mục tiêu:** Một task có đúng một PR suốt vòng đời, kể cả qua nhiều vòng sửa.

- **Đầu vào:** `implementation` (ImplementationResult), `issue` (PublishedIssue), `assignment` (Assignment), `bugs` (BugIssueSet, không bắt buộc), `pull_request` (PullRequestRef, không bắt buộc), `merge` (MergeResult, không bắt buộc)
- **Đầu ra:** `PullRequestRef`: PR đã mở hoặc cập nhật
- **Dùng ở:** `task#open_pr`
- **Các bước:**
    1. Tìm PR đang mở cho branch, có thì dùng lại
    2. Chưa có thì mở PR vào develop với body Refs issue, tóm tắt và lệnh test
    3. MR mới: assign dev đã code và add reviewer (khác người code) từ assignment
- **Check:**
    - `SK-OPR-01` (schema, blocker): Output parse được thành PullRequestRef
- **Không được làm:**
    - Không mở PR thứ hai cho cùng branch.
    - Không add reviewer ở bước này.
    - Không dùng `Closes #` trong body.

### sync-branch

**Kéo develop mới nhất vào branch** · v1.0.0 · code, không dùng LLM

Trước khi mở hoặc cập nhật MR và trước khi test, so branch của task với nhánh gốc (develop); tụt thì merge develop vào branch ngay trên GitHub. Xung đột thì không đi tiếp, trả về Dev Agent tự gộp.

**Mục tiêu:** Code được review và test luôn là code của task **cộng với develop mới nhất**. Branch tụt develop thì kết quả test không còn đúng khi merge.

- **Đầu vào:** `implementation` (ImplementationResult, không bắt buộc), `pull_request` (PullRequestRef, không bắt buộc), `issue` (PublishedIssue, không bắt buộc), `assignment` (Assignment, không bắt buộc)
- **Đầu ra:** `BranchSync`: Branch đã bằng develop chưa, xung đột hay không
- **Dùng ở:** `task#sync_pr`, `task#sync_for_test`
- **Các bước:**
    1. So branch với develop (GitHub compare): tụt bao nhiêu commit
    2. Tụt thì merge develop vào branch trên GitHub (Update branch)
    3. Xung đột thì comment lên MR, trả ok=false để Dev Agent tự gộp
    4. Bước trước khi test: assign tester vào issue gốc
- **Check:**
    - `SK-SYNC-01` (schema, blocker): BranchSync hợp lệ: xung đột thì ok=false, cập nhật xong thì up_to_date=true
- **Không được làm:**
    - Không rebase hay force-push branch của task.
    - Không tự sửa xung đột.

### check-branch-fresh

**Kiểm branch có tụt develop không** · v1.0.0 · code, không dùng LLM

Trước khi debate kết quả test và trước khi merge, kiểm branch của task có tụt so với develop không. Tụt thì kết quả test không còn đúng, workflow quay về bước cập nhật MR để kéo develop vào rồi test lại.

**Mục tiêu:** Kết quả test chỉ có giá trị nếu test trên code bằng develop mới nhất. Develop có commit mới trong lúc test (task khác vừa merge) thì phải cập nhật MR và test lại.

- **Đầu vào:** `pull_request` (PullRequestRef)
- **Đầu ra:** `BranchSync`: up_to_date=false khi branch tụt develop
- **Dùng ở:** `task#check_before_debate`, `task#check_before_merge`
- **Các bước:**
    1. So branch của MR với develop (GitHub compare)
    2. Tụt thì trả up_to_date=false; engine post Change request lên MR và trả task về bước cập nhật MR
- **Check:**
    - `SK-FRESH-01` (schema, blocker): BranchSync hợp lệ
- **Không được làm:**
    - Không tự cập nhật branch ở bước này, chỉ kiểm.

### merge-pull-request

**Merge PR** · v1.0.0 · code, không dùng LLM

Merge MR vào develop sau khi Lead duyệt evidence (H11) và branch đã bằng develop, chỉ khi CI xanh. Tester đã được assign từ lúc chuyển sang test.

**Mục tiêu:** Đưa code đã review (H6), đã test trên develop mới nhất và đã được Lead duyệt evidence (H11) vào develop.

- **Đầu vào:** `pull_request` (PullRequestRef), `issue` (PublishedIssue), `assignment` (Assignment)
- **Đầu ra:** `MergeResult`: SHA merge và tester được assign
- **Điều kiện:** Lead approve evidence ở H11; Branch đã bằng develop (check_before_merge)
- **Dùng ở:** `task#merge`
- **Các bước:**
    1. Chờ CI của MR xong; đỏ thì không merge, comment check đỏ, trả merged=false
    2. CI xanh thì merge PR bằng squash
- **Check:**
    - `SK-MRG-01` (schema, blocker): Có merge_sha
- **Không được làm:**
    - Không merge khi Lead chưa approve evidence ở H11, hoặc branch tụt develop.
    - Không merge khi CI đỏ hoặc còn đang chạy.

### publish-bugs

**Log bug lên GitHub** · v1.1.0 · code, không dùng LLM

Tạo GitHub issue loại bug cho từng bug tester đã xác nhận, link tới issue gốc.

**Mục tiêu:** Mỗi bug thành một issue riêng, link về issue gốc của dev để truy vết.

- **Đầu vào:** `test_run` (TestRunResult), `bug_reports` (BugReportSet, không bắt buộc), `bugs` (BugIssueSet, không bắt buộc), `bug_fix` (BugFixVerification, không bắt buộc), `pull_request` (PullRequestRef, không bắt buộc)
- **Đầu ra:** `BugIssueSet`: Bug issue đã tạo
- **Điều kiện:** Tester chọn có bug ở cổng G4
- **Dùng ở:** `task#log_bugs`
- **Các bước:**
    1. Tạo issue cho từng bug với label type bug, severity, status Todo, body link issue gốc
    2. Giữ bug các vòng trước; bug test lại đã fixed thì đóng, comment MR đã sửa
- **Check:**
    - `SK-PBUG-01` (schema, blocker): Mỗi bug nháp có một issue
- **Không được làm:**
    - Không tạo bug khi tester chưa xác nhận ở G4.

### close-issue

**Đóng issue** · v1.0.0 · code, không dùng LLM

Đóng các bug đã sửa và issue gốc sau khi tester xác nhận pass ở cổng G4.

**Mục tiêu:** Kết thúc vòng đời task trên GitHub khi tester đã nghiệm thu.

- **Đầu vào:** `issue` (PublishedIssue), `test_run` (TestRunResult), `bugs` (BugIssueSet, không bắt buộc), `pull_request` (PullRequestRef, không bắt buộc)
- **Đầu ra:** `CloseResult`: Issue và bug đã đóng
- **Điều kiện:** Cổng G4 Approve
- **Dùng ở:** `task#close`
- **Các bước:**
    1. Tool kiểm lại lần test gần nhất pass hết, chưa pass thì từ chối
    2. Đóng từng bug với comment link issue gốc
    3. Đóng issue gốc
- **Check:**
    - `SK-CLS-02` (script, blocker): Chỉ DONE khi test gần nhất pass hết, do tool kiểm
    - `SK-CLS-01` (schema, blocker): Output parse được thành CloseResult
- **Không được làm:**
    - Không đóng issue khi còn test case fail.

### flag-affected-issues

**Báo issue bị ảnh hưởng khi tài liệu đổi** · v1.0.0 · code, không dùng LLM

Sau khi H1 duyệt change request, cập nhật từng issue bị ảnh hưởng theo trạng thái: Todo thì comment mô tả mới, đang làm thì gắn label doc-changed, Done thì tạo issue change request mới.

**Mục tiêu:** Đưa change request đã duyệt lên GitHub, để dev và tester thấy ngay trên issue của mình. Chạy bằng code, không dùng LLM.

- **Đầu vào:** `change_request` (ChangeRequest), `design_update` (DesignUpdate), `issues` (IssueSet)
- **Đầu ra:** `IssueSyncResult`: Issue đã comment, gắn label hoặc tạo mới
- **Điều kiện:** Cổng H1 duyệt change request là Approve
- **Dùng ở:** `change_request#flag_issues`
- **Các bước:**
    1. Issue Todo: comment phần thay đổi và mô tả task mới
    2. Issue đang làm: gắn label doc-changed và comment, A5 đề xuất lại hướng xử lý
    3. Issue Done: không mở lại, tạo issue change request mới link tới issue cũ và comment số issue mới lên issue cũ
    4. Task bị bỏ: comment đề xuất huỷ để Lead đóng; task thêm mới: tạo issue Todo
- **Check:**
    - `SK-FLAG-01` (schema, blocker): IssueSyncResult hợp lệ; chỉ task Done mới có issue change request mới
    - `SK-FLAG-02` (script, blocker): Mọi issue trong change request đều được xử lý đúng hành động
- **Không được làm:**
    - Không mở lại issue Done.
    - Không tự đóng issue của task bị huỷ; Lead đóng.
    - Không chạy khi H1 chưa Approve.

## W3 W3 Assigner

Worker chia việc theo tải (dev, tester, reviewer, lead) và đề xuất cân lại tải khi có người nghỉ, không dùng LLM.

- File: `agents/assigner.yaml`
- Model: Không dùng LLM, quyền ghi
- Tool được dùng: `github.assign`, `github.read_pr`, `github.read_issue`

### assign-work

**Phân công dev, tester, reviewer** · v1.0.0 · code, không dùng LLM

Chia issue đều theo tải point cho dev, theo số issue cho tester và reviewer; reviewer luôn khác người code.

**Mục tiêu:** Chia đều việc cho số người có trong project mà không cần người duyệt. PM hoặc Lead vẫn có thể giao lại trên UI.

- **Đầu vào:** `project` (ProjectConfig), `tasks` (TaskPlan), `issues` (IssueSet)
- **Đầu ra:** `AssignmentPlan`: Ai làm, ai test, ai review cho từng issue
- **Dùng ở:** `project#assign`
- **Các bước:**
    1. Sắp task theo point giảm dần
    2. Giao dev có tải thấp nhất; task phụ thuộc ưu tiên dev của task cha nếu không lệch tải quá 8
    3. Chọn reviewer ít PR chờ nhất, loại người code; chọn tester ít issue nhất
- **Check:**
    - `SK-ASGN-01` (schema, blocker): Output là AssignmentPlan hợp lệ, reviewer khác developer
    - `SK-ASGN-02` (script, blocker): Đúng role và mọi issue đều được giao
    - `SK-ASGN-03` (script, major): Tải dev không lệch quá 8 point
- **Không được làm:**
    - Không giao review cho chính người code.
    - Không giao cho người không có role tương ứng.

### rebalance-load

**Cân lại tải khi có người nghỉ hoặc quá tải** · v1.0.0 · code, không dùng LLM

Khi có dev nghỉ hoặc giữ quá ngưỡng point, đề xuất chuyển task Todo sang dev ít tải hơn, giữ reviewer khác người code. Chỉ đề xuất, Lead duyệt mới áp dụng.

**Mục tiêu:** Giữ việc chạy đều khi đội thay đổi, mà không làm xáo trộn task đang làm dở. Chạy bằng code, ngoài flow task.

- **Đầu vào:** `project` (ProjectConfig), `tasks` (TaskPlan), `assignments` (AssignmentPlan), `snapshot` (LoadSnapshot)
- **Đầu ra:** `RebalanceProposal`: Các task đề xuất chuyển, tải trước và sau, việc cần Lead quyết
- **Dùng ở:** chưa nối vào workflow (agent gọi khi cần)
- **Các bước:**
    1. Tính tải từng dev bằng tổng point task chưa Done
    2. Dev nghỉ: chuyển mọi task Todo cho dev ít tải nhất, khác reviewer; task đang làm dở đưa vào danh sách Lead quyết
    3. Dev quá ngưỡng: chuyển task Todo nhỏ trước, người nhận không được vượt ngưỡng
    4. Ghi tóm tắt; không gán lại trên GitHub
- **Check:**
    - `SK-RBL-01` (schema, blocker): RebalanceProposal hợp lệ, không chuyển cho chính người đang giữ
    - `SK-RBL-02` (script, blocker): Chỉ chuyển task Todo, người nhận không nghỉ và khác reviewer
- **Không được làm:**
    - Không chuyển task đang làm, đang review hay đang test.
    - Không gán reviewer trùng người code.
    - Không tự gán lại trên GitHub.

## W4 W4 Test Report

Worker xuất file xlsx test case kèm ảnh bằng chứng và gói bằng chứng cuối task cho người verify, không dùng LLM.

- File: `agents/test_reporter.yaml`
- Model: Không dùng LLM, quyền ghi
- Tool được dùng: `report.write_xlsx`, `report.write_evidence`

### export-test-report

**Xuất file xlsx test case** · v1.0.0 · code, không dùng LLM

Ở bước chốt (sau H8 Approve), xuất file xlsx test case: mỗi dòng một case với bước, mong đợi, thực tế, kết quả, bug; cột Evidence nhúng ảnh chụp đã khoanh chỗ được test.

**Mục tiêu:** Ở bước chốt, sau khi tester Approve ở H8, xuất file xlsx test case để lưu và gửi khách. Skill deterministic, chạy bằng code `src/workers/test_report.py`.

- **Đầu vào:** `test_suite` (TestSuite), `test_run` (TestRunResult)
- **Đầu ra:** `TestReport`: Đường dẫn file xlsx và số case, số ảnh
- **Điều kiện:** Cổng G4 (H8) Approve
- **Dùng ở:** `task#export_report`
- **Các bước:**
    1. Sheet Tổng hợp: task, kết luận, số pass, fail, blocked
    2. Sheet Test case: mỗi case một dòng theo thứ tự trong spec
    3. Cột Evidence nhúng ảnh đã khoanh đầu tiên, các ảnh còn lại ghi đường dẫn
- **Check:**
    - `SK-TREP-01` (schema, blocker): TestReport hợp lệ, case_count bằng số case trong spec
- **Không được làm:**
    - Không chạy trước khi H8 Approve.
    - Không sửa kết quả hay ảnh của QA Runner.

### build-evidence-pack

**Gói bằng chứng cho người verify** · v1.0.0 · code, không dùng LLM

Cuối task, gom bằng chứng để người chỉ cần verify: link MR và commit (src), kết quả test tự động, test case pass kèm ảnh, file xlsx, kết luận các hội đồng debate, và một file JSON chứa toàn bộ output. Thiếu bằng chứng nào thì ghi vào missing để cổng verify gọi người.

**Mục tiêu:** Agent làm và tự chốt; người chỉ **verify bằng chứng**. Skill này (worker, không dùng LLM) gom mọi bằng chứng của task vào một chỗ và post lên issue: source (MR, commit), test tự động, test case kèm ảnh, file xlsx, kết luận các hội đồng debate và một file JSON chứa toàn bộ output. Đủ bằng chứng thì cổng verify tự qua và issue được đóng; thiếu thì người được gọi, kèm danh sách thiếu gì.

- **Đầu vào:** `task` (Task), `issue` (PublishedIssue), `implementation` (ImplementationResult), `pull_request` (PullRequestRef), `freshness` (BranchSync, không bắt buộc), `test_run` (TestRunResult), `test_report` (TestReport), `solution_debate` (DebateVerdict, không bắt buộc), `code_debate` (DebateVerdict, không bắt buộc), `test_debate` (DebateVerdict, không bắt buộc)
- **Đầu ra:** `EvidencePack`: Gói bằng chứng, complete=false thì missing nói rõ thiếu gì
- **Dùng ở:** `task#build_evidence`
- **Các bước:**
    1. Lấy link MR, branch, commit, merge SHA, file đã đổi
    2. Kiểm test tự động pass và mọi AC của task có bằng chứng
    3. Kiểm mọi test case pass, có ảnh chụp, đã có file xlsx
    4. Ghi kết luận các hội đồng debate và lưu file JSON toàn bộ output
- **Check:**
    - `SK-EVID-01` (schema, blocker): EvidencePack hợp lệ, complete khớp missing
- **Không được làm:**
    - Không đánh complete khi còn thiếu bằng chứng.
    - Không tự sửa kết quả test hay ảnh; chỉ gom và báo thiếu.

## W5 W5 Skill Regression

Worker của A10, chạy skill bản cũ và bản đề xuất trên bộ ví dụ đã lưu và chấm bằng check của skill, không tự dùng LLM.

- File: `agents/skill_regression.yaml`
- Model: Không dùng LLM, quyền chỉ đọc
- Tool được dùng: `repo.read`

### run-skill-regression

**Chạy hồi quy cho skill đã sửa** · v1.0.0 · code, không dùng LLM

Chạy skill bản cũ và bản đề xuất trên cùng bộ ví dụ đã lưu của skill, chấm bằng các check blocker, đếm ví dụ tốt hơn, bằng, tệ hơn trước khi đưa H10.

**Mục tiêu:** Chắc rằng skill sửa xong không tệ hơn trên các ví dụ cũ. Chạy bằng code, engine cung cấp hàm gọi skill.

- **Đầu vào:** `patch` (SkillPatch)
- **Đầu ra:** `RegressionResult`: Số ví dụ tốt hơn, bằng, tệ hơn
- **Dùng ở:** `skill_coach#regression`
- **Các bước:**
    1. Đọc ví dụ trong skills/<id>/examples/
    2. Chạy bản cũ và bản mới trên từng ví dụ
    3. Chấm bằng schema và check script blocker của skill
    4. Đếm tốt hơn, bằng, tệ hơn
- **Check:**
    - `SK-RSR-01` (schema, blocker): RegressionResult hợp lệ, số cộng lại khớp
    - `SK-RSR-02` (script, blocker): Không ví dụ nào tệ hơn ở check blocker
- **Không được làm:**
    - Không bỏ ví dụ khó khỏi bộ test để qua.
    - Không áp dụng patch.

##  Debate Moderator

Trọng tài độc lập của các hội đồng debate. Không đề xuất, không phản biện; cân bằng chứng của các bên, kết luận đồng thuận, sửa tiếp hay gọi người chốt, và nói rõ vì sao.

- File: `agents/moderator.yaml`
- Model: Verifier (khác họ), quyền chỉ đọc
- Tool được dùng: không

### debate-judge

**Trọng tài debate** · v1.0.0 · LLM

Trọng tài độc lập (không tham gia tranh luận) đọc các lượt nói của vòng, cân bằng chứng và rebuttal, kết luận đồng thuận, cần sửa tiếp hay phải gọi người chốt; chấm độ tin cậy và mức rủi ro; có thể mời thêm agent dự bị vào vòng sau.

**Mục tiêu:** Bạn là **trọng tài độc lập**: không đề xuất, không phản biện, chỉ cân các lượt nói và kết luận. Kết luận của bạn quyết định workflow tự đi tiếp (`consensus`), quay lại cho người đề xuất sửa (`revise`), hay gọi **người chốt** (`escalate`). Engine còn áp thêm luật cứng của dự án (độ tin cậy tối thiểu, mức rủi ro, cổng luôn cần người), nên hãy chấm `confidence` và `risk` trung thực.

- **Đầu vào:** `context` (DebateContext)
- **Đầu ra:** `DebateJudgement`: Kết luận, độ tin cậy, rủi ro, điểm còn mở, agent mời thêm
- **Dùng ở:** chưa nối vào workflow (agent gọi khi cần)
- **Các bước:**
    1. Đọc câu hỏi, subject và mọi lượt nói của vòng này cùng phán quyết các vòng trước
    2. Cân từng điểm: giữ điểm có bằng chứng đứng vững, bỏ điểm đã bị rebuttal hợp lý hoặc đã được xác nhận resolved
    3. Kết luận outcome: không còn blocker thì consensus; còn blocker sửa được thì revise; nếu bất đồng là quyết định kinh doanh, thiếu thông tin chỉ người có, hoặc lặp lại không tiến triển thì escalate kèm lý do
    4. Chấm confidence 0-1 và risk low/medium/high; chọn recommendation approve hoặc change_request cho cổng sau
    5. Nếu một góc nhìn còn thiếu mà có agent dự bị phù hợp trong context.reserve thì ghi vào invite; viết summary 2-4 câu cho người đọc
- **Check:**
    - `SK-JDG-01` (schema, blocker): Output là DebateJudgement; consensus thì không còn blocker; revise có unresolved; escalate có lý do
    - `SK-JDG-02` (script, blocker): Điểm unresolved phải là điểm có người nêu; invite chỉ gồm agent dự bị
    - `SK-JDG-03` (llm, major): Không bỏ qua điểm blocker có bằng chứng chưa bị bác
- **Không được làm:**
    - Không tự thêm điểm mới không ai nêu.
    - Không `consensus` khi còn blocker có bằng chứng chưa bị bác.
    - Không `escalate` chỉ để an toàn: người chỉ được gọi khi agent thật sự không tự chốt được.
