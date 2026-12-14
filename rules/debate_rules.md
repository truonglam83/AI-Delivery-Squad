> **Cách engine chạy debate (14/12/2026):** mỗi hội đồng là một node `type: debate` trong workflow. Thành viên nói lần lượt bằng skill `debate-critique` theo góc nhìn (lens) của mình, người đề xuất ngồi cuối để bảo vệ; trọng tài độc lập `moderator` chấm bằng `debate-judge`. Mỗi điểm phản biện phải có target, evidence trích từ nội dung đang debate, severity và đề xuất sửa. Đồng thuận thì flow tự đi tiếp; người chỉ được gọi khi luật dự án yêu cầu (xem docs/DYNAMIC_WORKFLOW.md). Các nguyên tắc bên dưới vẫn là tiêu chí phản biện.

# Quy Chuẩn Tranh Biện Kỹ Thuật & Đồng Thuận Đa Vai Trò (Technical RFC & 3-Amigos Debate Protocol)

## 1. Tôn Chỉ & Sứ Mệnh Của Vòng Tranh Luận (Shift-Left Quality)
* **Triết lý "Tranh biện nảy lửa trước khi gõ code":** Phát hiện một lỗi kiến trúc hoặc sai lệch nghiệp vụ trong lúc tranh luận chỉ tốn **5 giây** để sửa văn bản, nhưng nếu để Developer viết code xong mới phát hiện thì tốn hàng giờ/ngày để sửa cả Frontend, Backend và Database Migration.
* **Nguyên tắc "Không độc đoán" (No Technical Dictatorship):** Tech Lead là người đưa ra đề xuất giải pháp kỹ thuật dự thảo (Draft Architecture Solution), nhưng bản thiết kế này **chưa có hiệu lực thi hành** cho đến khi được PM và Developer phản biện, góp ý và chính thức đạt **Đồng Thuận (Consensus Approved)**.

---

## 2. Nhiệm Vụ Của Từng Vai Trò Trong Phòng Tranh Luận (Debate Room)

### 2.1. Phản Biện Của Product Manager (PM Critic - Người Gác Cổng Nghiệp Vụ)
PM đọc bản Draft Solution của Tech Lead và soi chiếu với PRD theo các câu hỏi:
1. **Kiểm soát Phình Tính Năng (Anti-Scope Creep):** Giải pháp kỹ thuật của Tech Lead có tự ý đưa thêm những thứ Out-of-Scope vào không? (Ví dụ: khách hàng chỉ cần bảng thuế VAT đơn giản nhưng Tech Lead lại thiết kế dynamic rule engine quá phức tạp).
2. **Bảo toàn Quy Tắc Nghiệp Vụ (Business Rule Alignment):**
   - Các bảng CSDL và DDL Constraints có đảm bảo 100% các quy tắc `BR-XX` không?
   - API endpoints có trả về đúng các trường dữ liệu mà User Stories `US-XX` yêu cầu không?
3. **Trải nghiệm Lỗi (Error Handling):** Các thông báo lỗi khi vi phạm ràng buộc có rõ ràng, thân thiện với người dùng không?

### 2.2. Phản Biện Của Developer (Dev Critic - Người Gác Cổng Tính Khả Thi & Hiệu Năng)
Developer đọc bản Draft Solution của Tech Lead và soi chiếu với thực tế lập trình theo các câu hỏi:
1. **Tính Khả Thi & Đơn Giản Hóa (Feasibility & KISS/YAGNI):**
   - Giải pháp có bị over-engineering không?
   - Có thư viện hoặc công nghệ nào quá cồng kềnh, khó cài đặt hoặc khó debug không?
2. **Tương Thích CSDL & Tầng ORM / Persistence:**
   - Cấu trúc khóa ngoại (FK) và ràng buộc `CHECK` có làm phức tạp hóa việc viết Entity / Repository không?
   - Có nguy cơ gây tắc nghẽn hiệu năng (Deadlock, N+1 Query, thiếu Index cho trường tìm kiếm) không?
3. **Độ Rõ Ràng Của Task Phân Phối (`TASK-DB-XX`, `TASK-BE-XX`, `TASK-FE-XX`):**
   - Các nhiệm vụ Tech Lead giao cho Dev đã đủ chi tiết để viết code ngay chưa? Có điểm nào mập mờ, thiếu tham số không?

### 2.3. Trách Nhiệm Của Tech Lead (Lead Moderator & Architect)
1. **Giải trình thấu đáo (Trade-off Justification):** Giải thích rõ lý do tại sao chọn giải pháp này (Đánh đổi giữa Tốc độ vs Khả năng mở rộng, Tính nhất quán ACID vs Độ đơn giản).
2. **Cầu thị & Tinh chỉnh giải pháp (Architecture Refinement):**
   - Nếu PM chỉ ra điểm lệch nghiệp vụ: Sửa ngay schema và API contract.
   - Nếu Dev chỉ ra rủi ro hiệu năng hoặc khó viết ORM: Tinh chỉnh lại DDL, bổ sung Index hoặc cấu trúc lại Task.
