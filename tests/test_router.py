"""Unit tests for Dynamic LLM Router & Settings (Phase 2)."""

import pytest
from langchain_anthropic import ChatAnthropic
from langchain_google_genai import ChatGoogleGenerativeAI

from config.settings import Settings
from config.llm_router import get_orchestrator_model, get_worker_model, get_model_info


def test_router_both_keys_present():
    """Test case 1: Cung cấp đầy đủ cả 2 key -> Orchestrator dùng Claude, Worker dùng Gemini."""
    cfg = Settings(
        ANTHROPIC_API_KEY="sk-ant-test-key-12345",
        GEMINI_API_KEY="AIzaSy-test-key-67890",
        ORCHESTRATOR_PROVIDER="anthropic",
        WORKER_PROVIDER="google",
        ENABLE_FALLBACK=True,
    )

    orchestrator = get_orchestrator_model(cfg=cfg)
    worker = get_worker_model(cfg=cfg)

    assert isinstance(orchestrator, ChatAnthropic)
    assert orchestrator.model == "claude-3-opus-20240229"

    assert isinstance(worker, ChatGoogleGenerativeAI)
    assert worker.model.endswith(cfg.GEMINI_FLASH_MODEL)


def test_router_fallback_when_anthropic_key_missing():
    """Test case 2: Thiếu Claude key -> Orchestrator tự động fallback sang Gemini Pro không bị crash."""
    cfg = Settings(
        ANTHROPIC_API_KEY=None,
        GEMINI_API_KEY="AIzaSy-test-key-67890",
        ORCHESTRATOR_PROVIDER="anthropic",
        WORKER_PROVIDER="google",
        ENABLE_FALLBACK=True,
    )

    orchestrator = get_orchestrator_model(cfg=cfg)
    assert isinstance(orchestrator, ChatGoogleGenerativeAI)
    assert orchestrator.model.endswith(cfg.GEMINI_PRO_MODEL)


def test_router_raises_when_no_keys_at_all():
    """Test case 3: Không có bất kỳ key nào -> Báo lỗi cấu hình rõ ràng."""
    cfg = Settings(
        ANTHROPIC_API_KEY=None,
        GEMINI_API_KEY=None,
        ENABLE_FALLBACK=True,
    )

    with pytest.raises(ValueError, match="Không tìm thấy ANTHROPIC_API_KEY hoặc GEMINI_API_KEY"):
        get_orchestrator_model(cfg=cfg)


def test_router_custom_temperature():
    """Test case 4: Kiểm tra truyền nhiệt độ tùy biến vào model."""
    cfg = Settings(
        GEMINI_API_KEY="AIzaSy-test-key-67890",
        ENABLE_FALLBACK=True,
    )

    worker = get_worker_model(temperature=0.7, cfg=cfg)
    assert worker.temperature == 0.7


def test_get_model_info_helper():
    """Test case 5: Kiểm tra hàm lấy thông tin trạng thái model cho UI Dashboard."""
    cfg = Settings(
        ANTHROPIC_API_KEY=None,
        GEMINI_API_KEY="AIzaSy-test-key-67890",
        ENABLE_FALLBACK=True,
    )

    info = get_model_info(cfg=cfg)
    assert "[Fallback]" in info["orchestrator_model"]
    assert "Gemini Flash" in info["worker_model"]
    assert info["has_anthropic_key"] is False
    assert info["has_gemini_key"] is True
