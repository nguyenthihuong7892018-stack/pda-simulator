"""Định dạng và xuất trace / cây cấu hình của PDA Simulator.  [TV2]

Chỉ dùng thư viện chuẩn Python. Các hàm nhận ``RunResult`` do Core Engine (TV1) trả về
và không tự mô phỏng lại PDA.

Quy ước hiển thị (theo Hợp đồng dữ liệu v1.0):
  * ε xuất hiện khi chuỗi còn lại hoặc stack rỗng;
  * stack in từ ĐỈNH xuống đáy, cách nhau bằng dấu cách (vd: ``A A Z``).
"""
from __future__ import annotations

import csv
from pathlib import Path
from typing import Iterable

from pda.model import EPSILON_DISPLAY, RunResult, Transition, TreeNode

EPS = EPSILON_DISPLAY
NO_TRANSITION = "—"

TABLE_HEADERS = ("step", "state", "remaining input", "stack", "transition")

# Nhãn hiển thị cho từng trạng thái nút trong cây cấu hình.
STATUS_TAGS = {
    "accepted": "[ACCEPTED]",
    "dead": "[DEAD]",
    "pruned_visited": "[VISITED]",
    "pruned_stack_limit": "[STACK_LIMIT]",
    "pruned_step_limit": "[STEP_LIMIT]",
    "active": "",
}

DEFAULT_TREE_MAX_NODES = 500


# --------------------------------------------------------------------------- #
# Hàm định dạng nhỏ (dùng chung cho bảng, cây, Markdown, CSV)
# --------------------------------------------------------------------------- #
def format_stack(stack: Iterable[str]) -> str:
    """Stack từ đỉnh xuống đáy, cách nhau bằng dấu cách; rỗng -> ε."""
    symbols = list(stack)
    return " ".join(symbols) if symbols else EPS


def format_remaining(remaining: str) -> str:
    """Chuỗi còn lại; rỗng -> ε."""
    return remaining if remaining else EPS


def format_transition(transition: Transition | None) -> str:
    """Nhãn transition (vd ``a, Z → AZ``); bước 0 không có transition."""
    return NO_TRANSITION if transition is None else transition.format_label()


def format_config(state: str, remaining: str, stack: Iterable[str]) -> str:
    """Cấu hình dạng ``(q1, abb, A Z)``."""
    return f"({state}, {format_remaining(remaining)}, {format_stack(stack)})"


def verdict_text(result: RunResult) -> str:
    return "ACCEPT" if result.accepted else "REJECT"


# --------------------------------------------------------------------------- #
# Bảng trace: step | state | remaining input | stack | transition
# --------------------------------------------------------------------------- #
def trace_rows(result: RunResult) -> list[tuple[str, str, str, str, str]]:
    """Các dòng của bảng trace dưới dạng 5 chuỗi (đúng thứ tự cột theo đề)."""
    rows = []
    for ts in result.path:
        rows.append(
            (
                str(ts.step),
                ts.config.state,
                format_remaining(ts.remaining_input),
                format_stack(ts.config.stack),
                format_transition(ts.transition),
            )
        )
    return rows


def format_trace_table(result: RunResult) -> str:
    """Bảng trace căn cột, đúng 5 cột: step | state | remaining input | stack | transition."""
    rows = trace_rows(result)
    widths = [len(h) for h in TABLE_HEADERS]
    for row in rows:
        for i, cell in enumerate(row):
            widths[i] = max(widths[i], len(cell))

    def fmt(cells: tuple[str, ...]) -> str:
        return " | ".join(c.ljust(widths[i]) for i, c in enumerate(cells)).rstrip()

    lines = [fmt(TABLE_HEADERS), "-+-".join("-" * w for w in widths)]
    if rows:
        lines.extend(fmt(r) for r in rows)
    else:
        lines.append("(không có bước nào để hiển thị)")
    return "\n".join(lines)


# --------------------------------------------------------------------------- #
# Cây cấu hình không tất định
# --------------------------------------------------------------------------- #
def _node_text(node: TreeNode, input_str: str) -> str:
    cfg = format_config(
        node.config.state, node.config.remaining_input(input_str), node.config.stack
    )
    text = f"#{node.id} {cfg}"
    if node.transition is not None:
        text += f"  via {node.transition.format_label()}"
    tag = STATUS_TAGS.get(node.status, f"[{node.status.upper()}]")
    if tag:
        text += f"  {tag}"
    return text


