"""W1 Ingestor: gộp tài liệu thành một bản Markdown (dùng lại InputIngestor)."""

from __future__ import annotations

import hashlib
from pathlib import Path

from src.contracts.artifacts import DocumentBundle, DocumentSource, SourceDocument
from src.ingestor import InputIngestor

SUPPORTED = {".docx": "docx", ".xlsx": "xlsx", ".md": "md", ".txt": "txt"}


def run(inputs: dict, ctx=None) -> DocumentBundle:
    source: DocumentSource = inputs["source"]
    docs, parts, warnings = [], [], []
    for raw in source.paths:
        path = Path(raw)
        kind = SUPPORTED.get(path.suffix.lower())
        if kind is None:
            warnings.append(f"Bỏ qua {path.name}: định dạng {path.suffix} chưa hỗ trợ")
            continue
        if not path.exists():
            warnings.append(f"Không tìm thấy {raw}")
            continue
        text = InputIngestor.ingest(path)
        docs.append(SourceDocument(
            path=str(path), kind=kind, chars=len(text),
            sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
        ))
        parts.append(f"<!-- source: {path.name} -->\n# {path.name}\n\n{text.strip()}\n")
    if not docs:
        raise ValueError("Không đọc được tài liệu nào: " + "; ".join(warnings))
    return DocumentBundle(documents=docs, markdown="\n".join(parts), warnings=warnings)
