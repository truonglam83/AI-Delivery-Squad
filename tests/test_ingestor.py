"""Unit tests for Input Ingestor module (Phase 1)."""

import pytest
from pathlib import Path
import pandas as pd
from docx import Document

from src.ingestor import InputIngestor


@pytest.fixture
def sample_docx(tmp_path: Path) -> Path:
    """Tạo một file Word .docx mẫu chứa tiêu đề, đoạn văn, bullet và bảng dữ liệu."""
    file_path = tmp_path / "sample_prd.docx"
    doc = Document()

    doc.add_heading("Hệ Thống Tính Thuế VAT", level=1)
    doc.add_paragraph("Tài liệu đặc tả yêu cầu cập nhật công thức tính thuế.")

    doc.add_heading("Chi Tiết Thay Đổi", level=2)
    doc.add_paragraph("Mức thuế suất cũ là 5%. Mức thuế suất mới là 8%.", style="List Bullet")
    doc.add_paragraph("Áp dụng cho mọi hóa đơn bán lẻ từ quý 4.", style="List Bullet")

    # Thêm bảng thông số
    table = doc.add_table(rows=1, cols=3)
    hdr_cells = table.rows[0].cells
    hdr_cells[0].text = "Tham số"
    hdr_cells[1].text = "Giá trị cũ"
    hdr_cells[2].text = "Giá trị mới"

    row_cells = table.add_row().cells
    row_cells[0].text = "VAT_RATE"
    row_cells[1].text = "0.05"
    row_cells[2].text = "0.08"

    doc.save(str(file_path))
    return file_path


@pytest.fixture
def sample_xlsx(tmp_path: Path) -> Path:
    """Tạo một file Excel .xlsx mẫu có 2 sheet."""
    file_path = tmp_path / "sample_backlog.xlsx"

    sheet1_data = {
        "Story ID": ["US-01", "US-02"],
        "Tiêu đề": ["Cập nhật VAT 8%", "Thêm tính năng chiết khấu"],
        "Độ ưu tiên": ["High", "Medium"],
    }
    sheet2_data = {
        "Mã API": ["/api/v1/tax", "/api/v1/discount"],
        "Phương thức": ["POST", "GET"],
        "Ghi chú": ["Tính thuế", None],  # Có ô trống để test fillna
    }

    with pd.ExcelWriter(str(file_path), engine="openpyxl") as writer:
        pd.DataFrame(sheet1_data).to_excel(writer, sheet_name="User_Stories", index=False)
        pd.DataFrame(sheet2_data).to_excel(writer, sheet_name="API_Matrix", index=False)

    return file_path


@pytest.fixture
def sample_txt(tmp_path: Path) -> Path:
    """Tạo file text với nhiều khoảng trắng thừa và ngắt dòng."""
    file_path = tmp_path / "raw_prompt.txt"
    content = "   Yêu cầu: Viết hàm tính thuế VAT 8%    \n\n\n\n- Đầu vào: 100000\n- Đầu ra: 8000   \n\n"
    file_path.write_text(content, encoding="utf-8")
    return file_path


def test_parse_text_cleans_whitespace():
    """Kiểm tra parse_text làm sạch khoảng trắng và dòng trống."""
    raw = "  Dòng 1    \r\n\r\n\r\n\r\nDòng 2   "
    result = InputIngestor.parse_text(raw)
    assert result == "Dòng 1\n\nDòng 2"


def test_parse_docx(sample_docx: Path):
    """Kiểm tra parse_docx trích xuất chuẩn tiêu đề và bảng Markdown."""
    result = InputIngestor.parse_docx(sample_docx)

    assert "# Hệ Thống Tính Thuế VAT" in result
    assert "## Chi Tiết Thay Đổi" in result
    assert "- Mức thuế suất cũ là 5%" in result
    assert "| Tham số | Giá trị cũ | Giá trị mới |" in result
    assert "| VAT_RATE | 0.05 | 0.08 |" in result


def test_parse_xlsx(sample_xlsx: Path):
    """Kiểm tra parse_xlsx đọc đủ các sheet và chuyển thành bảng Markdown."""
    result = InputIngestor.parse_xlsx(sample_xlsx)

    assert "### Sheet: User_Stories" in result
    assert "US-01" in result
    assert "### Sheet: API_Matrix" in result
    assert "/api/v1/tax" in result


def test_ingest_facade_auto_detects_files(sample_docx: Path, sample_xlsx: Path, sample_txt: Path):
    """Kiểm tra hàm facade ingest tự động nhận diện đúng loại file."""
    # Test Word
    res_docx = InputIngestor.ingest(sample_docx)
    assert "# Hệ Thống Tính Thuế VAT" in res_docx

    # Test Excel
    res_xlsx = InputIngestor.ingest(sample_xlsx)
    assert "### Sheet: User_Stories" in res_xlsx

    # Test Text
    res_txt = InputIngestor.ingest(sample_txt)
    assert "Yêu cầu: Viết hàm tính thuế VAT 8%" in res_txt


def test_ingest_facade_direct_prompt():
    """Kiểm tra hàm facade ingest nhận chuỗi prompt trực tiếp."""
    prompt = "Cập nhật công thức tính VAT thành 8%"
    res = InputIngestor.ingest(prompt)
    assert res == prompt


def test_ingest_saves_to_disk_with_metadata(sample_docx: Path, tmp_path: Path):
    """Kiểm tra tính năng lưu bản Markdown ra đĩa kèm Metadata để phục vụ đối soát (CR)."""
    save_target = tmp_path / "output" / "extracted_audit.md"
    result = InputIngestor.ingest(sample_docx, save_path=save_target)

    assert save_target.exists()
    content_on_disk = save_target.read_text(encoding="utf-8")
    assert "<!-- INGESTION METADATA -->" in content_on_disk
    assert f"- **Nguồn:** `sample_prd.docx`" in content_on_disk
    assert "# Hệ Thống Tính Thuế VAT" in content_on_disk
    assert result in content_on_disk


def test_unsupported_file_extension(tmp_path: Path):
    """Kiểm tra thông báo lỗi khi đưa file không hỗ trợ."""
    dummy_pdf = tmp_path / "document.pdf"
    dummy_pdf.write_text("dummy", encoding="utf-8")

    with pytest.raises(ValueError, match="chưa được hỗ trợ"):
        InputIngestor.ingest(dummy_pdf)
