"""Kiểm thử pda/cfg_to_pda.py (TV2): đọc .cfg, chuyển CFG -> PDA, phát hiện đệ quy trái."""
import pytest

from pda.cfg_to_pda import CFGError, cfg_to_pda, find_left_recursive, load_cfg, parse_cfg
from pda.loader import load_pda_from_dict
from pda.simulator import run

ANBN = "# a^n b^n\nS -> a S b | eps\n"
BALANCED = "S -> ( S ) S | ε\n"
PALINDROME = "S -> a S a | b S b | a | b | eps\n"
EXPR = "E -> T R\nR -> + T R | eps\nT -> F Q\nQ -> * F Q | eps\nF -> ( E ) | x\n"


def accepts(cfg_text, s, **kw):
    return run(cfg_to_pda(parse_cfg(cfg_text)), s, **kw).accepted


# --------------------------------- parse ----------------------------------- #
def test_parse_basic_structure():
    cfg = parse_cfg(ANBN)
    assert cfg.start == "S"
    assert cfg.nonterminals == ("S",)
    assert cfg.terminals == ("a", "b")
    assert cfg.productions == (("S", ("a", "S", "b")), ("S", ()))


def test_parse_ignores_comments_and_blank_lines_and_accepts_unicode():
    cfg = parse_cfg("\n# chú thích\n\nS → a S b | ε\n   \n")
    assert cfg.productions == (("S", ("a", "S", "b")), ("S", ()))


def test_parse_start_symbol_is_first_lhs_and_order_is_kept():
    cfg = parse_cfg("A -> B c\nB -> b\nA -> d")
    assert cfg.start == "A"
    assert cfg.nonterminals == ("A", "B")
    assert cfg.terminals == ("c", "b", "d")
    assert [p[0] for p in cfg.productions] == ["A", "B", "A"]


def test_parse_multichar_nonterminals():
    cfg = parse_cfg("Expr -> Expr2 + Z0 | E'\nExpr2 -> x\nZ0 -> y\nE' -> z")
    assert cfg.nonterminals == ("Expr", "Expr2", "Z0", "E'")
    assert cfg.terminals == ("+", "x", "y", "z")


def test_to_text_groups_alternatives():
    assert parse_cfg(ANBN).to_text() == "S -> a S b | eps"


@pytest.mark.parametrize(
    "text, fragment",
    [
        ("S a b", "thiếu mũi tên"),
        ("S T -> a", "đúng 1 ký hiệu"),
        ("-> a", "đúng 1 ký hiệu"),
        ("S -> a |", "vế phải rỗng"),
        ("S -> a S b |  | c", "vế phải rỗng"),
        ("S -> eps a", "trộn eps"),
        ("eps -> a", "ký hiệu rỗng"),
        ("# chỉ có chú thích\n\n", "Văn phạm rỗng"),
        ("", "Văn phạm rỗng"),
    ],
)
def test_parse_errors(text, fragment):
    with pytest.raises(CFGError) as exc:
        parse_cfg(text)
    assert fragment in str(exc.value)
    assert exc.value.errors


def test_parse_collects_all_errors_with_line_numbers():
    with pytest.raises(CFGError) as exc:
        parse_cfg("S a\nA B -> c\nS -> x")
    assert len(exc.value.errors) == 2
    assert exc.value.errors[0].startswith("Dòng 1")
    assert exc.value.errors[1].startswith("Dòng 2")


def test_load_cfg_from_file_and_missing_file(tmp_path):
    f = tmp_path / "g.cfg"
    f.write_text(ANBN, encoding="utf-8")
    assert load_cfg(f).start == "S"
    with pytest.raises(CFGError):
        load_cfg(tmp_path / "nope.cfg")


# ------------------------------ chuyển CFG -> PDA --------------------------- #
def test_conversion_structure():
    pda = cfg_to_pda(parse_cfg(ANBN))
    assert pda.states == ("q",) and pda.start_state == "q"
    assert pda.start_stack == "S"
    assert pda.accept_states == ()
    assert pda.acceptance_mode == "empty_stack"
    assert pda.input_alphabet == ("a", "b")
    assert pda.stack_alphabet == ("S", "a", "b")
    labels = [t.format_label() for t in pda.transitions]
    assert labels == ["ε, S → aSb", "ε, S → ε", "a, a → ε", "b, b → ε"]
    # luật S -> a S b: a ở ĐỈNH stack (index 0)
    assert pda.transitions[0].push_symbols == ("a", "S", "b")
    assert pda.transitions[1].push_symbols == ()


def test_generated_pda_passes_loader_validation():
    pda = cfg_to_pda(parse_cfg(EXPR))
    reloaded = load_pda_from_dict(pda.to_dict())
    assert reloaded.transitions == pda.transitions
    assert reloaded.acceptance_mode == "empty_stack"


def test_grammar_without_terminals_gives_empty_input_alphabet():
    pda = cfg_to_pda(parse_cfg("S -> eps"))
    assert pda.input_alphabet == ()
    assert run(pda, "").accepted is True


def test_multichar_terminal_is_rejected():
    with pytest.raises(CFGError) as exc:
        cfg_to_pda(parse_cfg("S -> id S | eps"))
    assert "'id'" in str(exc.value)


@pytest.mark.parametrize("s, expected", [("", True), ("ab", True), ("aabb", True), ("aaabbb", True),
                                         ("a", False), ("aab", False), ("ba", False), ("abab", False)])
def test_language_anbn(s, expected):
    assert accepts(ANBN, s) is expected


@pytest.mark.parametrize("s, expected", [("", True), ("()", True), ("(())()", True), ("(()", False),
                                         (")(", False), ("())", False)])
def test_language_balanced_parentheses(s, expected):
    assert accepts(BALANCED, s) is expected


@pytest.mark.parametrize("s, expected", [("", True), ("a", True), ("aa", True), ("aba", True), ("abba", True),
                                         ("ab", False), ("abab", False), ("aab", False)])
def test_language_palindromes_nondeterministic(s, expected):
    assert accepts(PALINDROME, s) is expected


@pytest.mark.parametrize("s, expected", [("x", True), ("x+x*x", True), ("(x+x)*x", True), ("", False),
                                         ("x+", False), ("(x", False), ("xx", False)])
def test_language_arithmetic_expressions(s, expected):
    assert accepts(EXPR, s) is expected


# ------------------------------- đệ quy trái ------------------------------- #
def test_left_recursion_direct_indirect_and_none():
    assert find_left_recursive(parse_cfg("E -> E + T | T\nT -> x")) == ("E",)
    assert find_left_recursive(parse_cfg("A -> B a\nB -> A b | c")) == ("A", "B")
    assert find_left_recursive(parse_cfg(ANBN)) == ()
    assert find_left_recursive(parse_cfg(EXPR)) == ()
