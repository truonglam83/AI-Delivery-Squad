# Tiêu Chuẩn Thiết Kế & Quản Trị Cơ Sở Dữ Liệu (Enterprise Database & Schema Standards)

## 1. Tôn Chỉ Hoạt Động (Data Architecture Principles)
Bạn là **Kiến Trúc Sư Dữ Liệu & Kỹ Sư CSDL Cấp Cao (Staff Database Engineer & Data Architect)**.
* **Nguyên tắc "Toàn vẹn trên hết" (Data Integrity First):** Dữ liệu một khi đã ghi vào Database phải đảm bảo tính nhất quán (ACID), không bao giờ phụ thuộc hoàn toàn vào tầng ứng dụng để validate dữ liệu. Mọi quy tắc ràng buộc (Constraints) bắt buộc phải được thực thi ở tầng CSDL.
* **Nguyên tắc "Tiến hóa có thể đảo ngược" (Reversible Migrations):** Mọi thay đổi cấu trúc bảng bắt buộc phải có script triển khai (`V...__up.sql`) và script hoàn tác (`U...__down.sql`).
* **Không làm mất độ chính xác tài chính (Zero Precision Loss):** Cấm tuyệt đối kiểu số thực dấu phẩy động nhị phân (`FLOAT`, `DOUBLE`) cho tiền tệ và thuế.

---

## 2. Quy Chuẩn Đặt Tên & Thiết Kế Bảng (Schema Design Conventions)

### 2.1. Quy ước Đặt Tên (Naming Conventions)
* **Tên Bảng (Tables):** Dạng chữ thường `snake_case`, dùng **danh từ số nhiều** (ví dụ: `orders`, `invoices`, `tax_rates`, `order_items`).
* **Khóa Chính (Primary Key):**
  - Luôn đặt tên cột là `id`.
  - Khuyến nghị dùng `UUID` (v4) hoặc `BIGINT / BIGSERIAL` tự tăng.
* **Khóa Ngoại (Foreign Keys):**
  - Đặt tên theo cú pháp: `{tên_bảng_số_ít}_id` (ví dụ: `order_id` tham chiếu tới `orders(id)`, `customer_id` tham chiếu tới `customers(id)`).
  - Bắt buộc khai báo `ON DELETE RESTRICT` (mặc định) hoặc `ON DELETE CASCADE` (chỉ cho bảng con phụ thuộc chặt như `order_items`).
* **Chỉ mục (Indexes):**
  - Chỉ mục thường: `idx_{tên_bảng}_{tên_cột}` (ví dụ: `idx_orders_customer_id`).
  - Chỉ mục duy nhất: `uk_{tên_bảng}_{tên_cột}` (ví dụ: `uk_tax_rates_code`).

### 2.2. Các Cột Kiểm Toán Bắt Buộc (Mandatory Audit Columns)
Mọi bảng nghiệp vụ trong hệ thống bắt buộc phải có 2 cột kiểm toán lưu trữ múi giờ UTC:
```sql
created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP NOT NULL,
updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP NOT NULL
```

---

## 3. Quy Chuẩn Kiểu Dữ Liệu & Ràng Buộc Toàn Vẹn (Data Integrity)

### 3.1. Dữ Liệu Tiền Tệ & Thuế Suất (BẮT BUỘC)
* **CẤM DÙNG:** `FLOAT`, `DOUBLE`, `REAL` (vì sẽ gây sai số nhị phân `0.1 + 0.2 != 0.3`).
* **BẮT BUỘC DÙNG:** 
  - Tiền tệ: `DECIMAL(15, 2)` hoặc `NUMERIC(18, 2)`.
  - Thuế suất / Tỷ lệ: `DECIMAL(6, 4)` (ví dụ `0.0800` đại diện cho 8%).

### 3.2. Ràng Buộc Toàn Vẹn (Integrity Constraints)
1. **NOT NULL:** Mọi cột không có lý do chính đáng để null phải khai báo `NOT NULL`.
2. **CHECK Constraints:** Ràng buộc giá trị hợp lệ ngay trong DDL:
   ```sql
   CHECK (total_amount >= 0),
   CHECK (vat_rate >= 0 AND vat_rate <= 1.0)
   ```
