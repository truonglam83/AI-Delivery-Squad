# Bộ đồ nghề dùng chung (`src/kit/`): gom phần lặp lại để đỡ tốn token

Cập nhật: 2026-12-14.

## 1. Phần nào đang lặp lại

Đo trên flow mẫu (dự án + 1 task, đường suôn sẻ): 44 lần gọi skill LLM, trong đó 32 lần qua Messages API.

| Phần lặp lại | Đo được | Vì sao tốn |
|---|---|---|
| **Rules và knowledge dán nguyên văn vào system prompt** | 57% số ký tự system prompt của mọi skill. `testing_standards` có trong 14 prompt, `pm_rules` 10, `debate_rules` 10 | Prompt mở đầu bằng "Bạn là <agent>", mà cache chỉ đọc lại được phần **đầu giống hệt**, nên mỗi cặp agent + skill ghi cache riêng |
| **Cùng một skill, nhiều agent** | `debate-critique` chạy bởi 8 agent, mỗi vòng debate 3 tới 4 người nói | 12.600 ký tự giống hệt (rules, hướng dẫn, schema) bị ghi cache lại cho từng người |
| **Nội dung đang debate** | Task, đề xuất, test case, lịch sử các vòng gửi lại cho từng người nói và trọng tài | Nằm sau phần riêng của người nói nên không cache được |
| **JSON schema của contract** | 108.000 ký tự trên 46 prompt | In thụt lề, kèm `title` Pydantic tự sinh (chỉ lặp tên field) |
| **JSON input** | Thụt lề, kèm field rỗng (`null`, `[]`, `""`) | Thêm ký tự không mang thông tin |
| **Agent viết code tự tìm hiểu repo** | Chưa có bản tóm tắt "as-is" (mục "Chưa làm" của `mcp/README.md`) | Mỗi agent A5, A6, A7, A8, A9 tự `repo_read` từng thư mục; kết quả nằm lại trong context tới cuối phiên. MCP còn dặn agent "đọc rule qua resource trước khi làm" dù rule đã có trong prompt |

## 2. Thiết kế: một bộ đồ nghề, bốn món

Không thêm agent hay skill mới. Mọi runner (Messages API, Agent SDK, ước tính chi phí) dùng chung `src/kit/`.

### 2.1 Prompt theo khối, khối dùng chung đứng trước (`src/kit/prompt.py`)

```
system  = [1. Rules + knowledge của skill, thứ tự cố định]        ← mốc cache, TTL 1h
          [2. Skill: hướng dẫn, input, tool, checklist, schema]    ← mốc cache, TTL 5m
          [3. Vai trò: "Bạn là <agent>"]                           (khoảng 270 ký tự, không cache)
message = [4. Phần chung của vòng debate]                          ← mốc cache, TTL 5m (chỉ node debate)
          [5. Phần riêng: ai nói, góc nhìn, lượt đã nói]
```

- Khối 1 giống nhau giữa mọi skill có cùng bộ rule. Rule xếp theo số skill dùng (nhiều trước), không theo thứ tự trong YAML, nên skill có tập rule trùng nhau luôn ra cùng tiền tố.
- Khối 1+2 giống nhau giữa mọi agent chạy cùng skill trên cùng model (test `test_same_skill_gives_same_cacheable_prefix_for_every_agent`).
- Khối 4 giống nhau giữa mọi người nói trong một vòng debate.
- TTL đặt ở `config/models.yaml` (`cache`). Khối rules để 1h vì nó được dùng lại sau các bước Agent SDK chạy lâu hơn 5 phút; ghi 1h giá 2x input nên `cost_of` đã tính riêng.
- Nội dung prompt không đổi, chỉ đổi thứ tự. Xem prompt mới: `python -m src.kit prompt dev debate-critique`.

### 2.2 JSON gọn (`src/kit/compact.py`)

- Input: bỏ thụt lề, bỏ field `None`, `""`, `[]`, `{}`. Giữ `false` và `0`.
- Schema in trong prompt: bỏ từ khoá `title` (Pydantic tự sinh), giữ nguyên field tên `title`. Schema gọn hơn 44%. Engine vẫn kiểm output bằng model Pydantic đầy đủ, Agent SDK vẫn nhận schema đầy đủ.

### 2.3 Bản đồ repo dùng chung (`src/kit/repo_map.py`)

