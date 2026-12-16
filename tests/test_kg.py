"""Knowledge graph: trích node/cạnh, lưu SQLite incremental, tìm kiếm, ảnh hưởng, đường nối, xuất HTML."""

import json
from pathlib import Path

import pytest

from src.engine.samples import fixtures
from src.kg import build
from src.kg.extract import Vocabulary, extract_markdown
from src.kg.html import export_html
from src.kg.measure import measure
from src.kg.query import KnowledgeGraph
from src.kg.store import fold

ROOT = Path(__file__).resolve().parent.parent

DOC = """# Hướng dẫn

Mở đầu.

## Quyết định kiến trúc

Dùng SQLite. Xem [engine](ENGINE.md) và skill analyze-scope, contract `TaskPlan`, yêu cầu REQ-001.

```
# không phải heading
```

### Chi tiết

Đoạn con.
"""


@pytest.fixture
def kg(tmp_path):
    return KnowledgeGraph(tmp_path / "kg.sqlite", "t")


def test_markdown_sections_links_mentions():
    vocab = Vocabulary(terms={"analyze-scope": "skill:analyze-scope", "TaskPlan": "contract:TaskPlan"})
    out = extract_markdown("docs/GUIDE.md", DOC, vocab)
    sec = {n.id: n for n in out.nodes}
    assert set(sec) == {"doc:docs/GUIDE.md", "sec:docs/GUIDE.md#L1", "sec:docs/GUIDE.md#L5", "sec:docs/GUIDE.md#L13"}
    assert sec["sec:docs/GUIDE.md#L5"].name == "Quyết định kiến trúc" and sec["sec:docs/GUIDE.md#L5"].line_end == 12
    edges = {(e.src, e.rel, e.dst) for e in out.edges}
    assert ("sec:docs/GUIDE.md#L1", "contains", "sec:docs/GUIDE.md#L5") in edges
    assert ("sec:docs/GUIDE.md#L5", "contains", "sec:docs/GUIDE.md#L13") in edges  # ### nằm trong ##
    assert ("sec:docs/GUIDE.md#L5", "links_to", "doc:docs/ENGINE.md") in edges
    for dst in ("skill:analyze-scope", "contract:TaskPlan", "requirement:REQ-001"):
        assert ("sec:docs/GUIDE.md#L5", "mentions", dst) in edges


def test_fold_vietnamese():
    assert fold("Quyết Định đồng bộ") == "quyet dinh dong bo"


def _repo(tmp_path: Path) -> Path:
    root = tmp_path / "repo"
    (root / "docs").mkdir(parents=True)
    (root / "docs" / "GUIDE.md").write_text(DOC, encoding="utf-8")
    (root / "docs" / "ENGINE.md").write_text("# Engine\n\n## Lưu state\n\nState lưu ở SQLite.\n", encoding="utf-8")
    (root / "app.py").write_text('"""Ứng dụng."""\nimport helper\n\n\ndef run():\n    """Chạy app."""\n', encoding="utf-8")
    (root / "helper.py").write_text("def x():\n    pass\n", encoding="utf-8")
    return root


def test_incremental_build_and_remove(kg, tmp_path):
    root = _repo(tmp_path)
    r1 = build.index_repo(kg.store, "t", root)
    assert len(r1.indexed) == 4
    assert build.index_repo(kg.store, "t", root).unchanged == 4  # không đổi gì thì không index lại
    (root / "docs" / "ENGINE.md").write_text("# Engine\n\n## Checkpoint\n\nDừng ở cổng.\n", encoding="utf-8")
    assert build.index_repo(kg.store, "t", root).indexed == ["docs/ENGINE.md"]  # chỉ file đổi
    (root / "helper.py").unlink()
    r3 = build.index_repo(kg.store, "t", root)
    assert r3.removed == ["file:helper.py"] and "app.py" in r3.indexed  # app.py import helper nên index lại
    assert kg.store.get("t", "sec:docs/ENGINE.md#L3").name == "Checkpoint"
    assert kg.store.get("t", "code:helper.py") is None
    assert "Lưu state" not in kg.search("luu state")  # bản cũ đã gỡ khỏi chỉ mục tìm kiếm
    assert "code:app.py --imports" not in kg.explain("code:app.py")


