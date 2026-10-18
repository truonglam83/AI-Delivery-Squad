"""Dynamic LLM Router & Factory Module.

Cấp phát instance Model tương ứng theo từng vai trò (Orchestrator vs Worker)
và xử lý cơ chế Fallback tự động từ Claude sang Gemini Pro khi thiếu key.
"""

from typing import Optional, Dict, Any
import logging
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_anthropic import ChatAnthropic
from langchain_google_genai import ChatGoogleGenerativeAI

from config.settings import settings as default_settings, Settings

logger = logging.getLogger("ai_delivery_squad.llm_router")


def get_orchestrator_model(
    temperature: Optional[float] = None,
    cfg: Optional[Settings] = None
) -> BaseChatModel:
    """Cấp phát Model cho vai trò Orchestrator (Tech Lead / Planner & Reviewer).

    Quy tắc cấp phát:
    1. Nếu cấu hình là 'anthropic' và có ANTHROPIC_API_KEY hợp lệ:
       -> Trả về ChatAnthropic (mặc định claude-3-opus).
    2. Nếu không có ANTHROPIC_API_KEY hoặc ENABLE_FALLBACK=True (và có GEMINI_API_KEY):
       -> Tự động fallback sang ChatGoogleGenerativeAI (mặc định gemini-2.5-pro).
    3. Nếu không có bất kỳ API Key nào:
       -> Báo lỗi rõ ràng hướng dẫn người dùng điền key vào file .env.
    """
    config = cfg or default_settings
    temp = temperature if temperature is not None else config.TEMPERATURE_PLANNER

    # Trường hợp 1: Sử dụng Anthropic Claude
    if config.ORCHESTRATOR_PROVIDER == "anthropic" and config.ANTHROPIC_API_KEY:
        logger.info(f"Khởi tạo Orchestrator với Anthropic ({config.ANTHROPIC_MODEL})")
        return ChatAnthropic(
            model=config.ANTHROPIC_MODEL,
            api_key=config.ANTHROPIC_API_KEY,
            temperature=temp,
        )

    # Trường hợp 2: Fallback sang Google Gemini Pro
    if config.ENABLE_FALLBACK or config.ORCHESTRATOR_PROVIDER == "google":
        if config.GEMINI_API_KEY:
            logger.warning(
                "⚠️ [FALLBACK KÍCH HOẠT] Không tìm thấy ANTHROPIC_API_KEY hoặc bật fallback. "
                f"Chuyển Orchestrator sang Google GenAI ({config.GEMINI_PRO_MODEL})."
            )
            return ChatGoogleGenerativeAI(
                model=config.GEMINI_PRO_MODEL,
                google_api_key=config.GEMINI_API_KEY,
                temperature=temp,
            )

    # Trường hợp 3: Thiếu cả 2 key
    raise ValueError(
        "❌ Lỗi cấu hình LLM: Không tìm thấy ANTHROPIC_API_KEY hoặc GEMINI_API_KEY hợp lệ.\n"
        "Vui lòng mở file .env và điền ít nhất một API Key để hệ thống có thể hoạt động."
    )


def get_worker_model(
    temperature: Optional[float] = None,
    cfg: Optional[Settings] = None
) -> BaseChatModel:
    """Cấp phát Model cho vai trò Worker (Developer / Coder / Tester).

    Mặc định sử dụng Gemini Flash (gemini-2.5-flash) để tối ưu chi phí và tốc độ sinh mã.
    """
    config = cfg or default_settings
    temp = temperature if temperature is not None else config.TEMPERATURE_DEVELOPER

    if config.GEMINI_API_KEY:
        logger.info(f"Khởi tạo Worker với Google Gemini ({config.GEMINI_FLASH_MODEL})")
        return ChatGoogleGenerativeAI(
            model=config.GEMINI_FLASH_MODEL,
            google_api_key=config.GEMINI_API_KEY,
            temperature=temp,
        )

    # Nếu không có key Gemini nhưng có key Claude, cho phép fallback worker sang Claude
    if config.ANTHROPIC_API_KEY:
        logger.warning(
            "⚠️ Không tìm thấy GEMINI_API_KEY cho Worker. "
            f"Fallback tạm sang Anthropic ({config.ANTHROPIC_MODEL})."
        )
        return ChatAnthropic(
            model=config.ANTHROPIC_MODEL,
            api_key=config.ANTHROPIC_API_KEY,
            temperature=temp,
        )

    raise ValueError(
        "❌ Lỗi cấu hình Worker: Không tìm thấy GEMINI_API_KEY trong file .env."
    )


def get_model_info(cfg: Optional[Settings] = None) -> Dict[str, Any]:
    """Trả về thông tin trạng thái các model đang hoạt động (dùng cho Log và UI Dashboard)."""
    config = cfg or default_settings

    has_anthropic = bool(config.ANTHROPIC_API_KEY)
    has_gemini = bool(config.GEMINI_API_KEY)

    orchestrator_active = (
        f"Claude ({config.ANTHROPIC_MODEL})"
        if (config.ORCHESTRATOR_PROVIDER == "anthropic" and has_anthropic)
        else f"Gemini ({config.GEMINI_PRO_MODEL}) [Fallback]"
    )

    worker_active = (
        f"Gemini Flash ({config.GEMINI_FLASH_MODEL})"
        if has_gemini
        else f"Claude ({config.ANTHROPIC_MODEL}) [Fallback]"
    )

    return {
        "orchestrator_model": orchestrator_active,
        "worker_model": worker_active,
        "has_anthropic_key": has_anthropic,
        "has_gemini_key": has_gemini,
        "fallback_enabled": config.ENABLE_FALLBACK,
    }
