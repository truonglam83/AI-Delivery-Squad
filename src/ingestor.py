"""Input Ingestor Module (Pure Python / Non-AI).

Chịu trách nhiệm trích xuất và chuẩn hóa mọi dạng tài liệu đầu vào
(Prompt chuỗi, file .txt, file Word .docx, file Excel .xlsx)
thành văn bản Markdown có cấu trúc 100% chính xác trước khi đưa vào LangGraph State.
"""

from pathlib import Path
from typing import Union
import os
import re
import pandas as pd
from docx import Document
from docx.text.paragraph import Paragraph
from docx.table import Table


class InputIngestor:
    """Bộ trích xuất và chuẩn hóa tài liệu đầu vào không dùng AI."""

    @staticmethod
    def parse_text(content: str) -> str:
        """Làm sạch và chuẩn hóa văn bản thô.

        - Đồng bộ ngắt dòng về \\n (chuẩn Unix/macOS).
        - Xóa khoảng trắng thừa ở cuối mỗi dòng.
        - Rút gọn nhiều dòng trống liên tiếp thành tối đa một dòng trống.
        - Cắt tỉa (strip) đầu và cuối chuỗi.
        """
        if not content:
            return ""

        # Chuẩn hóa ngắt dòng
        text = content.replace("\r\n", "\n").replace("\r", "\n")

        # Xóa khoảng trắng cuối mỗi dòng
        lines = [line.rstrip() for line in text.split("\n")]
        text = "\n".join(lines)

        # Rút gọn nhiều dòng trống liên tiếp
        text = re.sub(r"\n{3,}", "\n\n", text)

        return text.strip()

    @staticmethod
    def parse_docx(file_path: Union[str, Path]) -> str:
        """Trích xuất file Word (.docx) sang Markdown.

        Duyệt toàn bộ tài liệu theo thứ tự xuất hiện thực tế (document body order)
        giữ nguyên vị trí giữa Headings, Paragraphs, Lists và Tables.
        """
        path = Path(file_path)
        if not path.exists():
            raise FileNotFoundError(f"Không tìm thấy file Word: {path}")

        doc = Document(str(path))
        markdown_blocks = []

        # Duyệt theo đúng thứ tự XML body để không làm đảo lộn vị trí Paragraphs và Tables
        for child in doc.element.body:
            tag = child.tag.split("}")[-1]  # Bỏ namespace XML

            if tag == "p":
                p = Paragraph(child, doc)
                text = p.text.strip()
                if not text:
                    continue

                style_name = p.style.name.lower() if p.style else ""

                if "heading 1" in style_name:
                    markdown_blocks.append(f"# {text}")
                elif "heading 2" in style_name:
                    markdown_blocks.append(f"## {text}")
                elif "heading 3" in style_name:
                    markdown_blocks.append(f"### {text}")
                elif "bullet" in style_name or "list bullet" in style_name:
                    markdown_blocks.append(f"- {text}")
                elif "number" in style_name or "list number" in style_name:
                    markdown_blocks.append(f"1. {text}")
                else:
                    markdown_blocks.append(text)

            elif tag == "tbl":
                table = Table(child, doc)
                if not table.rows:
                    continue

                table_data = []
                for row in table.rows:
                    # Lấy text mỗi cell, thay thế ngắt dòng bên trong cell bằng khoảng trắng
                    row_cells = [
                        re.sub(r"\s+", " ", cell.text).strip()
                        for cell in row.cells
                    ]
                    table_data.append(row_cells)

                if table_data:
                    # Chuyển đổi thành bảng Markdown
                    header = table_data[0]
                    col_count = len(header)
                    separator = ["---"] * col_count

                    md_table_lines = [
                        "| " + " | ".join(header) + " |",
                        "| " + " | ".join(separator) + " |",
                    ]

                    for data_row in table_data[1:]:
                        # Đảm bảo đủ số cột
                        padded_row = data_row + [""] * (col_count - len(data_row))
                        md_table_lines.append("| " + " | ".join(padded_row[:col_count]) + " |")

                    markdown_blocks.append("\n".join(md_table_lines))

        return "\n\n".join(markdown_blocks).strip()

    @staticmethod
    def parse_xlsx(file_path: Union[str, Path], sheet_name: Union[str, list, None] = None) -> str:
        """Trích xuất file Excel (.xlsx) sang bảng Markdown.

        - Đọc tất cả các Sheets (hoặc sheet được chỉ định).
        - Bỏ qua các hàng/cột hoàn toàn rỗng.
        - Thay thế giá trị NaN thành ô trống.
        - Chuyển đổi mỗi sheet thành một bảng Markdown có tiêu đề rõ ràng.
        """
        path = Path(file_path)
        if not path.exists():
            raise FileNotFoundError(f"Không tìm thấy file Excel: {path}")

        excel_file = pd.ExcelFile(str(path), engine="openpyxl")
        target_sheets = [sheet_name] if isinstance(sheet_name, str) else (sheet_name or excel_file.sheet_names)

        sheets_markdown = []

        for sheet in target_sheets:
            if sheet not in excel_file.sheet_names:
                continue

            df = pd.read_excel(str(path), sheet_name=sheet, engine="openpyxl")

            # Bỏ qua các hàng và cột toàn NaN
            df_cleaned = df.dropna(how="all", axis=0).dropna(how="all", axis=1)

            sheets_markdown.append(f"### Sheet: {sheet}\n")

            if df_cleaned.empty:
                sheets_markdown.append("*Sheet này không có dữ liệu.*\n")
            else:
                # Điền ô NaN thành khoảng trắng
                df_filled = df_cleaned.fillna("")
                md_table = df_filled.to_markdown(index=False)
                sheets_markdown.append(f"{md_table}\n")

        return "\n\n".join(sheets_markdown).strip()

    @classmethod
    def ingest(
        cls,
        input_source: Union[str, Path],
        save_path: Union[str, Path, None] = None,
    ) -> str:
        """Phương thức Facade chính để nạp và chuẩn hóa dữ liệu.

        Tự động phát hiện kiểu input:
        1. File .docx -> Gọi parse_docx.
        2. File .xlsx / .xls -> Gọi parse_xlsx.
        3. File .txt / .md -> Đọc file rồi gọi parse_text.
        4. Chuỗi Prompt gõ tay -> Gọi parse_text.

        Nếu có `save_path`, tự động lưu bản Markdown trích xuất ra đĩa kèm Metadata
        để phục vụ audit, đối soát ngược (CR) và hiển thị UI.
        """
        source_str = str(input_source).strip()
        path_candidate = Path(source_str)
        extracted_content = ""
        source_name = "Direct CLI Prompt / Plain Text"

        # Kiểm tra xem input có phải là file tồn tại trên đĩa không
        if path_candidate.exists() and path_candidate.is_file():
            suffix = path_candidate.suffix.lower()
            source_name = path_candidate.name

            if suffix == ".docx":
                extracted_content = cls.parse_docx(path_candidate)
            elif suffix in [".xlsx", ".xls"]:
                extracted_content = cls.parse_xlsx(path_candidate)
            elif suffix in [".txt", ".md"]:
                with open(path_candidate, "r", encoding="utf-8") as f:
                    extracted_content = cls.parse_text(f.read())
            else:
                raise ValueError(
                    f"Định dạng file '{suffix}' chưa được hỗ trợ. "
                    "Hệ thống chỉ hỗ trợ: .docx, .xlsx, .xls, .txt, .md"
                )
        else:
            # Không phải đường dẫn file -> Coi như chuỗi prompt thô
            extracted_content = cls.parse_text(source_str)

        # Lưu bản trích xuất ra đĩa nếu được yêu cầu
        if save_path:
            out_file = Path(save_path)
            out_file.parent.mkdir(parents=True, exist_ok=True)

            metadata_header = (
                f"<!-- INGESTION METADATA -->\n"
                f"- **Nguồn:** `{source_name}`\n"
                f"- **Độ dài ký tự:** {len(extracted_content):,} chars\n"
                f"- **Parser:** Pure Python (Non-AI Ingestor)\n"
                f"{'-' * 50}\n\n"
            )

            with open(out_file, "w", encoding="utf-8") as f:
                f.write(metadata_header + extracted_content)

        return extracted_content
