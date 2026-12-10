"""Sinh sơ đồ trạng thái PDA dạng Graphviz DOT (TV5).

Dùng bởi ui/server.py (/api/diagram); trình duyệt render bằng viz.js nên không cần cài Graphviz.
Bản JS tương ứng: ui/static/app.js:toDotLocal() – sửa thì sửa cả 2 nơi.

Quy ước id cho UI highlight: node "s_<state>", cạnh "e_<from>__<to>".
Các transition cùng cặp (from, to) gộp thành 1 cạnh nhiều dòng nhãn.

Xuất hình cho báo cáo:
    python -m pda.viz examples/anbn.json -o anbn.dot
    python -m pda.viz examples/anbn.json -o anbn.svg   # cần pip install graphviz + Graphviz

Nhận dict PDA JSON (cùng định dạng với pda/loader.py).
"""
from __future__ import annotations

import argparse
import json
from collections import OrderedDict

EPS = "ε"


def _sym(s: str) -> str:
    return s if s else EPS


def transition_label(t: dict) -> str:
    """'a, Z / AZ' – push là list[str] (phần tử đầu là đỉnh stack mới); chấp nhận cả chuỗi."""
    push = "".join(t["push"]) if isinstance(t["push"], (list, tuple)) else t["push"]
    return f"{_sym(t['input'])}, {_sym(t['pop'])} / {_sym(push)}"


def _q(s: str) -> str:
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"') + '"'


def to_dot(pda: dict, active_state: str | None = None,
           active_edge: tuple[str, str] | None = None) -> str:
    """active_state / active_edge: chỉ dùng khi xuất hình tĩnh; trên web UI highlight bằng CSS."""
    accept = set(pda.get("accept_states", []))
    lines = [
        "digraph PDA {",
        '  rankdir=LR; bgcolor="transparent";',
        '  node [shape=circle, fontname="Helvetica", fontsize=13, width=0.6];',
        '  edge [fontname="Helvetica", fontsize=10, arrowsize=0.8];',
        '  __start [id="start", shape=point, width=0.1, label=""];',
    ]
    for s in pda["states"]:
        attrs = [f'id={_q("s_" + s)}']
        if s in accept:
            attrs.append("shape=doublecircle")
        if s == active_state:
            attrs.append('style=filled, fillcolor="#ffd23f"')
        lines.append(f"  {_q(s)} [{', '.join(attrs)}];")
    lines.append(f"  __start -> {_q(pda['start_state'])};")

    groups: "OrderedDict[tuple[str, str], list[str]]" = OrderedDict()
    for t in pda["transitions"]:
        groups.setdefault((t["from"], t["to"]), []).append(transition_label(t))
    for (a, b), labels in groups.items():
        # dòng trống cuối nhãn: đẩy chữ lên khỏi đường nối
        label = "\n".join(labels) + "\n "
        attrs = [f'id={_q(f"e_{a}__{b}")}', f"label={_q(label)}"]
        if active_edge == (a, b):
            attrs.append('color="#ff5c8a", fontcolor="#d6336c", penwidth=2.5')
        lines.append(f"  {_q(a)} -> {_q(b)} [{', '.join(attrs)}];")
    lines.append("}")
    return "\n".join(lines)


def to_svg(pda: dict, **kw) -> str:
    """Chỉ dùng khi xuất hình cho báo cáo."""
    import graphviz
    return graphviz.Source(to_dot(pda, **kw)).pipe(format="svg").decode()


def main() -> None:
    ap = argparse.ArgumentParser(description="Xuất sơ đồ trạng thái PDA")
    ap.add_argument("pda_json")
    ap.add_argument("-o", "--out", help="file .dot hoặc .svg")
    args = ap.parse_args()
    with open(args.pda_json, encoding="utf-8") as f:
        pda = json.load(f)
    out = to_svg(pda) if args.out and args.out.endswith(".svg") else to_dot(pda)
    if args.out:
        with open(args.out, "w", encoding="utf-8") as f:
            f.write(out)
    else:
        print(out)


if __name__ == "__main__":
    main()
