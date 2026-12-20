# AI Delivery Squad

[![Release](https://img.shields.io/github/v/release/truonglam83/AI-Delivery-Squad?label=version)](https://github.com/truonglam83/AI-Delivery-Squad/releases/latest)
[![CI](https://github.com/truonglam83/AI-Delivery-Squad/actions/workflows/ci.yml/badge.svg?branch=develop)](https://github.com/truonglam83/AI-Delivery-Squad/actions/workflows/ci.yml)

**Hệ thống agent tự động hoá việc giao phần mềm: từ tài liệu khách hàng tới issue Done trên GitHub.**

Agent làm việc chính (phân tích, viết yêu cầu, thiết kế, chia task, viết test, code, review, chạy test), con người chỉ duyệt và bắt lỗi. Người bấm chạy một lần, **hội đồng agent tự debate** để chốt từng kết quả quan trọng; người chỉ được gọi khi debate không tự chốt được. Code luôn được test trên `develop` mới nhất. Cuối mỗi task, evidence được đẩy lên git và **Lead duyệt thì MR mới được merge**, task mới Done.

![Sơ đồ workflow task trên UI](docs/img/workflow-task.png)

## Chạy thử trong 1 phút

```bash
pip install -r requirements.txt
cd web && npm install && cd ..
cp .env.example .env
./run.sh demo        # trên Mac: double-click run-demo.command
```

Bản demo chỉ cần trình duyệt, không cần token, không tốn tiền. Chạy thật với GitHub và Claude: [docs/GETTING_STARTED.md](docs/GETTING_STARTED.md).

## Điểm chính

- **[Agent tự debate, người chỉ chốt khi cần](docs/DYNAMIC_WORKFLOW.md)**: 6 hội đồng (yêu cầu, kế hoạch, hướng xử lý, code, kết quả test, change request), có trọng tài độc lập; luật `autonomy` quyết định khi nào gọi người.
- **[Flow từ tài liệu tới Done](docs/WORKFLOW.md)**: giai đoạn dự án chạy một lần, mỗi issue một luồng tự chạy, xử lý khi khách đổi tài liệu giữa chừng.
- **[GitHub là nguồn sự thật](docs/WORKFLOW.md)**: issue, branch, PR, biên bản debate, kết quả test và gói bằng chứng đều nằm trên repo.
- **[Merge sau khi Lead duyệt, test trên develop mới nhất](docs/WORKFLOW.md)**: trước khi test, branch được kéo `develop` mới nhất; branch tụt `develop` lúc chốt test hay lúc merge thì task bị trả về (Change request trên MR). Bug lúc test sửa trên cùng MR.
- **[Kiểm tra độc lập, Done do tool chốt](docs/WORKFLOW.md)**: agent kiểm tra chạy model khác Dev Agent, issue chỉ đóng khi test pass hết.
- **[Agent chỉ thao tác qua MCP](mcp/README.md)**: cấp đúng tool được phép, chặn push lên `main`/`develop`, ghi log mọi lần gọi.
- **[Mọi thứ là file khai báo](docs/SKILL_SYSTEM.md)**: agent, skill, workflow viết bằng YAML, có validator kiểm tra chéo.
- **[Một dự án, một repo](docs/DECISIONS.md)**: khai trong `ADS_PROJECT_FILE`; dự án mới chỉ cần đổi file cấu hình.

## Tài liệu

| Muốn biết | Đọc |
|---|---|
| Cài đặt, chạy demo và chạy thật, biến `.env` | [docs/GETTING_STARTED.md](docs/GETTING_STARTED.md) |
| Flow chi tiết từng bước, cổng người duyệt, vòng sửa | [docs/WORKFLOW.md](docs/WORKFLOW.md) |
| Luật debate, khi nào gọi người, gói bằng chứng | [docs/DYNAMIC_WORKFLOW.md](docs/DYNAMIC_WORKFLOW.md) |
| Danh sách agent, cách khai báo, cấu trúc thư mục, UI | [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) |
| Mô tả từng agent và skill | [docs/AGENTS_AND_SKILLS.md](docs/AGENTS_AND_SKILLS.md) |
| Engine, chạy thật và thao tác git | [docs/ENGINE.md](docs/ENGINE.md) |
| Khai báo agent, skill, workflow | [docs/SKILL_SYSTEM.md](docs/SKILL_SYSTEM.md) |
| Bộ đồ nghề tiết kiệm token `src/kit/` | [docs/SHARED_KIT.md](docs/SHARED_KIT.md) |
| Knowledge graph dự án `src/kg/` | [docs/KNOWLEDGE_GRAPH.md](docs/KNOWLEDGE_GRAPH.md) |
| MCP server cho agent | [mcp/README.md](mcp/README.md) |
| API giữa web và server | [docs/project-api.md](docs/project-api.md) |
| Các quyết định đã chốt (đọc trước khi làm tiếp) | [docs/DECISIONS.md](docs/DECISIONS.md) |

Bản chốt flow và agent có sơ đồ: [AI Delivery Squad: Bản chốt flow và agent](https://claude.ai/artifact/NHa2XVfTsVPmwCL1n3MRtg).

## Đóng góp

Mọi task tách từ `develop`, PR về `develop`; mỗi ngày CI tự release `develop` vào `main`. Chi tiết: [docs/BRANCHING.md](docs/BRANCHING.md).

## Phiên bản

Version đánh theo ngày release, dạng `vYYYY.MM.DD` (ví dụ `v2026.12.19`), do CI tự gắn tag khi merge `develop` vào `main`. Badge ở đầu trang luôn hiện bản mới nhất; danh sách thay đổi từng bản ở [Releases](https://github.com/truonglam83/AI-Delivery-Squad/releases).

## Hỏi đáp

**Khách gửi tài liệu mới khi đang làm dở thì sao?**
Tài liệu mới chỉ có hiệu lực sau khi PM hoặc BA duyệt change request; task bị ảnh hưởng được xử lý theo trạng thái, task khác chạy tiếp. Xem [Khi khách cập nhật tài liệu giữa chừng](docs/WORKFLOW.md#khi-khách-cập-nhật-tài-liệu-giữa-chừng).

**Khi nào agent dừng lại hỏi người?**
Khi hết số vòng debate mà vẫn còn điểm chặn, độ tin cậy thấp, rủi ro cao, còn agent phản đối, hoặc cổng nằm trong `always_human`. Xem [Luật gọi người](docs/DYNAMIC_WORKFLOW.md#3-luật-cứng-khi-nào-gọi-người-projectconfigautonomy).

**Người được gọi thì biết bằng cách nào và làm gì?**
Issue gắn label `need: confirm`, người đó được mention trên GitHub và thấy việc ở My Tasks, rồi Submit `Approve | Change request | Reject`. Xem [Giai đoạn task](docs/WORKFLOW.md#giai-đoạn-task-mỗi-issue-một-luồng-tự-chạy).

**Task bị kẹt vì sửa mãi không qua thì sao?**
Quá giới hạn vòng sửa thì issue gắn label `blocked` và chờ Lead cho chạy tiếp, đổi hướng hoặc đóng (H9). Xem [Giai đoạn task](docs/WORKFLOW.md#giai-đoạn-task-mỗi-issue-một-luồng-tự-chạy), phần Vòng sửa.

**Evidence cuối task gồm những gì?**
MR, commit, test tự động, ánh xạ AC → test, ảnh, file xlsx test case, kết luận debate và `evidence.json`, đẩy lên branch `evidence/<TASK-ID>`. Xem [Gói bằng chứng](docs/DYNAMIC_WORKFLOW.md#5-gói-bằng-chứng-evidencepack-skill-build-evidence-pack).

**Chạy thật tốn bao nhiêu?**
Mỗi run có trần `ADS_BUDGET_USD`; ước tính trước bằng `python -m src.engine estimate --docs <tài liệu...>`. Xem [Chạy thật](docs/GETTING_STARTED.md#b-chạy-thật).

**Có dự án mới thì làm gì?**
Chép `config/project.example.yaml` thành file mới, trỏ `ADS_PROJECT_FILE` sang đó và khởi động lại server. Xem [Chạy thật](docs/GETTING_STARTED.md#b-chạy-thật) và [DECISIONS.md](docs/DECISIONS.md) mục 9.

**Đổi model hoặc thêm agent, skill ở đâu?**
Model khai trong YAML của từng agent; agent, skill, workflow đều là file khai báo. Xem [Agent và worker](docs/ARCHITECTURE.md#agent-và-worker) và [SKILL_SYSTEM.md](docs/SKILL_SYSTEM.md).

Câu hỏi khác thì mở [issue](https://github.com/truonglam83/AI-Delivery-Squad/issues) trên repo.
