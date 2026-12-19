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


def test_engine_indexes_every_project_step_by_step(tmp_path):
    """Đưa dự án vào là graph tự dựng: sau mỗi bước của run, state mới được index vào đúng dự án."""
    import yaml

    from src.engine.core import Engine
    from src.kg.sync import KnowledgeSync

    proj = yaml.safe_load((ROOT / "config" / "project.example.yaml").read_text(encoding="utf-8"))
    seen: list[tuple[int, int]] = []

    class Spy(KnowledgeSync):
        def on_step(self, run_id, data):
            project = super().on_step(run_id, data)
            if project:
                st = self.status(project)["kinds"]
                seen.append((st.get("requirement", 0), st.get("task", 0)))
            return project

    root = _repo(tmp_path)
    sync = Spy(tmp_path / "kg.sqlite", repo_dir=root)
    eng = Engine(":memory:", knowledge=sync)
    view = eng.start("project", {"project": proj, "source": {"paths": ["samples/yeu_cau_tinh_thue.docx"]}},
                     runner="fake-happy")
    assert view.state == "done"
    # tuần tự: REQ vào graph trước TASK, và có lúc đã có REQ mà chưa có TASK
    assert seen[0] == (0, 0) and seen[-1][0] >= 1 and seen[-1][1] >= 1
    assert any(r >= 1 and t == 0 for r, t in seen)
    kg = KnowledgeGraph(tmp_path / "kg.sqlite", "tinh-thue-tncn")
    assert "task:TASK-002" in kg.impact("REQ-001")       # artifact của run
    assert "sec:docs/GUIDE.md#L5" in kg.search("quyet dinh kien truc")  # repo đích cũng đã index
    assert sync.env("tinh-thue-tncn")["SQUAD_KG_PROJECT"] == "tinh-thue-tncn"

    eng.spawn_children(view.run_id)                     # run task con (TC, bug...) cũng vào cùng dự án
    assert "test_case" in sync.status("tinh-thue-tncn")["kinds"]
    assert len(sync.store.origins("tinh-thue-tncn", "run:")) == 2
    assert KnowledgeGraph(tmp_path / "kg.sqlite", "khac").search("REQ-001").startswith("Không")


def test_engine_knowledge_off_and_failure_safe(tmp_path):
    from src.engine.core import Engine

    assert Engine(":memory:", knowledge=False).knowledge is None

    from src.kg.sync import KnowledgeSync

    sync = KnowledgeSync(tmp_path / "kg.sqlite")
    sync.store.conn.close()  # DB hỏng: run vẫn phải chạy tiếp
    import yaml

    proj = yaml.safe_load((ROOT / "config" / "project.example.yaml").read_text(encoding="utf-8"))
    eng = Engine(":memory:", knowledge=sync)
    view = eng.start("project", {"project": proj, "source": {"paths": ["samples/yeu_cau_tinh_thue.docx"]}},
                     runner="fake-happy")
    assert view.state == "done"


def test_one_project_defaults(tmp_path, monkeypatch):
    """Một dự án (DECISIONS mục 9): nhãn graph lấy từ ADS_PROJECT_FILE, mỗi repo một file DB graph."""
    from src.engine.core import knowledge_db_for
    from src.kg.query import default_project

    monkeypatch.delenv("SQUAD_KG_PROJECT", raising=False)
    monkeypatch.delenv("ADS_PROJECT_FILE", raising=False)
    assert default_project() == "squad"
    pf = tmp_path / "project.yaml"
    pf.write_text("name: Tinh thue TNCN\nrepo: a/b\nmembers: [{login: an, role: pm}]\n", encoding="utf-8")
    monkeypatch.setenv("ADS_PROJECT_FILE", str(pf))
    assert default_project() == "tinh-thue-tncn"
    monkeypatch.setenv("SQUAD_KG_PROJECT", "x")
    assert default_project() == "x"
    assert knowledge_db_for(".runs/engine.sqlite") == Path(".runs/knowledge.sqlite")
    assert knowledge_db_for("/d/project-3.sqlite") == Path("/d/project-3-knowledge.sqlite")
