"""Unit tests for Rules & Knowledge Loader with Multi-Language & Database Support (Phase 3)."""

from config.settings import Settings
from src.utils.rules_loader import RulesLoader


def test_load_tech_lead_rules_has_bva_and_evidence():
    """Kiểm tra tech_lead_rules có đủ BVA, RTM, phân phối Task CSDL cho Dev và AC cho QA."""
    rules = RulesLoader.get_tech_lead_rules()
    assert len(rules) > 200
    assert "Boundary Value Analysis" in rules or "BVA" in rules
    assert "Evidence" in rules
    assert "GIVEN" in rules and "WHEN" in rules and "THEN" in rules
    assert "RTM" in rules or "Truy Vết" in rules
    assert "TL-DB-07" in rules
    assert "TL-DB-08" in rules
    assert "TASK-DB" in rules
    assert "AC-DB" in rules


def test_load_coding_standards_multi_language_and_db():
    """Kiểm tra coding_standards có kiến trúc 3 tầng (FE/BE/DB), triển khai TASK-DB và checklist Evidence."""
    standards = RulesLoader.get_coding_standards()
    assert len(standards) > 200
    assert "TypeScript" in standards
    assert "Python" in standards
    assert "Java" in standards
    assert "Go" in standards
    assert "Dự Án Đa Tầng (Fullstack & Database)" in standards
    assert "TASK-DB" in standards
    assert "DEV-DB-08" in standards
    assert "BigDecimal" in standards or "Reversible Migrations" in standards
    assert "Cyclomatic" in standards or "Đơn nhiệm" in standards


def test_load_testing_standards_istqb_and_db():
    """Kiểm tra testing_standards có quy chuẩn kiểm thử ISTQB, BVA 3 điểm, AAA và bao phủ AC-DB của Tech Lead."""
    testing = RulesLoader.get_testing_standards()
    assert len(testing) > 200
    assert "pytest" in testing
    assert "FIRST" in testing
    assert "Boundary Value Analysis" in testing or "BVA" in testing
    assert "Arrange - Act - Assert" in testing or "AAA" in testing
    assert "AC-DB" in testing
    assert "TEST-DB-08" in testing
    assert "CHECK" in testing or "Constraint" in testing
    assert "Evidence" in testing


def test_load_database_standards_enterprise_schema():
    """Kiểm tra database_standards có quy chuẩn Schema, Migration Up/Down, cấm FLOAT và Evidence checklist."""
    db_rules = RulesLoader.get_database_standards()
    assert len(db_rules) > 200
    assert "Reversible Migrations" in db_rules
    assert "FLOAT" in db_rules
    assert "DECIMAL" in db_rules
    assert "V2__update_tax_rates.sql" in db_rules
    assert "U2__rollback_tax_rates.sql" in db_rules
    assert "DB-SCH-01" in db_rules
    assert "DB-NUM-02" in db_rules
    assert "Evidence" in db_rules


def test_load_review_checklist_google_standards():
    """Kiểm tra review_checklist có bảng điểm 100, tiêu chí REV-DB-05 CSDL, quy ước BLOCKER/NIT và Evidence."""
    checklist = RulesLoader.get_review_checklist()
    assert len(checklist) > 200
    assert "100" in checklist
    assert "REV-DB-05" in checklist
    assert "BLOCKER" in checklist
    assert "NIT" in checklist
    assert "Evidence" in checklist


def test_language_header_dynamic_adaptation():
    """Kiểm tra language header tự động thích ứng với danh sách đa ngôn ngữ và hệ quản trị CSDL."""
    # Test cấu hình Fullstack: TypeScript (FE) + Java (BE) + PostgreSQL
    cfg_fullstack = Settings(
        TARGET_LANGUAGES=["typescript", "java"],
        DATABASE_ENGINE="postgresql",
        MIGRATION_TOOL="flyway"
    )
    header_fs = RulesLoader.get_language_header(cfg=cfg_fullstack)
    assert "POSTGRESQL" in header_fs
    assert "FLYWAY" in header_fs
    assert "TYPESCRIPT" in header_fs
    assert "JAVA" in header_fs
    assert "QUY TẮC PHÂN CHIA VAI TRÒ FULLSTACK 3 TẦNG" in header_fs
    assert "Tầng 3 (Database): Viết file SQL Migration" in header_fs
    assert "Jest / Vitest" in header_fs
    assert "JUnit 5 + AssertJ" in header_fs

    # Test cấu hình đơn ngôn ngữ Python + SQLite
    cfg_py = Settings(TARGET_LANGUAGES=["python"], DATABASE_ENGINE="sqlite")
    header_py = RulesLoader.get_language_header(cfg=cfg_py)
    assert "SQLITE" in header_py
    assert "PYTHON" in header_py
    assert ".py" in header_py
    assert "pytest" in header_py


