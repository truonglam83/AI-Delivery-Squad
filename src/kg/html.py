"""Xuất graph thành một file HTML tự chứa: kéo thả, lọc theo loại node, tìm kiếm, bấm node xem chi tiết.

Dùng vis-network từ CDN (unpkg), dữ liệu nhúng thẳng vào file nên mở được bằng trình duyệt, không cần server.
"""

from __future__ import annotations

import json
from pathlib import Path

from src.kg.store import KnowledgeStore

# Section và symbol rất nhiều, mặc định ẩn để nhìn ra khung chính; bật lại bằng checkbox
HIDDEN_BY_DEFAULT = {"section", "function", "class", "step"}

PALETTE = ["#2a6fdb", "#e07b39", "#3a9d5d", "#c2453d", "#7d57c1", "#8c6d46", "#d36aa6", "#6b7280",
           "#b5a300", "#1aa3b8", "#5b8c2a", "#a33b70", "#3d5a99", "#c98a1a", "#4c9f8a", "#9b4dca"]

TEMPLATE = """<!DOCTYPE html>
<html lang="vi"><head><meta charset="utf-8"><title>Knowledge graph: __PROJECT__</title>
<script src="https://unpkg.com/vis-network@9.1.9/standalone/umd/vis-network.min.js"></script>
<style>
 body{margin:0;font:14px system-ui,sans-serif;display:flex;height:100vh;color:#1f2328}
 #side{width:320px;padding:12px;overflow:auto;border-right:1px solid #ddd;box-sizing:border-box}
 #net{flex:1} h1{font-size:16px;margin:0 0 8px} input[type=search]{width:100%;padding:6px;box-sizing:border-box}
 .k{display:flex;align-items:center;gap:6px;margin:2px 0} .dot{width:10px;height:10px;border-radius:50%}
 #info{margin-top:12px;white-space:pre-wrap;font-size:13px} #info code{background:#f3f4f6;padding:1px 3px}
 .muted{color:#6b7280;font-size:12px}
</style></head><body>
<div id="side"><h1>__PROJECT__</h1><div class="muted">__STATS__</div>
<p><input type="search" id="q" placeholder="Tìm node (Enter)"></p><div id="kinds"></div><div id="info">Bấm vào một node để xem chi tiết.</div></div>
<div id="net"></div>
<script>
const DATA = __DATA__;
const COLORS = __COLORS__;
const hidden = new Set(__HIDDEN__);
const nodes = new vis.DataSet(DATA.nodes.map(n => ({id:n.id, label:n.name.slice(0,40), group:n.kind,
  color:COLORS[n.kind], title:n.kind+': '+n.name, hidden:hidden.has(n.kind), shape:'dot', size:8+Math.min(20, n.deg)})));
const edges = new vis.DataSet(DATA.edges.map((e,i) => ({id:i, from:e.src, to:e.dst, label:e.rel, arrows:'to',
  dashes:e.confidence==='INFERRED', font:{size:9, color:'#888'}, color:{color:'#c7c7c7'}})));
const net = new vis.Network(document.getElementById('net'), {nodes, edges},
  {physics:{solver:'forceAtlas2Based', stabilization:{iterations:200}}, interaction:{hover:true}});
const byId = Object.fromEntries(DATA.nodes.map(n => [n.id, n]));
const kinds = document.getElementById('kinds');
Object.entries(DATA.kinds).forEach(([k, c]) => {
  const row = document.createElement('label'); row.className = 'k';
  row.innerHTML = `<input type="checkbox" ${hidden.has(k)?'':'checked'}><span class="dot" style="background:${COLORS[k]}"></span>${k} (${c})`;
  row.querySelector('input').onchange = ev => nodes.update(DATA.nodes.filter(n => n.kind===k).map(n => ({id:n.id, hidden:!ev.target.checked})));
  kinds.appendChild(row);
});
const esc = s => String(s).replace(/[&<>]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;'}[c]));
function show(id) {
  const n = byId[id]; if (!n) return;
  const out = DATA.edges.filter(e => e.src===id).map(e => `→ ${e.rel} <code>${esc(e.dst)}</code>`);
  const inc = DATA.edges.filter(e => e.dst===id).map(e => `← ${e.rel} <code>${esc(e.src)}</code>`);
  document.getElementById('info').innerHTML = `<b>${esc(n.name)}</b>\\n<span class="muted">${esc(n.id)} · ${esc(n.where)}</span>\\n\\n${esc(n.summary)}\\n\\n${out.concat(inc).join('\\n')}`;
}
net.on('click', p => p.nodes.length && show(p.nodes[0]));
document.getElementById('q').onkeydown = ev => {
  if (ev.key !== 'Enter') return;
  const q = ev.target.value.toLowerCase();
  const hit = DATA.nodes.find(n => n.name.toLowerCase().includes(q) || n.id.toLowerCase().includes(q));
  if (hit) { nodes.update({id:hit.id, hidden:false}); net.selectNodes([hit.id]); net.focus(hit.id, {scale:1.2, animation:true}); show(hit.id); }
};
</script></body></html>
"""


def export_html(store: KnowledgeStore, project: str, out: Path | str, kinds: set[str] | None = None) -> Path:
    nodes, edges = store.all(project, kinds)
    deg: dict[str, int] = {}
    for e in edges:
        deg[e.src] = deg.get(e.src, 0) + 1
        deg[e.dst] = deg.get(e.dst, 0) + 1
    kind_count: dict[str, int] = {}
    for n in nodes:
        kind_count[n.kind] = kind_count.get(n.kind, 0) + 1
    kind_count = dict(sorted(kind_count.items(), key=lambda kv: -kv[1]))
    colors = {k: PALETTE[i % len(PALETTE)] for i, k in enumerate(kind_count)}
    data = {
        "nodes": [{"id": n.id, "kind": n.kind, "name": n.name, "summary": n.summary[:300], "where": n.where,
                   "deg": deg.get(n.id, 0)} for n in nodes],
        "edges": [{"src": e.src, "dst": e.dst, "rel": e.rel, "confidence": e.confidence} for e in edges],
        "kinds": kind_count,
    }
    html = (TEMPLATE.replace("__PROJECT__", project)
            .replace("__STATS__", f"{len(nodes)} node · {len(edges)} cạnh")
            .replace("__COLORS__", json.dumps(colors))
            .replace("__HIDDEN__", json.dumps(sorted(HIDDEN_BY_DEFAULT & set(kind_count))))
            .replace("__DATA__", json.dumps(data, ensure_ascii=False).replace("</", "<\\/")))
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(html, encoding="utf-8")
    return out