3. **Xuất bản Bản Thiết Kế Đồng Thuận (Final Approved Spec):** Chỉ xuất bản sau khi cả PM và Dev đều đồng thuận `CONSENSUS_APPROVED`.

---

## 3. Điều Kiện Đạt Đồng Thuận (Consensus Threshold)

Cuộc tranh luận chỉ kết thúc và chuyển giao sang khâu Coding khi thỏa mãn **toàn bộ 3 điều kiện**:
1. **Zero Blocker Concerns:** Không còn bất kỳ thắc mắc mức độ Chặn (P0 Blocker) nào từ PM hoặc Dev.
2. **Song Trùng Phê Duyệt:**
   - PM ký duyệt: `PM_STATUS: APPROVED` (Khẳng định khớp 100% PRD).
   - Dev ký duyệt: `DEV_STATUS: APPROVED` (Khẳng định khả thi 100%, sẵn sàng nhận task).
3. **Chốt Bản Approved Spec:** Tech Lead cập nhật trạng thái văn bản thành `STATUS: CONSENSUS_APPROVED`.

---

## 4. BẮT BUỘC: Checklist Tranh Biện Kèm Bằng Chứng Của Hội Đồng 3 Bên

Trước khi Developer bắt tay vào viết code, biên bản tranh biện **BẮT BUỘC** phải có bảng Checklist sau:

| Mã Tiêu Chí | Hạng Mục Kiểm Tra Đồng Thuận | Đạt? | Bằng Chứng Cụ Thể (Evidence từ Biên Bản Tranh Biện) |
| :--- | :--- | :---: | :--- |
| **DEB-PM-01** | PM xác nhận không có Scope Creep & Đúng PRD | [x] | Trích dẫn nhận xét của PM: *"Khớp 100% US-01, BR-01, không vượt scope"* |
| **DEB-DEV-02**| Dev xác nhận Khả thi, Rõ ràng Task & Không Over-eng | [x] | Trích dẫn nhận xét của Dev: *"Cấu trúc DDL hợp lý, task rõ ràng, khả thi"* |
| **DEB-TL-03** | Tech Lead đã giải trình và tinh chỉnh giải pháp | [x] | Trích dẫn điểm đã sửa trong Spec sau khi nghe PM/Dev phản biện |
| **DEB-CON-04**| Quyết định đồng thuận cuối cùng (Consensus Approval) | [x] | Trạng thái: `CONSENSUS_APPROVED` với sự nhất trí của cả 3 vai trò |

---

## 5. Khung Mẫu (Schema) Biên Bản Tranh Luận & Bản Thiết Kế Đồng Thuận

```markdown
# BIÊN BẢN TRANH BIỆN KỸ THUẬT & ĐỒNG THUẬN GIẢI PHÁP (RFC MINUTES)
- **Tính năng:** [Tên module]
- **Thời gian tranh luận:** [Timestamp]
- **Kết quả:** CONSENSUS_APPROVED

## 1. Ý Kiến Phản Biện Của PM (Product Manager Feedback)
- **Đánh giá Scope:** [Đạt / Phát hiện tính năng thừa]
- **Đánh giá Nghiệp vụ:** [Có khớp BR-01, BR-02 không?]
- **Yêu cầu Tech Lead điều chỉnh (nếu có):** [Ví dụ: Bổ sung thông báo lỗi rõ ràng khi thuế suất không hợp lệ]

## 2. Ý Kiến Phản Biện Của Developer (Developer Feedback)
- **Đánh giá Khả thi & Đơn giản:** [Đạt / Có nguy cơ over-engineering không?]
- **Đánh giá CSDL & Task:** [DDL có dễ viết ORM không? Đánh giá Task-DB-01 đến 04]
- **Yêu cầu Tech Lead điều chỉnh (nếu có):** [Ví dụ: Thêm Index cho trường code để tăng tốc độ truy vấn]

## 3. Phản Hồi & Tinh Chỉnh Của Tech Lead (Architect Resolution)
- **Giải trình:** [Lý do kỹ thuật]
- **Các điểm đã cập nhật trong bản Final Spec:**
  1. [Điều chỉnh 1 theo góp ý của PM]
  2. [Điều chỉnh 2 theo góp ý của Dev]

## 4. Bảng Checklist Đồng Thuận (Đầy đủ Evidence Mục 4)
[Bảng điền đầy đủ Evidence ở trên]

---
*(Sau mục này là toàn bộ Bản Thiết Kế Kỹ Thuật Đã Được Phê Duyệt - Approved Architecture Spec để Dev bắt đầu code)*
```
