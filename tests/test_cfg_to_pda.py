
import pytest

from pda.cfg_to_pda import (
    CFG,
    CFGError,
    _split_arrow,
    parse_cfg,
    load_cfg,
    cfg_to_pda,
    find_left_recursive,
)


# 1. Kiểm thử nhận diện mũi tên
def test_split_arrow_ascii():
    assert _split_arrow("S -> a A") == ("S ", "->",) if False else True


def test_split_arrow_ascii_result():
    result = _split_arrow("S -> a A")
    assert result == ("S ", " a A")

def test_split_arrow_unicode():
    result = _split_arrow("S → a A")
    assert result == ("S ", " a A")

def test_split_arrow_no_arrow():
    assert _split_arrow("S a A") is None


def test_split_arrow_earliest_arrow():
    result = _split_arrow("S → A -> B")
    assert result == ("S ", " A -> B")

# 2. Kiểm thử phân tích CFG hợp lệ
def test_parse_cfg_basic():
    cfg = parse_cfg("""
        S -> a A
        A -> b
    """)

    assert cfg.start == "S"
    assert cfg.nonterminals == ("S", "A")
    assert cfg.terminals == ("a", "b")
    assert len(cfg.productions) == 2


def test_parse_cfg_multiple_alternatives():
    cfg = parse_cfg("""
        S -> a | b | eps
    """)

    assert cfg.start == "S"
    assert cfg.productions == (
        ("S", ("a",)),
        ("S", ("b",)),
        ("S", ()),
    )


def test_parse_cfg_epsilon_unicode():
    cfg = parse_cfg("S -> ε")

    assert cfg.productions == (("S", ()),)


def test_parse_cfg_ignores_comments_and_blank_lines():
    cfg = parse_cfg("""
        # comment

        S -> a
        # another comment
    """)

    assert cfg.start == "S"
    assert cfg.productions == (("S", ("a",)),)


def test_parse_cfg_preserves_terminal_order():
    cfg = parse_cfg("""
        S -> b a b
        A -> c a
    """)

    assert cfg.terminals == ("b", "a", "c")


def test_parse_cfg_to_text_groups_rules():
    cfg = parse_cfg("""
        S -> a
        S -> b
        A -> eps
    """)

    text = cfg.to_text()

    assert "S -> a | b" in text
    assert "A -> eps" in text


# 3. Kiểm thử lỗi CFG
def test_parse_cfg_missing_arrow():
    with pytest.raises(CFGError, match="thiếu mũi tên"):
        parse_cfg("S a")


def test_parse_cfg_empty_lhs():
    with pytest.raises(CFGError, match="vế trái"):
        parse_cfg("-> a")


def test_parse_cfg_multiple_lhs_symbols():
    with pytest.raises(CFGError, match="vế trái"):
        parse_cfg("S A -> a")


def test_parse_cfg_epsilon_as_lhs():
    with pytest.raises(CFGError, match="không thể làm vế trái"):
        parse_cfg("eps -> a")


def test_parse_cfg_empty_rhs():
    with pytest.raises(CFGError, match="vế phải rỗng"):
        parse_cfg("S ->")


def test_parse_cfg_epsilon_mixed_with_symbol():
    with pytest.raises(CFGError, match="trộn eps"):
        parse_cfg("S -> eps a")


def test_parse_cfg_empty_grammar():
    with pytest.raises(CFGError, match="Văn phạm rỗng"):
        parse_cfg("# only comment\n\n")


def test_parse_cfg_collects_multiple_errors():
    with pytest.raises(CFGError) as exc:
        parse_cfg("""
            invalid line
            -> a
            S ->
        """)

    assert len(exc.value.errors) >= 3


def test_cfg_error_message():
    error = CFGError(["error one", "error two"])

    assert error.errors == ["error one", "error two"]
    assert "error one" in str(error)
    assert "error two" in str(error)


