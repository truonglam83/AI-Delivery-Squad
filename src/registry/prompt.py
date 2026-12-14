"""Dựng system prompt cho một lần chạy skill từ khai báo (agent + skill + rules + contract).

Thứ tự khối và mốc cache nằm ở src/kit/prompt.py (khối dùng chung đứng trước để cache dùng chung được).
"""

from __future__ import annotations

from src.kit.prompt import build_parts
from src.registry.loader import Registry


def build_prompt(reg: Registry, agent_id: str, skill_id: str) -> str:
    return build_parts(reg, agent_id, skill_id).text()