- Cây file, số dòng, class/hàm public (Python bằng `ast`, JS/TS, Go bằng regex), lệnh test đoán từ repo. Không gọi LLM.
- Cache theo commit ở `.runs/cache/repo_map/<HEAD>[-<hash file đang sửa>].md`: nhiều agent, nhiều bước của cùng commit chỉ tính một lần.
- Có trần độ dài (`repo_map_chars`, mặc định 8.000 ký tự): repo lớn thì bỏ symbol, lớn nữa thì chỉ liệt kê thư mục.
- Đưa cho agent hai cách: gửi kèm prompt của Agent SDK, và tool MCP `repo_map` (agent nào cũng có, chỉ đọc, như `squad_doc`).
- Lời dặn của MCP server đổi thành: rule đã có trong prompt, đừng đọc lại; cần biết repo thì gọi `repo_map` một lần.

### 2.4 Đo được (`src/kit/savings.py`)

```bash
python -m src.kit report             # flow dự án + 1 task
python -m src.kit report --tasks 5
```

Giả lập prompt cache đúng luật API (so tiền tố tới từng mốc, hết hạn theo TTL), dựng request theo cách cũ và cách mới trên cùng các lần gọi của flow mẫu.

| | Dự án + 1 task, cũ | Mới | Giảm | Dự án + 5 task, cũ | Mới | Giảm |
|---|---:|---:|---:|---:|---:|---:|
| Ký tự gửi đi | 492.306 | 446.695 | 9% | 1.389.690 | 1.272.475 | 8% |
| Token trả giá đầy đủ | 29.241 | 9.204 | 69% | 79.257 | 23.824 | 70% |
| Token đọc từ cache | 2.654 | 49.745 | | 13.270 | 143.285 | |
| Token quy đổi theo giá | 165.293 | 114.292 | **31%** | 460.485 | 322.897 | **30%** |
| Tiền input (USD) | 0,586 | 0,390 | **33%** | 1,601 | 1,044 | **35%** |

Giả định: 3,5 ký tự/token (như `estimate.py`), bước Messages API 1,5 phút, bước Agent SDK 10 phút. Không tính output (không đổi) và bước Agent SDK (cache của nó do Claude Code tự quản; bản đồ repo giảm số lượt `repo_read` nhưng chưa đo được khi chưa chạy thật). Input agent giả nhỏ hơn thật nhiều, nên phần JSON gọn sẽ giảm nhiều hơn khi chạy với tài liệu và code thật. Khi chạy thật, `usage.cache_read_input_tokens` của từng bước đã được ghi vào trace để đối chiếu.

## 3. File

| File | Việc |
|---|---|
| `src/kit/prompt.py` | Khối prompt, mốc cache, tách phần chung của vòng debate |
| `src/kit/compact.py` | JSON và schema gọn |
| `src/kit/repo_map.py` | Bản đồ repo, cache theo commit |
| `src/kit/savings.py`, `python -m src.kit` | Đo trước/sau, in prompt theo khối, in bản đồ repo |
| `src/registry/prompt.py` | `build_prompt` giờ ghép khối của kit (CLI `python -m src.registry prompt` thấy thứ tự mới) |
| `src/engine/llm.py` | Gửi system theo khối, input theo `user_content`; tính giá ghi cache 1h |
| `src/engine/agent_sdk.py` | Gửi kèm bản đồ repo |
| `mcp/server.py`, `src/mcp_gateway/connect.py` | Tool `repo_map`, lời dặn mới |
| `config/models.yaml` | `cache` (TTL từng khối), `repo_map_chars` |
| `tests/test_kit.py` | 12 test |

## 4. Thêm phần dùng chung mới

- Input mới cần chia sẻ giữa nhiều lần gọi trong cùng một bước (như vòng debate): thêm contract và các field chung vào `SHARED_INPUT_FIELDS` trong `src/kit/prompt.py`.
- Rule hay knowledge mới: chỉ cần khai báo trong `skill.yaml`, thứ tự trong khối dùng chung tự tính.
- Đổi gì trong kit thì chạy `python -m src.kit report` để xem tiết kiệm có giảm không.

## 5. Chưa làm

- Tách rule thành mục nhỏ và chỉ gửi mục skill cần (cần sửa nội dung rule, ảnh hưởng chất lượng nên để sau khi có dữ liệu chạy thật).
- Đo bản đồ repo trên phiên Agent SDK thật (số lượt tool, token mỗi bước) ở lần chạy thật đầu tiên.