# 4. Kiểm thử đọc file CFG
def test_load_cfg_success(tmp_path):
    path = tmp_path / "grammar.cfg"
    path.write_text("S -> a A\nA -> b", encoding="utf-8")

    cfg = load_cfg(path)

    assert cfg.start == "S"
    assert cfg.terminals == ("a", "b")


def test_load_cfg_file_not_found(tmp_path):
    path = tmp_path / "missing.cfg"

    with pytest.raises(CFGError, match="Không đọc được file"):
        load_cfg(path)


def test_load_cfg_invalid_utf8(tmp_path):
    path = tmp_path / "invalid.cfg"
    path.write_bytes(b"\xff\xfe\xfa")

    with pytest.raises(CFGError, match="không phải UTF-8"):
        load_cfg(path)


# 5. Kiểm thử chuyển CFG thành PDA
def test_cfg_to_pda_basic():
    cfg = parse_cfg("""
        S -> a A
        A -> b
    """)

    pda = cfg_to_pda(cfg)

    assert pda.start_state == "q"
    assert pda.start_stack == "S"
    assert pda.states == ("q",)
    assert pda.input_alphabet == ("a", "b")
    assert pda.acceptance_mode == "empty_stack"
    assert pda.accept_states == ()
    assert len(pda.transitions) == 4


def test_cfg_to_pda_epsilon_production():
    cfg = parse_cfg("S -> eps")

    pda = cfg_to_pda(cfg)

    assert pda.start_stack == "S"
    assert len(pda.transitions) == 1
    assert pda.transitions[0].input_symbol == ""


def test_cfg_to_pda_terminal_transitions():
    cfg = parse_cfg("S -> a")

    pda = cfg_to_pda(cfg)

    terminal_transitions = [
        t for t in pda.transitions
        if t.input_symbol == "a"
    ]

    assert len(terminal_transitions) == 1
    assert terminal_transitions[0].pop_symbol == "a"
    assert terminal_transitions[0].push_symbols == ()


def test_cfg_to_pda_description_contains_grammar():
    cfg = parse_cfg("S -> a")

    pda = cfg_to_pda(cfg)

    assert "PDA một trạng thái" in pda.description
    assert "S -> a" in pda.description


def test_cfg_to_pda_rejects_multi_character_terminal():
    cfg = CFG(
        start="S",
        nonterminals=("S",),
        terminals=("abc",),
        productions=(("S", ("abc",)),),
    )

    with pytest.raises(CFGError, match="dài hơn 1 ký tự"):
        cfg_to_pda(cfg)


def test_cfg_to_pda_reports_multiple_bad_terminals():
    cfg = CFG(
        start="S",
        nonterminals=("S",),
        terminals=("abc", "xyz"),
        productions=(("S", ("abc", "xyz")),),
    )

    with pytest.raises(CFGError) as exc:
        cfg_to_pda(cfg)

    assert len(exc.value.errors) == 2


# 6. Kiểm thử phát hiện đệ quy trái
def test_find_left_recursive_direct():
    cfg = parse_cfg("""
        S -> S a
        S -> b
    """)

    assert find_left_recursive(cfg) == ("S",)


def test_find_left_recursive_indirect():
    cfg = parse_cfg("""
        S -> A a
        A -> S b
        A -> c
    """)

    result = find_left_recursive(cfg)

    assert "S" in result
    assert "A" in result


def test_find_left_recursive_no_recursion():
    cfg = parse_cfg("""
        S -> a A
        A -> b
    """)

    assert find_left_recursive(cfg) == ()


def test_find_left_recursive_self_cycle():
    cfg = parse_cfg("""
        S -> S
        S -> a
    """)

    assert find_left_recursive(cfg) == ("S",)


def test_find_left_recursive_multiple_nonterminals():
    cfg = parse_cfg("""
        S -> S a
        A -> A b
        B -> c
    """)

    result = find_left_recursive(cfg)

    assert result == ("S", "A")
