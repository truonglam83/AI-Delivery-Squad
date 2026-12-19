"""Knowledge graph của dự án: đọc docs, registry, code, artifact -> SQLite (node, cạnh, FTS) -> agent tra cứu qua MCP.

Xem docs/KNOWLEDGE_GRAPH.md.
"""

from src.kg.query import KnowledgeGraph
from src.kg.store import KnowledgeStore

__all__ = ["KnowledgeGraph", "KnowledgeStore"]