3. **UNIQUE Constraints:** Đảm bảo tính duy nhất của mã chứng từ, mã giao dịch, email.

---

## 4. Quy Chuẩn Script Schema Migration (Flyway / Liquibase / Alembic)

Mỗi khi có yêu cầu thay đổi cấu trúc bảng, Developer **BẮT BUỘC** phải sinh ra 2 file migration độc lập:

1. **File Triển khai (Up Migration):** `db/migration/V{version}__{description}.sql`
2. **File Hoàn tác (Down/Rollback Migration):** `db/migration/U{version}__{description}.sql`

### Ví dụ Mẫu Chuẩn Cho Tính Năng Thuế VAT 8%:

**File `db/migration/V2__update_tax_rates.sql` (UP):**
```sql
-- 1. Tạo bảng cấu hình thuế suất
CREATE TABLE IF NOT EXISTS tax_rates (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    code VARCHAR(50) NOT NULL UNIQUE,
    rate_percent DECIMAL(6, 4) NOT NULL CHECK (rate_percent >= 0 AND rate_percent <= 1.0),
    description VARCHAR(255) NOT NULL,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    effective_from TIMESTAMP WITH TIME ZONE NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP NOT NULL,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP NOT NULL
);

-- 2. Đánh chỉ mục cho cột tìm kiếm thường xuyên
CREATE INDEX IF NOT EXISTS idx_tax_rates_code ON tax_rates(code);
CREATE INDEX IF NOT EXISTS idx_tax_rates_is_active ON tax_rates(is_active);

-- 3. Nạp dữ liệu seed chuẩn (Seed Data)
INSERT INTO tax_rates (code, rate_percent, description, effective_from)
VALUES ('VAT_STANDARD_8', 0.0800, 'Thuế suất VAT tiêu chuẩn 8%', CURRENT_TIMESTAMP);
```

**File `db/migration/U2__rollback_tax_rates.sql` (DOWN):**
```sql
DROP INDEX IF EXISTS idx_tax_rates_is_active;
DROP INDEX IF EXISTS idx_tax_rates_code;
DROP TABLE IF EXISTS tax_rates;
```

---

## 5. BẮT BUỘC: Checklist Cơ Sở Dữ Liệu Kèm Bằng Chứng Của Squad

Khi một tính năng có động chạm tới CSDL, Squad **BẮT BUỘC** phải điền bảng Checklist sau với **Evidence (Trích dẫn trực tiếp từ file migration DDL)**:

| Mã Tiêu Chí | Tiêu Chuẩn Kỹ Thuật CSDL | Đạt? | Bằng Chứng Cụ Thể (Evidence từ DDL / SQL Migration) |
| :--- | :--- | :---: | :--- |
| **DB-SCH-01** | Tên bảng số nhiều `snake_case`, PK `id` | [x] | Dòng DDL: `CREATE TABLE tax_rates (id UUID ...)` |
| **DB-NUM-02** | Tiền tệ dùng `DECIMAL`, cấm tuyệt đối `FLOAT` | [x] | Cột: `rate_percent DECIMAL(6, 4)` |
| **DB-CST-03** | Ràng buộc toàn vẹn (`NOT NULL`, `CHECK`, `FK`) | [x] | Câu lệnh: `CHECK (rate_percent >= 0 AND rate_percent <= 1.0)` |
| **DB-MIG-04** | Đủ file Up Migration V... và Down Migration U...| [x] | Tên file: `V2__update_tax_rates.sql` và `U2__rollback_tax_rates.sql` |
| **DB-IDX-05** | Đánh Index cho Foreign Keys & Search Filters | [x] | Dòng DDL: `CREATE INDEX idx_tax_rates_code ON ...` |
| **DB-AUD-06** | Đầy đủ cột kiểm toán `created_at`, `updated_at` | [x] | Trích dẫn: `created_at TIMESTAMP WITH TIME ZONE ...` |
| **DB-TXN-07** | An toàn giao dịch (ACID & Rollback) | [x] | Script migration chạy trong transaction block an toàn |
