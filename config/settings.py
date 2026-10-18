"""Settings module for AI Delivery Squad.

Đọc và quản lý toàn bộ biến môi trường từ file .env với Pydantic,
hỗ trợ giá trị mặc định, kiểm tra kiểu dữ liệu và định nghĩa retry limits.
"""

from pathlib import Path
from typing import Optional
import os
from dotenv import load_dotenv
from pydantic import BaseModel, Field

# Tự động tìm file .env tại thư mục gốc của project
PROJECT_ROOT = Path(__file__).resolve().parent.parent
ENV_PATH = PROJECT_ROOT / ".env"

if ENV_PATH.exists():
    load_dotenv(dotenv_path=ENV_PATH, override=True)


class Settings(BaseModel):
    """Lớp cấu hình tập trung của hệ thống."""

    # Provider mặc định
    ORCHESTRATOR_PROVIDER: str = Field(default="anthropic", description="Provider cho Tech Lead & Reviewer")
    WORKER_PROVIDER: str = Field(default="google", description="Provider cho Developer / Coder")

    # Danh sách các ngôn ngữ lập trình mục tiêu (vd: ["typescript", "java"])
    TARGET_LANGUAGES: list[str] = Field(
        default=["python"], 
        description="Danh sách ngôn ngữ lập trình (vd: ['typescript', 'java'] cho dự án Fullstack)"
    )

    # Cấu hình Cơ sở dữ liệu & Migration
    DATABASE_ENGINE: str = Field(
        default="postgresql",
        description="Hệ quản trị CSDL mục tiêu: postgresql, mysql, sqlite, mongodb"
    )
    MIGRATION_TOOL: str = Field(
        default="flyway",
        description="Công cụ quản lý schema migration: flyway, liquibase, alembic, prisma"
    )

    @property
    def TARGET_LANGUAGE(self) -> str:
        """Thuộc tính tương thích ngược trả về ngôn ngữ chính đầu tiên."""
        return self.TARGET_LANGUAGES[0] if self.TARGET_LANGUAGES else "python"

    # API Keys
    ANTHROPIC_API_KEY: Optional[str] = Field(default=None, description="API Key của Anthropic (Claude)")
    GEMINI_API_KEY: Optional[str] = Field(default=None, description="API Key của Google GenAI (Gemini)")

    # Model Identifiers
    ANTHROPIC_MODEL: str = Field(default="claude-3-opus-20240229", description="Model cho Orchestrator")
    GEMINI_PRO_MODEL: str = Field(default="gemini-2.5-pro", description="Model fallback cho Orchestrator")
    GEMINI_FLASH_MODEL: str = Field(default="gemini-3.8-flash", description="Model cho Worker (Developer)")

    # Fallback Mechanism
    ENABLE_FALLBACK: bool = Field(
        default=True, 
        description="Tự động fallback sang Gemini Pro nếu thiếu Claude API Key"
    )

    # Pipeline Settings
    MAX_REVIEW_RETRIES: int = Field(default=3, description="Số lần retry tối đa khi Code Review FAILED")
    TEMPERATURE_PLANNER: float = Field(default=0.2, description="Nhiệt độ sinh của Tech Lead (Logic & AC)")
    TEMPERATURE_DEVELOPER: float = Field(default=0.2, description="Nhiệt độ sinh của Developer (Mã nguồn)")
    TEMPERATURE_REVIEWER: float = Field(default=0.1, description="Nhiệt độ sinh của Reviewer (Khắt khe)")

    @classmethod
    def load(cls) -> "Settings":
        """Load cấu hình từ môi trường hệ thống hoặc file .env."""
        def clean_val(val: Optional[str]) -> Optional[str]:
            if val is None:
                return None
            v = val.strip().strip("'\"")
            return v if v else None

        anthropic_key = clean_val(os.getenv("ANTHROPIC_API_KEY"))
        gemini_key = clean_val(os.getenv("GEMINI_API_KEY"))

        if anthropic_key and (anthropic_key.startswith("sk-ant-...") or anthropic_key == ""):
            anthropic_key = None
        if gemini_key and (gemini_key.startswith("AIzaSy...") or gemini_key == ""):
            gemini_key = None

        enable_fb = os.getenv("ENABLE_FALLBACK", "true").lower() in ("true", "1", "yes")

        # Parse danh sách ngôn ngữ từ TARGET_LANGUAGES hoặc TARGET_LANGUAGE (cách nhau bởi dấu phẩy)
        raw_langs = os.getenv("TARGET_LANGUAGES") or os.getenv("TARGET_LANGUAGE", "python")
        parsed_langs = [l.strip().lower() for l in raw_langs.split(",") if l.strip()]
        if not parsed_langs:
            parsed_langs = ["python"]

        return cls(
            ORCHESTRATOR_PROVIDER=os.getenv("ORCHESTRATOR_PROVIDER", "anthropic"),
            WORKER_PROVIDER=os.getenv("WORKER_PROVIDER", "google"),
            TARGET_LANGUAGES=parsed_langs,
            DATABASE_ENGINE=os.getenv("DATABASE_ENGINE", "postgresql").lower().strip(),
            MIGRATION_TOOL=os.getenv("MIGRATION_TOOL", "flyway").lower().strip(),
            ANTHROPIC_API_KEY=anthropic_key,
            GEMINI_API_KEY=gemini_key,
            ANTHROPIC_MODEL=os.getenv("ANTHROPIC_MODEL", "claude-3-opus-20240229"),
            GEMINI_PRO_MODEL=os.getenv("GEMINI_PRO_MODEL", "gemini-2.5-pro"),
            GEMINI_FLASH_MODEL=os.getenv("GEMINI_FLASH_MODEL", "gemini-3.8-flash"),
            ENABLE_FALLBACK=enable_fb,
            MAX_REVIEW_RETRIES=int(os.getenv("MAX_REVIEW_RETRIES", "3")),
            TEMPERATURE_PLANNER=float(os.getenv("TEMPERATURE_PLANNER", "0.2")),
            TEMPERATURE_DEVELOPER=float(os.getenv("TEMPERATURE_DEVELOPER", "0.2")),
            TEMPERATURE_REVIEWER=float(os.getenv("TEMPERATURE_REVIEWER", "0.1")),
        )

    @classmethod
    def get_supported_language_registry(cls) -> dict:
        """Đăng ký thông số kỹ thuật chuẩn của các ngôn ngữ lập trình."""
        return {
            "python": {
                "name": "Python",
                "role_hint": "Backend / Data / Core Logic",
                "file_ext": ".py",
                "test_ext": "test_{name}.py",
                "test_framework": "pytest",
                "style_guide": "PEP 8",
                "type_system": "Strict Type Annotations (typing, Union, Optional)",
                "conventions": "Hàm/biến: snake_case, Lớp: PascalCase, Hằng số: UPPER_SNAKE_CASE",
            },
            "typescript": {
                "name": "TypeScript",
                "role_hint": "Frontend (React/Next.js) hoặc Node.js Backend",
                "file_ext": ".ts",
                "test_ext": "{name}.test.ts",
                "test_framework": "Jest / Vitest",
                "style_guide": "ESLint / Airbnb TypeScript Style",
                "type_system": "Strict Typing (StrictNullChecks, CẤM 'any')",
                "conventions": "Hàm/biến: camelCase, Lớp/Interface: PascalCase, Hằng số: UPPER_SNAKE_CASE",
            },
            "javascript": {
                "name": "JavaScript",
                "role_hint": "Frontend / Web Browser / Node.js",
                "file_ext": ".js",
                "test_ext": "{name}.test.js",
                "test_framework": "Jest / Mocha",
                "style_guide": "StandardJS / Airbnb Style",
                "type_system": "JSDoc type annotations đầy đủ",
                "conventions": "Hàm/biến: camelCase, Lớp: PascalCase, Hằng số: UPPER_SNAKE_CASE",
            },
            "java": {
                "name": "Java",
                "role_hint": "Enterprise Backend / Microservices (Spring Boot)",
                "file_ext": ".java",
                "test_ext": "{name}Test.java",
                "test_framework": "JUnit 5 + AssertJ",
                "style_guide": "Google Java Style Guide",
                "type_system": "Strong Static Typing, Generics",
                "conventions": "Phương thức/biến: camelCase, Lớp: PascalCase, Gói: lowercase",
            },
            "golang": {
                "name": "Go (Golang)",
                "role_hint": "High-Performance Backend / Cloud Services",
                "file_ext": ".go",
                "test_ext": "{name}_test.go",
                "test_framework": "Go standard testing package",
                "style_guide": "Effective Go / go fmt",
                "type_system": "Static Typing with Structs & Interfaces",
                "conventions": "Exported: PascalCase, Unexported: camelCase, error checking tường minh",
            },
        }

    def get_language_spec(self, lang: Optional[str] = None) -> dict:
        """Lấy đặc tả của một ngôn ngữ cụ thể (hoặc ngôn ngữ đầu tiên trong list)."""
        registry = self.get_supported_language_registry()
        target = (lang or self.TARGET_LANGUAGE).lower()
        return registry.get(target, registry["python"])

    def get_language_specs(self) -> list[dict]:
        """Trả về danh sách đặc tả kỹ thuật của TOÀN BỘ các ngôn ngữ trong TARGET_LANGUAGES."""
        registry = self.get_supported_language_registry()
        result = []
        for l in self.TARGET_LANGUAGES:
            spec = registry.get(l.lower())
            if spec:
                result.append(spec)
            else:
                # Ngôn ngữ chưa có trong registry -> tạo spec generic
                result.append({
                    "name": l.title(),
                    "role_hint": "Custom Language",
                    "file_ext": f".{l}",
                    "test_ext": f"test_{l}",
                    "test_framework": f"{l} testing standard",
                    "style_guide": "Standard Best Practices",
                    "type_system": "Standard Typing",
                    "conventions": "Standard Conventions",
                })
        return result

    def get_database_spec(self) -> dict:
        """Trả về thông số kỹ thuật chuẩn của Hệ quản trị CSDL mục tiêu."""
        db_registry = {
            "postgresql": {
                "engine": "PostgreSQL",
                "pk_convention": "UUID v4 (uuid_generate_v4()) hoặc BIGSERIAL",
                "money_type": "NUMERIC(15, 2) hoặc DECIMAL(18, 4) - CẤM FLOAT/DOUBLE",
                "timestamp_type": "TIMESTAMP WITH TIME ZONE (TIMESTAMPTZ)",
                "migration_format": "V{version}__{description}.sql (Flyway / Liquibase)",
                "best_practices": "B-Tree Index cho FKs, Partial Index cho status, JSONB cho metadata",
            },
            "mysql": {
                "engine": "MySQL (InnoDB)",
                "pk_convention": "BIGINT UNSIGNED AUTO_INCREMENT hoặc VARCHAR(36) UUID",
                "money_type": "DECIMAL(15, 2) hoặc DECIMAL(18, 4) - CẤM FLOAT/DOUBLE",
                "timestamp_type": "DATETIME(6) hoặc TIMESTAMP",
                "migration_format": "V{version}__{description}.sql",
                "best_practices": "InnoDB Engine bắt buộc, Foreign Key Constraints đầy đủ",
            },
            "sqlite": {
                "engine": "SQLite",
                "pk_convention": "INTEGER PRIMARY KEY AUTOINCREMENT",
                "money_type": "INTEGER (lưu đơn vị cents/xu) hoặc REAL với ROUND",
                "timestamp_type": "TEXT (ISO8601 YYYY-MM-DD HH:MM:SS)",
                "migration_format": "migrations/YYYYMMDD_description.sql",
                "best_practices": "Bật PRAGMA foreign_keys = ON",
            },
            "mongodb": {
                "engine": "MongoDB (NoSQL Document)",
                "pk_convention": "ObjectId (_id)",
                "money_type": "Decimal128 (BSON) - CẤM Number/Double",
                "timestamp_type": "ISODate()",
                "migration_format": "migrate-mongo scripts",
                "best_practices": "Compound indexes cho query lọc, Schema Validation JSON Schema",
            },
        }
        db = self.DATABASE_ENGINE.lower()
        return db_registry.get(db, db_registry["postgresql"])


# Singleton instance để tái sử dụng xuyên suốt project
settings = Settings.load()
