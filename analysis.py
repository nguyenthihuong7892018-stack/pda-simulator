"""Phân tích tĩnh PDA: kiểm tra tính tất định (DPDA) và trạng thái không tới được.  [TV2]

Chỉ dùng thư viện chuẩn Python.

Điều kiện xung đột (theo Hợp đồng dữ liệu v1.0, mục 5.1) giữa 2 transition khác nhau
t1, t2 xuất phát từ CÙNG một trạng thái và có ký hiệu pop "chồng lấn"
(pop bằng nhau, hoặc một trong hai là "" — không pop nên khớp mọi đỉnh stack):

  * ``symbol_conflict``  : cùng ký hiệu input (kể cả cùng là ε)  -> máy có ≥ 2 lựa chọn cho
                           cùng một (state, input, đỉnh stack).
  * ``epsilon_conflict`` : một transition đọc ký tự (input != "") còn transition kia là ε
                           (input == "") -> máy có thể chọn "đọc" hoặc "không đọc".

PDA không có conflict nào thì là DPDA (không tất định ⇔ có ít nhất một conflict).
"""
from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from typing import Literal

from .model import PDA, Transition

EPS = "ε"


@dataclass(frozen=True)
class Conflict:
    kind: Literal["symbol_conflict", "epsilon_conflict"]
    t1: Transition
    t2: Transition
    detail: str

    def to_dict(self) -> dict:
        return {
            "kind": self.kind,
            "t1": {**self.t1.to_dict(), "label": self.t1.format_label()},
            "t2": {**self.t2.to_dict(), "label": self.t2.format_label()},
            "detail": self.detail,
        }


@dataclass(frozen=True)
class AnalysisReport:
    is_deterministic: bool
    conflicts: tuple[Conflict, ...]
    unreachable_states: tuple[str, ...]

    def to_dict(self) -> dict:
        return {
            "is_deterministic": self.is_deterministic,
            "conflicts": [c.to_dict() for c in self.conflicts],
            "unreachable_states": list(self.unreachable_states),
        }


def _pops_overlap(p1: str, p2: str) -> bool:
    """Hai transition có thể cùng áp dụng cho một đỉnh stack?"""
    return p1 == p2 or p1 == "" or p2 == ""


def _describe(t: Transition) -> str:
    return f"δ({t.from_state}, {t.input_symbol or EPS}, {t.pop_symbol or EPS}) → ({t.to_state}, {t.format_label().split('→')[1].strip()})"


def _unique_transitions(pda: PDA) -> list[Transition]:
    """Bỏ transition trùng y hệt (lặp lại không tạo thêm lựa chọn), giữ thứ tự khai báo."""
    seen: set[Transition] = set()
    out: list[Transition] = []
    for t in pda.transitions:
        if t not in seen:
            seen.add(t)
            out.append(t)
    return out


def find_conflicts(pda: PDA) -> tuple[Conflict, ...]:
    """Liệt kê mọi cặp transition xung đột, theo thứ tự khai báo (kết quả tái lập được)."""
    transitions = _unique_transitions(pda)
    by_state: dict[str, list[Transition]] = {}
    for t in transitions:
        by_state.setdefault(t.from_state, []).append(t)

    conflicts: list[Conflict] = []
    for state, group in by_state.items():
        for i in range(len(group)):
            for j in range(i + 1, len(group)):
                t1, t2 = group[i], group[j]
                if not _pops_overlap(t1.pop_symbol, t2.pop_symbol):
                    continue
                if t1.input_symbol == t2.input_symbol:
                    sym = t1.input_symbol or EPS
                    detail = (
                        f"Tại trạng thái {state}: hai transition cùng đọc '{sym}' và cùng khớp "
                        f"đỉnh stack ({_describe(t1)} và {_describe(t2)}) nên máy có ≥ 2 lựa chọn."
                    )
                    conflicts.append(Conflict("symbol_conflict", t1, t2, detail))
                elif (t1.input_symbol == "") != (t2.input_symbol == ""):
                    eps_t, read_t = (t1, t2) if t1.input_symbol == "" else (t2, t1)
                    detail = (
                        f"Tại trạng thái {state}: máy có thể đọc '{read_t.input_symbol}' "
                        f"({_describe(read_t)}) hoặc không đọc gì ({_describe(eps_t)}) "
                        f"với cùng đỉnh stack."
                    )
                    conflicts.append(Conflict("epsilon_conflict", t1, t2, detail))
    return tuple(conflicts)


def find_unreachable_states(pda: PDA) -> tuple[str, ...]:
    """Trạng thái không thể tới từ ``start_state`` qua đồ thị transition (BFS).

    Lưu ý: chỉ xét đồ thị trạng thái, không xét điều kiện stack, nên đây là kiểm tra
    "không tới được chắc chắn" (an toàn, không báo nhầm).
    """
    graph: dict[str, list[str]] = {}
    for t in pda.transitions:
        graph.setdefault(t.from_state, []).append(t.to_state)
    seen = {pda.start_state}
    queue = deque([pda.start_state])
    while queue:
        cur = queue.popleft()
        for nxt in graph.get(cur, ()):
            if nxt not in seen:
                seen.add(nxt)
                queue.append(nxt)
    return tuple(s for s in pda.states if s not in seen)


def analyze_pda(pda: PDA) -> AnalysisReport:
    conflicts = find_conflicts(pda)
    return AnalysisReport(
        is_deterministic=not conflicts,
        conflicts=conflicts,
        unreachable_states=find_unreachable_states(pda),
    )


def format_analysis_report(report: AnalysisReport, pda: PDA | None = None) -> str:
    """Báo cáo dạng văn bản cho CLI."""
    lines = []
    if pda is not None:
        lines.append(f"PDA: {pda.name}")
    if report.is_deterministic:
        lines.append("Kết luận: TẤT ĐỊNH (DPDA) — không có cặp transition xung đột.")
    else:
        lines.append(
            f"Kết luận: KHÔNG TẤT ĐỊNH (NPDA) — phát hiện {len(report.conflicts)} cặp xung đột:"
        )
        for idx, c in enumerate(report.conflicts, 1):
            name = "xung đột đọc ký tự" if c.kind == "symbol_conflict" else "xung đột ε"
            lines.append(f"  {idx}. [{c.kind}] {name}")
            lines.append(f"       t1: {c.t1.from_state} --{c.t1.format_label()}--> {c.t1.to_state}")
            lines.append(f"       t2: {c.t2.from_state} --{c.t2.format_label()}--> {c.t2.to_state}")
            lines.append(f"       {c.detail}")
    if report.unreachable_states:
        lines.append("Trạng thái không tới được: " + ", ".join(report.unreachable_states))
    else:
        lines.append("Trạng thái không tới được: (không có)")
    return "\n".join(lines)