def test_load_pm_rules_user_stories_and_scope():
    """Kiểm tra pm_rules có đủ In/Out Scope, User Stories, Business Rules và Evidence checklist."""
    pm_rules = RulesLoader.get_pm_rules()
    assert len(pm_rules) > 200
    assert "In-Scope" in pm_rules and "Out-of-Scope" in pm_rules
    assert "User Story" in pm_rules or "User Stories" in pm_rules
    assert "Business Rules" in pm_rules or "Ma Trận Quy Tắc Nghiệp Vụ" in pm_rules
    assert "PM-SC-01" in pm_rules
    assert "PM-US-02" in pm_rules
    assert "Evidence" in pm_rules


def test_load_debate_rules_consensus_protocol():
    """Kiểm tra debate_rules có quy chuẩn tranh biện 3 bên, tiêu chí PM/Dev và trạng thái CONSENSUS_APPROVED."""
    debate_rules = RulesLoader.get_debate_rules()
    assert len(debate_rules) > 200
    assert "PM Critic" in debate_rules
    assert "Dev Critic" in debate_rules
    assert "CONSENSUS_APPROVED" in debate_rules
    assert "DEB-PM-01" in debate_rules
    assert "DEB-DEV-02" in debate_rules
    assert "Evidence" in debate_rules


def test_composite_contexts_include_language_header_and_db():
    """Kiểm tra các hàm ngữ cảnh tổng hợp tự động chèn thông số ngôn ngữ và tiêu chuẩn CSDL."""
    cfg_stack = Settings(TARGET_LANGUAGES=["typescript", "python"], DATABASE_ENGINE="postgresql")
    
    # PM Context
    pm_ctx = RulesLoader.get_pm_context(cfg=cfg_stack)
    assert "BỘ THÔNG SỐ KỸ THUẬT STACK ĐẦY ĐỦ CỦA DỰ ÁN" in pm_ctx
    assert "PRD STANDARDS" in pm_ctx

    # Tech Lead Context
    planner_ctx = RulesLoader.get_planner_context(cfg=cfg_stack)
    assert "BỘ THÔNG SỐ KỸ THUẬT STACK ĐẦY ĐỦ CỦA DỰ ÁN" in planner_ctx
    assert "QUY CHUẨN THIẾT KẾ SCHEMA CƠ SỞ DỮ LIỆU" in planner_ctx
    assert "PRD ĐỂ ĐỐI CHIẾU VỚI PM" in planner_ctx

    # Debate Context
    debate_ctx = RulesLoader.get_debate_context(cfg=cfg_stack)
    assert "RFC CONSENSUS PROTOCOL" in debate_ctx
    assert "QUY CHUẨN THẨM ĐỊNH CƠ SỞ DỮ LIỆU" in debate_ctx
    
    # Developer Context
    dev_ctx = RulesLoader.get_developer_context(cfg=cfg_stack)
    assert "BỘ THÔNG SỐ KỸ THUẬT STACK ĐẦY ĐỦ CỦA DỰ ÁN" in dev_ctx
    assert "TYPESCRIPT" in dev_ctx
    assert "PYTHON" in dev_ctx
    assert "TIÊU CHUẨN LẬP TRÌNH" in dev_ctx
    assert "TIÊU CHUẨN KIỂM THỬ" in dev_ctx
    assert "QUY CHUẨN THIẾT KẾ CSDL & SCRIPT MIGRATION" in dev_ctx

    # Reviewer Context
    rev_ctx = RulesLoader.get_reviewer_context(cfg=cfg_stack)
    assert "QUY CHUẨN THẨM ĐỊNH SCHEMA CSDL & MIGRATION" in rev_ctx


def test_cache_mechanism():
    """Kiểm tra cơ chế cache bộ nhớ."""
    RulesLoader.clear_cache()
    c1 = RulesLoader.get_tech_lead_rules()
    c2 = RulesLoader.get_tech_lead_rules()
    assert c1 == c2

    RulesLoader.clear_cache()
    c3 = RulesLoader.get_tech_lead_rules()
    assert c1 == c3