def test_search_explain_read(kg, tmp_path):
    build.index_repo(kg.store, "t", _repo(tmp_path))
    hits = kg.search("quyet dinh kien truc")  # gõ không dấu vẫn ra
    assert hits.startswith("- sec:docs/GUIDE.md#L5 [section] Quyết định kiến trúc")
    assert "docs/GUIDE.md:5-12" in hits
    assert "--links_to--> doc:docs/ENGINE.md" in kg.explain("Quyết định kiến trúc")
    body = kg.read("sec:docs/GUIDE.md#L5")
    assert "Dùng SQLite" in body and "Đoạn con" not in body  # chỉ đúng đoạn, không lấy section sau
    assert "symbol:app.py::run" in kg.explain("code:app.py")
    assert "Không tìm thấy" in kg.search("zzzz")


def _artifacts() -> dict:
    f = fixtures()
    return {k: f[k] for k in ("ScopeAnalysis", "StoryBacklog", "TaskPlan", "ApiContract", "DataModel", "TestSuite",
                              "IssueSet", "AssignmentPlan", "TechSpec", "DocumentBundle")}


def test_artifacts_impact_and_path(kg):
    assert build.index_artifacts(kg.store, "t", "run:r1", _artifacts())
    assert not build.index_artifacts(kg.store, "t", "run:r1", _artifacts())  # cùng dữ liệu: bỏ qua
    out, _ = kg.store.edges("t", "task:TASK-002")
    rels = {(e.rel, e.dst) for e in out}
    assert ("implements", "story:US-001") in rels and ("depends_on", "task:TASK-001") in rels
    assert ("mentions", "api:POST /api/tax/calculate") in rels and ("mentions", "entity:tax_brackets") in rels
    imp = kg.impact("REQ-001")
    for nid in ("story:US-001", "acceptance:AC-001", "task:TASK-001", "task:TASK-002"):
        assert nid in imp
    assert "story:US-001" in kg.path("TASK-002", "REQ-001")
    assert kg.store.stats("t")["kinds"]["input_doc"] == 1  # tài liệu khách trong DocumentBundle cũng vào graph


def test_projects_are_separate(tmp_path):
    a = KnowledgeGraph(tmp_path / "kg.sqlite", "a")
    b = KnowledgeGraph(tmp_path / "kg.sqlite", "b")
    build.index_artifacts(a.store, "a", "run:1", _artifacts())
    assert "REQ-001" in a.search("REQ-001") and "Không tìm thấy" in b.search("REQ-001")


def test_real_repo_registry(kg):
    build.index_repo(kg.store, "t", ROOT)
    e = kg.explain("skill:analyze-scope")
    assert "--follows_rule--> rule:pm_rules" in e and "<--has_skill-- agent:pm" in e
    assert "--produces--> contract:ScopeAnalysis" in e
    assert "skill:breakdown-tasks" in kg.impact("contract:TaskPlan")
    rows = measure(kg, ROOT, ["git_push chặn nhánh develop"])
    assert rows[0].new_tokens < rows[0].old_tokens


def test_html_and_graphify(kg, tmp_path):
    build.index_artifacts(kg.store, "t", "run:1", _artifacts())
    html = export_html(kg.store, "t", tmp_path / "g.html").read_text(encoding="utf-8")
    assert "vis-network" in html and "task:TASK-002" in html
    gj = tmp_path / "graph.json"
    gj.write_text(json.dumps({"nodes": [{"id": "a", "label": "Auth", "source_file": "auth.py", "source_location": "L10"},
                                        {"id": "b", "label": "Db"}],
                              "links": [{"source": "a", "target": "b", "relation": "uses", "confidence": "INFERRED"}]}))
    assert build.import_graphify(kg.store, "t", gj) == 2
    assert "--uses--> gfy:b" in kg.explain("gfy:a")
