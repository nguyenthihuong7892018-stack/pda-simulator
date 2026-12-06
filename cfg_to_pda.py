"""Chuyển văn phạm phi ngữ cảnh (CFG) sang PDA tương đương.  [TV2]

Chỉ dùng thư viện chuẩn Python.

Cú pháp file ``.cfg`` (chốt chung với TV3):
  * Dòng bắt đầu bằng ``#`` là chú thích; dòng trống bị bỏ qua.
  * Luật: ``LHS -> RHS1 | RHS2 | ...`` (cũng chấp nhận mũi tên ``→``).
  * Các ký hiệu ở vế phải cách nhau bằng khoảng trắng.
  * Ký hiệu rỗng viết ``eps`` hoặc ``ε``.
  * Ký hiệu bắt đầu là LHS của dòng luật đầu tiên.
  * Mọi ký hiệu xuất hiện ở LHS là non-terminal; ký hiệu còn lại (trừ eps/ε) là terminal.

Thuật toán (PDA một trạng thái, chấp nhận bằng stack rỗng — cách xây dựng kinh điển):
  * Trạng thái duy nhất ``q``; ký hiệu khởi tạo trên stack = ký hiệu bắt đầu ``S``.
  * Với mỗi luật ``A -> X1 X2 ... Xk``:  δ(q, ε, A) ∋ (q, X1 X2 ... Xk)
    (X1 nằm ở ĐỈNH stack; luật ``A -> ε`` đẩy mảng rỗng).
  * Với mỗi terminal ``a``:                δ(q, a, a) ∋ (q, ε)   (so khớp & bỏ khỏi stack)
  * ``acceptance_mode = "empty_stack"``: chấp nhận khi đã đọc hết input và stack rỗng.
Cách này mô phỏng suy dẫn trái (leftmost derivation) của văn phạm trên stack.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from .model import PDA, Transition

EPS_TOKENS = ("eps", "ε")
ARROWS = ("->", "→")
STATE_NAME = "q"


class CFGError(ValueError):
    """Lỗi cú pháp / ngữ nghĩa của văn phạm (chứa đủ danh sách lỗi, giống PDAValidationError)."""

    def __init__(self, errors: list[str]):
        self.errors = errors
        super().__init__("; ".join(errors))


@dataclass(frozen=True)
class CFG:
    start: str
    nonterminals: tuple[str, ...]  # theo thứ tự xuất hiện ở LHS
    terminals: tuple[str, ...]  # theo thứ tự xuất hiện lần đầu ở RHS
    productions: tuple[tuple[str, tuple[str, ...]], ...]  # (LHS, RHS); RHS=() nghĩa là ε

    def to_text(self) -> str:
        """Dạng văn bản chuẩn (gộp các luật cùng LHS)."""
        grouped: dict[str, list[str]] = {}
        for lhs, rhs in self.productions:
            grouped.setdefault(lhs, []).append(" ".join(rhs) if rhs else "eps")
        return "\n".join(f"{lhs} -> {' | '.join(alts)}" for lhs, alts in grouped.items())


def _split_arrow(line: str) -> tuple[str, str] | None:
    best = None
    for arrow in ARROWS:
        idx = line.find(arrow)
        if idx != -1 and (best is None or idx < best[0]):
            best = (idx, arrow)
    if best is None:
        return None
    idx, arrow = best
    return line[:idx], line[idx + len(arrow):]


def parse_cfg(text: str) -> CFG:
    """Phân tích nội dung ``.cfg``; gom toàn bộ lỗi (kèm số dòng) vào ``CFGError``."""
    errors: list[str] = []
    productions: list[tuple[str, tuple[str, ...]]] = []
    lhs_order: list[str] = []

    for lineno, raw in enumerate(text.splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        parts = _split_arrow(line)
        if parts is None:
            errors.append(f"Dòng {lineno}: thiếu mũi tên '->' trong luật: {line!r}")
            continue
        lhs = parts[0].strip()
        if not lhs or len(lhs.split()) != 1:
            errors.append(f"Dòng {lineno}: vế trái phải đúng 1 ký hiệu non-terminal, nhận được {lhs!r}")
            continue
        if lhs in EPS_TOKENS:
            errors.append(f"Dòng {lineno}: '{lhs}' là ký hiệu rỗng, không thể làm vế trái")
            continue
        for alt in parts[1].split("|"):
            symbols = alt.split()
            if not symbols:
                errors.append(f"Dòng {lineno}: vế phải rỗng (muốn sinh chuỗi rỗng hãy viết 'eps' hoặc 'ε')")
                continue
            if any(s in EPS_TOKENS for s in symbols):
                if len(symbols) != 1:
                    errors.append(f"Dòng {lineno}: '{alt.strip()}' trộn eps/ε với ký hiệu khác")
                    continue
                symbols = []
            productions.append((lhs, tuple(symbols)))
            if lhs not in lhs_order:
                lhs_order.append(lhs)

    if not errors and not productions:
        errors.append("Văn phạm rỗng: không có luật nào")
    if errors:
        raise CFGError(errors)

    terminals: list[str] = []
    for _, rhs in productions:
        for sym in rhs:
            if sym not in lhs_order and sym not in terminals:
                terminals.append(sym)
    return CFG(
        start=productions[0][0],
        nonterminals=tuple(lhs_order),
        terminals=tuple(terminals),
        productions=tuple(productions),
    )


def load_cfg(path: str | Path) -> CFG:
    try:
        text = Path(path).read_text(encoding="utf-8")
    except OSError as exc:
        raise CFGError([f"Không đọc được file văn phạm: {exc}"]) from exc
    return parse_cfg(text)


def cfg_to_pda(cfg: CFG) -> PDA:
    """CFG -> PDA một trạng thái, ``acceptance_mode="empty_stack"``."""
    bad = [t for t in cfg.terminals if len(t) != 1]
    if bad:
        raise CFGError(
            [
                f"Terminal {t!r} dài hơn 1 ký tự: bảng chữ cái đầu vào của PDA chỉ gồm ký tự đơn "
                f"(hãy tách thành các terminal 1 ký tự)"
                for t in bad
            ]
        )

    transitions: list[Transition] = []
    for lhs, rhs in cfg.productions:
        transitions.append(Transition(STATE_NAME, "", lhs, STATE_NAME, tuple(rhs)))
    for a in cfg.terminals:
        transitions.append(Transition(STATE_NAME, a, a, STATE_NAME, ()))

    return PDA(
        name=f"CFG→PDA (S = {cfg.start})",
        description=(
            "PDA một trạng thái sinh từ CFG, chấp nhận bằng stack rỗng. Luật:\n" + cfg.to_text()
        ),
        states=(STATE_NAME,),
        input_alphabet=tuple(cfg.terminals),
        stack_alphabet=tuple(cfg.nonterminals) + tuple(cfg.terminals),
        start_state=STATE_NAME,
        start_stack=cfg.start,
        accept_states=(),
        acceptance_mode="empty_stack",
        transitions=tuple(transitions),
    )


def find_left_recursive(cfg: CFG) -> tuple[str, ...]:
    """Các non-terminal đệ quy trái (trực tiếp hoặc gián tiếp qua ký hiệu đầu vế phải).

    PDA sinh từ văn phạm đệ quy trái làm stack phình vô hạn khi mô phỏng top-down, nên
    simulator có thể dừng vì ``max_steps`` / ``max_stack`` dù chuỗi thuộc ngôn ngữ.
    (Bỏ qua trường hợp ε-dẫn xuất ở đầu vế phải nên đây là kiểm tra bảo thủ.)
    """
    nts = set(cfg.nonterminals)
    first: dict[str, set[str]] = {nt: set() for nt in cfg.nonterminals}
    for lhs, rhs in cfg.productions:
        if rhs and rhs[0] in nts:
            first[lhs].add(rhs[0])

    result = []
    for nt in cfg.nonterminals:
        seen: set[str] = set()
        stack = list(first[nt])
        while stack:
            cur = stack.pop()
            if cur == nt:
                result.append(nt)
                break
            if cur in seen:
                continue
            seen.add(cur)
            stack.extend(first[cur])
    return tuple(result)