def format_config_tree(result: RunResult, max_nodes: int | None = DEFAULT_TREE_MAX_NODES) -> str:
    """Vẽ cây nhánh BFS từ ``result.tree`` bằng ký tự ├── └── │.

    Duyệt bằng vòng lặp (không đệ quy) nên an toàn với cây rất sâu (max_steps lớn).
    Nếu cây có hơn ``max_nodes`` nút thì chỉ in ``max_nodes`` nút đầu (``None`` = in hết).
    """
    nodes = list(result.tree)
    if not nodes:
        return "(cây rỗng — chuỗi bị từ chối trước khi bắt đầu duyệt)"

    by_id = {n.id: n for n in nodes}
    children: dict[int, list[int]] = {}
    roots: list[int] = []
    for n in nodes:
        if n.parent_id is None or n.parent_id not in by_id:
            roots.append(n.id)
        else:
            children.setdefault(n.parent_id, []).append(n.id)

    lines: list[str] = []
    printed = 0
    truncated = False
    # Mỗi phần tử: (id nút, tiền tố cho các dòng con, tiền tố dòng của chính nút)
    work: list[tuple[int, str, str]] = [(r, "", "") for r in reversed(roots)]
    while work:
        if max_nodes is not None and printed >= max_nodes:
            truncated = True
            break
        node_id, child_prefix, own_prefix = work.pop()
        lines.append(own_prefix + _node_text(by_id[node_id], result.input_str))
        printed += 1
        kids = children.get(node_id, [])
        for idx in range(len(kids) - 1, -1, -1):
            last = idx == len(kids) - 1
            work.append(
                (
                    kids[idx],
                    child_prefix + ("    " if last else "│   "),
                    child_prefix + ("└── " if last else "├── "),
                )
            )
    if truncated:
        lines.append(f"... (đã rút gọn: hiển thị {printed}/{len(nodes)} nút của cây)")
    return "\n".join(lines)


# --------------------------------------------------------------------------- #
# Xuất file
# --------------------------------------------------------------------------- #
def _md_cell(text: str) -> str:
    return text.replace("|", "\\|")


def _prepare(path: str | Path) -> Path:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    return p


def export_trace_markdown(result: RunResult, path: str | Path) -> None:
    """Xuất báo cáo trace ra Markdown (tóm tắt + bảng trace + cây cấu hình)."""
    out = [
        "# Trace mô phỏng PDA",
        "",
        f"- **Chuỗi đầu vào:** `{format_remaining(result.input_str)}`",
        f"- **Chế độ chấp nhận:** `{result.acceptance_mode}`",
        f"- **Kết quả:** {verdict_text(result)} (`{result.reason}`)",
        f"- **Giải thích:** {result.reason_detail}",
        f"- **Số cấu hình đã mở rộng:** {result.steps_explored}",
        f"- **Stack cao nhất:** {result.max_stack_reached}",
        "",
        "## Bảng trace" + ("" if result.accepted else " (đường đi sâu nhất)"),
        "",
        "| " + " | ".join(TABLE_HEADERS) + " |",
        "|" + "|".join(["---"] * len(TABLE_HEADERS)) + "|",
    ]
    for row in trace_rows(result):
        out.append("| " + " | ".join(_md_cell(c) for c in row) + " |")
    out += ["", "## Cây cấu hình", "", "```text", format_config_tree(result, max_nodes=None), "```", ""]
    _prepare(path).write_text("\n".join(out), encoding="utf-8")


def export_trace_csv(result: RunResult, path: str | Path) -> None:
    """Xuất bảng trace ra CSV, header: step,state,remaining_input,stack,transition."""
    with _prepare(path).open("w", encoding="utf-8", newline="") as fh:
        writer = csv.writer(fh)
        writer.writerow(["step", "state", "remaining_input", "stack", "transition"])
        for ts in result.path:
            writer.writerow(
                [
                    ts.step,
                    ts.config.state,
                    format_remaining(ts.remaining_input),
                    format_stack(ts.config.stack),
                    "" if ts.transition is None else ts.transition.format_label(),
                ]
            )
