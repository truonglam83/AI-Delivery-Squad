"""JSON gọn cho model đọc: ít token hơn, nội dung không đổi.

- `compact_json`: bỏ thụt lề, khoảng trắng sau dấu phẩy; bỏ field None, chuỗi rỗng, list/dict rỗng
  (thiếu field và field rỗng có cùng nghĩa với model). Giữ False và 0 vì đó là giá trị thật.
- `compact_schema`: bỏ từ khoá `title` của JSON schema (Pydantic tự sinh, chỉ lặp lại tên field).
  Chỉ dùng cho phần schema in trong prompt; engine vẫn kiểm output bằng model Pydantic đầy đủ.
"""

from __future__ import annotations

import json
from typing import Any

from pydantic import BaseModel

_EMPTY = (None, "", [], {})


def prune(value: Any) -> Any:
    if isinstance(value, dict):
        out = {}
        for k, v in value.items():
            v = prune(v)
            if not any(v is e or (type(v) is type(e) and v == e) for e in _EMPTY):
                out[k] = v
        return out
    if isinstance(value, list):
        return [prune(v) for v in value]
    return value


def to_data(value: Any) -> Any:
    return value.model_dump(mode="json") if isinstance(value, BaseModel) else value


def compact_json(value: Any) -> str:
    return json.dumps(prune(to_data(value)), ensure_ascii=False, separators=(",", ":"))


# Từ khoá schema mà giá trị là map tên → schema con (key ở đây là tên do người đặt, không phải từ khoá)
_NAME_MAPS = {"properties", "$defs", "definitions", "patternProperties"}


def strip_titles(schema: Any) -> Any:
    if isinstance(schema, list):
        return [strip_titles(s) for s in schema]
    if not isinstance(schema, dict):
        return schema
    out = {}
    for k, v in schema.items():
        if k == "title" and isinstance(v, str):
            continue
        if k in _NAME_MAPS and isinstance(v, dict):
            out[k] = {name: strip_titles(sub) for name, sub in v.items()}
        else:
            out[k] = strip_titles(v)
    return out


def compact_schema(schema: dict) -> str:
    return json.dumps(strip_titles(schema), ensure_ascii=False, separators=(",", ":"))
