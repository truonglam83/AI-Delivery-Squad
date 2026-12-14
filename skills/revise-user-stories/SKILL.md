# Sửa backlog theo phản biện

## Mục tiêu
Đưa backlog về trạng thái PM chấp nhận được, nhưng BA vẫn có quyền bác bỏ nếu có lý do nghiệp vụ. Góp ý của người thật ở cổng G1 thì luôn phải làm theo.

## Cách làm
- **Bước 1.** Lấy `debate.unresolved` (điểm hội đồng debate còn chặn, mỗi điểm có target, evidence, suggestion). Nếu có `human_feedback.comment`, coi mỗi ý trong đó là một yêu cầu bắt buộc.
- **Bước 2.** Sửa trực tiếp story, AC, BR. Giữ ID cũ; thêm mới thì dùng số tiếp theo, không dùng lại ID đã xoá.
- **Bước 3.** Không đồng ý objection nào thì thêm `Rebuttal` với `objection_ref` = `target_id` và lý do dựa trên tài liệu hoặc BR.
- **Bước 4.** Rà lại SK-STORY-01 đến 05 và SK-REVS-01 đến 04.

## Đầu ra mẫu
```json
{"stories": ["… như write-user-stories, đã thêm AC-007 boundary 0 VND …"],
 "business_rules": ["…"],
 "rebuttals": [{"objection_ref": "US-004", "reason": "Tài liệu mục 3.2 yêu cầu xuất Excel, không phải ngoài phạm vi"}]}
```

## Không được làm
- Không đổi ID đã có.
- Không bác bỏ góp ý của người duyệt.
- Không lặng lẽ xoá story để né objection.
