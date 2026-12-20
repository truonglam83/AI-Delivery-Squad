"""Ước tính token và chi phí một lần chạy workflow, trước khi tốn tiền.

- Input: dựng prompt thật của từng bước (system prompt + input mẫu). Nếu đưa tài liệu thật
  (--docs), phần tài liệu dùng bản đọc thật thay cho mẫu, vì đây là phần lớn nhất.
- Đếm bằng API count_tokens (miễn phí, cần key) hoặc ước lượng offline (~3.5 ký tự / token).
- Output: không biết trước; dùng mức giả định theo tầng model (gồm cả phần suy nghĩ), ghi rõ trong bảng.
- Mỗi bước tính một lần; vòng lặp (sửa theo review, bug) nhân thêm theo `--loops`.
"""

from __future__ import annotations

from dataclasses import dataclass

from src.engine.llm import load_model_config, render_inputs
from src.engine.samples import contract, fixtures, sample_output
from src.registry.loader import Registry
from src.registry.prompt import build_prompt

OUTPUT_GUESS = {"reasoning": 6000, "analysis": 6000, "worker": 4000, "verifier": 4000, "light": 1500}


@dataclass
class Row:
    node: str
    agent: str
    skill: str
    model: str
    input_tokens: int
    output_tokens: int
    cost_usd: float
    counted: str  # "api" | "offline"


def _sample_input(reg: Registry, contract_name: str, docs_bundle=None):
    if contract_name == "DocumentBundle" and docs_bundle is not None:
        return docs_bundle
    fx = fixtures()
    if contract_name in fx:
        return contract(contract_name).model_validate(fx[contract_name])
    for sid, sk in reg.skills.items():
        if sk.output.contract == contract_name:
            return sample_output(sid, contract_name)
    return None


def estimate(reg: Registry, wf_id: str, client=None, docs_bundle=None, loops: float = 1.0) -> list[Row]:
    cfg = load_model_config()
    rows = []
    wf = reg.workflows[wf_id]
    seen = set()
    for node in wf.nodes:
        pairs = []
        if node.type == "skill" and reg.skills[node.skill].kind == "llm":
            pairs.append((node.id, node.agent, node.skill, node.bind))
        if node.type == "gate" and node.assist:
            pairs.append((f"{node.id} (A8 soạn review)", node.assist.agent, node.assist.skill, {}))
        for nid, agent_id, skill_id, bind in pairs:
            if (nid, skill_id) in seen:
                continue
            seen.add((nid, skill_id))
            agent, skill = reg.agents[agent_id], reg.skills[skill_id]
            level = skill.model or agent.model
            tier = cfg["tiers"][level]
            inputs = {}
            for i in skill.inputs:
                v = _sample_input(reg, i.contract, docs_bundle)
                if v is not None and (i.required or i.name in bind):
                    inputs[i.name] = v
            system = build_prompt(reg, agent_id, skill_id)
            user = render_inputs(inputs)
            if client is not None:
                n_in = client.messages.count_tokens(model=tier["model"], system=system,
                                                    messages=[{"role": "user", "content": user}]).input_tokens
                how = "api"
            else:
                n_in = int((len(system) + len(user)) / 3.5)
                how = "offline"
            n_out = OUTPUT_GUESS.get(level, 4000)
            p = cfg["prices"][tier["model"]]
            cost = (n_in * p["input"] + n_out * p["output"]) / 1_000_000 * loops
            rows.append(Row(nid, agent.name, skill_id, tier["model"], n_in, n_out, cost, how))
    return rows


def render(rows: list[Row], title: str) -> str:
    out = [f"Ước tính: {title}", f"{'Bước':<34} {'Model':<18} {'Input':>8} {'Output*':>8} {'USD':>7}"]
    for r in rows:
        out.append(f"{r.node:<34} {r.model:<18} {r.input_tokens:>8} {r.output_tokens:>8} {r.cost_usd:>7.3f}")
    total = sum(r.cost_usd for r in rows)
    out.append(f"{'Tổng':<34} {'':<18} {sum(r.input_tokens for r in rows):>8} {sum(r.output_tokens for r in rows):>8} {total:>7.2f}")
    out.append("* Output là mức giả định gồm cả phần suy nghĩ; chi phí thật có thể lệch ±50%. "
               f"Input đếm bằng {'API count_tokens' if rows and rows[0].counted == 'api' else 'ước lượng offline (~3.5 ký tự/token)'}.")
    return "\n".join(out)
