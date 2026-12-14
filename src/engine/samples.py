"""Đầu ra mẫu của skill (mục "Đầu ra mẫu" trong SKILL.md), dùng làm agent giả.

Một số mẫu viết tắt phần lồng nhau bằng "…" để SKILL.md gọn. Trước khi dùng,
`repair` thay chỗ viết tắt bằng một đối tượng thật cùng contract lấy từ mẫu
của skill khác (ví dụ "scope": {"…": "…"} lấy từ mẫu của analyze-scope).
"""

from __future__ import annotations

import json
import re
import types
import typing
from functools import lru_cache
from pathlib import Path

from pydantic import BaseModel, ValidationError

import src.contracts.artifacts as A

ROOT = Path(__file__).resolve().parents[2]
_SAMPLE = re.compile(r"## Đầu ra mẫu.*?```json\n(.*?)```", re.S)
_PLACEHOLDERS = {"…", "...", ""}


def contract(name: str) -> type[BaseModel]:
    cls = getattr(A, name, None)
    if not (isinstance(cls, type) and issubclass(cls, BaseModel)):
        raise KeyError(f"Không có contract {name}")
    return cls


def raw_sample(skill_id: str) -> dict:
    md = (ROOT / "skills" / skill_id / "SKILL.md").read_text(encoding="utf-8")
    m = _SAMPLE.search(md)
    if not m:
        raise ValueError(f"{skill_id}: SKILL.md không có đầu ra mẫu dạng json")
    return json.loads(m.group(1))


def _is_placeholder(v) -> bool:
    if isinstance(v, str):
        return v.strip() in _PLACEHOLDERS or v.strip().startswith("…")
    if isinstance(v, dict):
        return bool(v) and all(_is_placeholder(k) for k in v)
    if isinstance(v, list):
        return bool(v) and all(_is_placeholder(x) for x in v)
    return False


def _unwrap(ann):
    """Optional[X] → X; trả (kiểu gốc, là list hay không)."""
    origin = typing.get_origin(ann)
    if origin in (typing.Union, types.UnionType):
        args = [a for a in typing.get_args(ann) if a is not type(None)]
        return _unwrap(args[0]) if len(args) == 1 else (ann, False)
    if origin is list:
        inner, _ = _unwrap(typing.get_args(ann)[0])
        return inner, True
    return ann, False


def _collect(obj: BaseModel, into: dict[str, dict]) -> None:
    """Ghi mọi đối tượng lồng nhau theo tên contract, giữ bản gặp đầu tiên."""
    into.setdefault(type(obj).__name__, obj.model_dump(mode="json"))
    for name in type(obj).model_fields:
        val = getattr(obj, name)
        for item in val if isinstance(val, list) else [val]:
            if isinstance(item, BaseModel):
                _collect(item, into)


@lru_cache(maxsize=1)
def fixtures() -> dict[str, dict]:
    """Contract → một đối tượng hợp lệ, gom từ các mẫu hợp lệ."""
    from src.registry.loader import load_registry

    reg, _ = load_registry(ROOT)
    out: dict[str, dict] = {}
    for sid, sk in sorted(reg.skills.items()):
        try:
            _collect(contract(sk.output.contract).model_validate(raw_sample(sid)), out)
        except (ValidationError, ValueError, KeyError):
            continue
    return out


def repair(data, model: type[BaseModel]):
    if not isinstance(data, dict):
        return data
    fx = fixtures()
    fixed = dict(data)
    for name, field in model.model_fields.items():
        if name not in fixed:
            continue
        inner, is_list = _unwrap(field.annotation)
        if not (isinstance(inner, type) and issubclass(inner, BaseModel)):
            continue
        val = fixed[name]
        if _is_placeholder(val) and inner.__name__ in fx:
            fixed[name] = [fx[inner.__name__]] if is_list else fx[inner.__name__]
        elif is_list and isinstance(val, list):
            fixed[name] = [repair(x, inner) for x in val]
        else:
            fixed[name] = repair(val, inner)
    return fixed


def sample_output(skill_id: str, contract_name: str) -> BaseModel:
    model = contract(contract_name)
    data = raw_sample(skill_id)
    try:
        return model.model_validate(data)
    except ValidationError:
        return model.model_validate(repair(data, model))
