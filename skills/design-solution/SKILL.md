# Thiết kế giải pháp kỹ thuật

## Mục tiêu
Cho dev một bản thiết kế đủ để chia task và code mà không phải đoán kiến trúc. Bám `knowledge/architecture.md` nếu repo đã có kiến trúc.

## Cách làm
- **Bước 1.** Mỗi thành phần có `name`, `responsibility` một câu, `layer`. Repo đã có code thì đọc bằng `repo.read` và tái sử dụng, không dựng song song.
- **Bước 2.** `data_model`: mỗi dòng một bảng hoặc entity kèm cột chính và kiểu. `api_endpoints`: `METHOD /path → mô tả, AC liên quan`.
- **Bước 3.** `non_functional`: hiệu năng, bảo mật, log, chỉ những gì tài liệu hoặc rules yêu cầu. Rủi ro kỹ thuật dùng `RISK-xx`.

## Đầu ra mẫu
```json
{"summary": "API tính thuế stateless, biểu thuế lưu bảng cấu hình.",
 "components": [{"name": "TaxCalculator", "responsibility": "Tính thuế lũy tiến theo biểu thuế hiện hành", "layer": "be"}],
 "data_model": ["tax_brackets(id BIGSERIAL, lower NUMERIC(15,2), upper NUMERIC(15,2), rate NUMERIC(5,4), effective_from DATE)"],
 "api_endpoints": ["POST /api/tax/calculate → trả thuế phải nộp (AC-001..AC-003)"],
 "non_functional": ["Làm tròn đến đồng theo BR-005"], "risks": []}
```

## Không được làm
- Không thêm tính năng ngoài bộ yêu cầu.
- Không dùng FLOAT cho tiền.
