"""Rules and Knowledge Base Loader Module (Multi-Language Aware).

Chịu trách nhiệm nạp các file Markdown quy tắc và tri thức từ thư mục rules/ và knowledge/
vào bộ nhớ cache, đồng thời tự động điều chỉnh ngữ cảnh theo ngôn ngữ lập trình mục tiêu
(TARGET_LANGUAGE: Python, TypeScript, Java, Go,...) được định nghĩa trong file .env.
"""

from pathlib import Path
from typing import Dict, Optional
from config.settings import settings as default_settings, Settings

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
RULES_DIR = PROJECT_ROOT / "rules"
KNOWLEDGE_DIR = PROJECT_ROOT / "knowledge"


class RulesLoader:
    """Bộ nạp và quản lý tài liệu quy tắc, tri thức cho các Agent."""

    _cache: Dict[str, str] = {}

    @classmethod
    def read_markdown(cls, file_path: Path, use_cache: bool = True) -> str:
        """Đọc nội dung một file Markdown với cơ chế bộ nhớ đệm (cache)."""
        str_path = str(file_path.resolve())

        if use_cache and str_path in cls._cache:
            return cls._cache[str_path]

        if not file_path.exists():
            raise FileNotFoundError(f"Không tìm thấy tài liệu quy tắc tại: {file_path}")

        content = file_path.read_text(encoding="utf-8").strip()
        cls._cache[str_path] = content
        return content

    @classmethod
    def clear_cache(cls) -> None:
        """Xóa cache bộ nhớ khi người dùng sửa đổi file Markdown và muốn nạp lại."""
        cls._cache.clear()

    # --- Các hàm lấy từng tài liệu đơn lẻ ---

    @classmethod
    def get_pm_rules(cls) -> str:
        """Lấy quy chuẩn phân tích nghiệp vụ, User Stories và PRD của Product Manager (PM/BA)."""
        return cls.read_markdown(RULES_DIR / "pm_rules.md")

    @classmethod
    def get_tech_lead_rules(cls) -> str:
        """Lấy quy chuẩn phân tích, BVA và Acceptance Criteria của Tech Lead."""
        return cls.read_markdown(RULES_DIR / "tech_lead_rules.md")

    @classmethod
    def get_debate_rules(cls) -> str:
        """Lấy quy chuẩn tranh biện kỹ thuật 3 bên (PM, Dev, Tech Lead) và giao thức đồng thuận RFC."""
        return cls.read_markdown(RULES_DIR / "debate_rules.md")

    @classmethod
    def get_coding_standards(cls) -> str:
        """Lấy tiêu chuẩn kỹ thuật mã nguồn chuyên biệt (Source Code Engineering)."""
        return cls.read_markdown(RULES_DIR / "coding_standards.md")

    @classmethod
    def get_testing_standards(cls) -> str:
        """Lấy tiêu chuẩn kiểm thử phần mềm chuyên biệt (Software Testing & QA Standards)."""
        return cls.read_markdown(RULES_DIR / "testing_standards.md")

    @classmethod
    def get_database_standards(cls) -> str:
        """Lấy tiêu chuẩn thiết kế Schema, Migration và ràng buộc CSDL (Database Standards)."""
        return cls.read_markdown(RULES_DIR / "database_standards.md")

    @classmethod
    def get_review_checklist(cls) -> str:
        """Lấy bảng checklist và tiêu chí chấm điểm khắt khe của Reviewer."""
        return cls.read_markdown(RULES_DIR / "review_checklist.md")

    @classmethod
    def get_architecture_spec(cls) -> str:
        """Lấy đặc tả kiến trúc mẫu."""
        return cls.read_markdown(KNOWLEDGE_DIR / "architecture.md")

    @classmethod
    def get_common_errors(cls) -> str:
        """Lấy danh sách các bẫy lỗi và anti-patterns cần tránh."""
        return cls.read_markdown(KNOWLEDGE_DIR / "common_errors.md")

    # --- Các hàm tạo Header thông số ngôn ngữ & CSDL động ---

    @classmethod
    def get_language_header(cls, cfg: Optional[Settings] = None) -> str:
        """Tạo đoạn chỉ dẫn thông số kỹ thuật thích ứng với TARGET_LANGUAGES và DATABASE_ENGINE trong .env."""
        config = cfg or default_settings
        specs = config.get_language_specs()
        db_spec = config.get_database_spec()

        lines = [
            "=== BỘ THÔNG SỐ KỸ THUẬT STACK ĐẦY ĐỦ CỦA DỰ ÁN (FULLSTACK & DATABASE) ===",
            f"1. CƠ SỞ DỮ LIỆU MỤC TIÊU: {db_spec['engine'].upper()} (Công cụ Migration: {config.MIGRATION_TOOL.upper()})",
            f"   - Kiểu khóa chính chuẩn: {db_spec['pk_convention']}",
            f"   - Kiểu số tiền tệ/thuế (bắt buộc): {db_spec['money_type']}",
            f"   - Định dạng migration: `{db_spec['migration_format']}`",
            f"   - Best practices: {db_spec['best_practices']}",
            "\n2. NGÔN NGỮ LẬP TRÌNH & FRAMEWORK:"
        ]

        for i, s in enumerate(specs, start=1):
            lines.append(
                f"\n[{i}] {s['name'].upper()} (Vai trò: {s['role_hint']}):\n"
                f"  - Đuôi file mã nguồn: `{s['file_ext']}` | File kiểm thử: `{s['test_ext']}`\n"
                f"  - Framework kiểm thử bắt buộc: {s['test_framework']}\n"
                f"  - Chuẩn phong cách mã nguồn: {s['style_guide']}\n"
                f"  - Hệ thống kiểu dữ liệu: {s['type_system']}\n"
                f"  - Quy ước đặt tên: {s['conventions']}"
            )

        if len(specs) > 1:
            lines.append(
                "\n" + "-" * 60 + "\n"
                "📌 QUY TẮC PHÂN CHIA VAI TRÒ FULLSTACK 3 TẦNG:\n"
                "- Tầng 1 (Frontend): Viết UI Component & Test bằng ngôn ngữ Frontend (ví dụ TypeScript/React).\n"
                "- Tầng 2 (Backend): Viết REST API Controller, Service logic & Unit test bằng ngôn ngữ Backend (ví dụ Java/Python/Go).\n"
                "- Tầng 3 (Database): Viết file SQL Migration (V...__up.sql và U...__down.sql) tuân thủ chuẩn CSDL."
            )

        lines.append("=" * 60 + "\n")
        return "\n".join(lines)

    # --- Các hàm tổng hợp ngữ cảnh hoàn chỉnh cho từng Agent Node ---

    @classmethod
    def get_pm_context(cls, cfg: Optional[Settings] = None) -> str:
        """Ngữ cảnh hoàn chỉnh nạp cho Node PM / Business Analyst."""
        lang_header = cls.get_language_header(cfg)
        pm_rules = cls.get_pm_rules()
        return (
            f"{lang_header}\n"
            f"=== BỘ QUY CHUẨN ĐẶC TẢ YÊU CẦU NGHIỆP VỤ & USER STORIES (PRD STANDARDS) ===\n{pm_rules}"
        )

    @classmethod
    def get_planner_context(cls, cfg: Optional[Settings] = None) -> str:
        """Ngữ cảnh hoàn chỉnh nạp cho Node Tech Lead (Soạn thảo Draft Technical Spec)."""
        lang_header = cls.get_language_header(cfg)
        rules = cls.get_tech_lead_rules()
        db_rules = cls.get_database_standards()
        arch = cls.get_architecture_spec()
        pm_rules = cls.get_pm_rules()
        return (
            f"{lang_header}\n"
            f"=== 1. BỘ QUY CHUẨN LẬP KẾ HOẠCH & ACCEPTANCE CRITERIA (GOOGLE BDD + BVA) ===\n{rules}\n\n"
            f"=== 2. QUY CHUẨN THIẾT KẾ SCHEMA CƠ SỞ DỮ LIỆU ===\n{db_rules}\n\n"
            f"=== 3. KIẾN TRÚC MỤC TIÊU THAM CHIẾU ===\n{arch}\n\n"
            f"=== 4. QUY CHUẨN PRD ĐỂ ĐỐI CHIẾU VỚI PM ===\n{pm_rules}"
        )

    @classmethod
    def get_debate_context(cls, cfg: Optional[Settings] = None) -> str:
        """Ngữ cảnh hoàn chỉnh nạp cho Phòng Tranh Luận (Debate Room: PM + Dev + Tech Lead)."""
        lang_header = cls.get_language_header(cfg)
        debate = cls.get_debate_rules()
        db_rules = cls.get_database_standards()
        errors = cls.get_common_errors()
        return (
            f"{lang_header}\n"
            f"=== 1. QUY CHUẨN TRANH BIỆN KỸ THUẬT & ĐỒNG THUẬN (RFC CONSENSUS PROTOCOL) ===\n{debate}\n\n"
            f"=== 2. QUY CHUẨN THẨM ĐỊNH CƠ SỞ DỮ LIỆU ===\n{db_rules}\n\n"
            f"=== 3. CÁC BẪY LỖI & ANTI-PATTERNS CẦN SOI XÉT ===\n{errors}"
        )

    @classmethod
    def get_developer_context(cls, cfg: Optional[Settings] = None) -> str:
        """Ngữ cảnh hoàn chỉnh nạp cho Node 2 (Developer & Tester)."""
        lang_header = cls.get_language_header(cfg)
        coding = cls.get_coding_standards()
        testing = cls.get_testing_standards()
        db_rules = cls.get_database_standards()
        arch = cls.get_architecture_spec()
        errors = cls.get_common_errors()
        return (
            f"{lang_header}\n"
            f"=== 1. TIÊU CHUẨN LẬP TRÌNH MÃ NGUỒN CHUYÊN BIỆT (SOURCE CODE STANDARDS) ===\n{coding}\n\n"
            f"=== 2. TIÊU CHUẨN KIỂM THỬ PHẦN MỀM CHUYÊN BIỆT (TESTING & QA STANDARDS) ===\n{testing}\n\n"
            f"=== 3. QUY CHUẨN THIẾT KẾ CSDL & SCRIPT MIGRATION ===\n{db_rules}\n\n"
            f"=== 4. KIẾN TRÚC THAM CHIẾU ===\n{arch}\n\n"
            f"=== 5. CÁC BẪY LỖI THƯỜNG GẶP CẦN NÉ TRÁNH ===\n{errors}"
        )

    @classmethod
    def get_reviewer_context(cls, cfg: Optional[Settings] = None) -> str:
        """Ngữ cảnh hoàn chỉnh nạp cho Node 3 (Code Reviewer)."""
        lang_header = cls.get_language_header(cfg)
        checklist = cls.get_review_checklist()
        db_rules = cls.get_database_standards()
        errors = cls.get_common_errors()
        return (
            f"{lang_header}\n"
            f"=== 1. CỔNG KIỂM SOÁT CHẤT LƯỢNG & BẢNG ĐIỂM 100 (GOOGLE STANDARDS) ===\n{checklist}\n\n"
            f"=== 2. QUY CHUẨN THẨM ĐỊNH SCHEMA CSDL & MIGRATION ===\n{db_rules}\n\n"
            f"=== 3. DANH SÁCH LỖI BLOCKER CẦN BẮT ===\n{errors}"
        )
