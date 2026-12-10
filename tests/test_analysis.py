
from pda.analysis import (
    _pops_overlap,
    _describe,
    _unique_transitions,
    find_conflicts,
    find_unreachable_states,
    analyze_pda,
    format_analysis_report,
    Conflict,
    AnalysisReport,
)
from pda.model import PDA, Transition


def make_transition(
    state="q0",
    input_symbol="a",
    pop_symbol="Z",
    to_state="q1",
    push_symbols=("A",),
):
    return Transition(
        from_state=state,
        input_symbol=input_symbol,
        pop_symbol=pop_symbol,
        to_state=to_state,
        push_symbols=push_symbols,
    )


def make_pda(states, transitions, start="q0"):
    return PDA(
        name="Test PDA",
        description="PDA dùng để kiểm thử analysis",
        states=tuple(states),
        input_alphabet=("a", "b"),
        stack_alphabet=("Z", "A", "B"),
        start_state=start,
        start_stack="Z",
        accept_states=("qf",),
        acceptance_mode="final_state",
        transitions=tuple(transitions),
    )


# 1. Kiểm tra hai ký hiệu pop có giao nhau hay không
def test_pops_overlap_same_symbol():
    assert _pops_overlap("A", "A") is True


def test_pops_overlap_epsilon():
    assert _pops_overlap("", "A") is True
    assert _pops_overlap("A", "") is True


def test_pops_overlap_different_symbols():
    assert _pops_overlap("A", "B") is False


# 2. Kiểm tra mô tả transition
def test_describe_transition():
    transition = make_transition()
    result = _describe(transition)

    assert "q0" in result
    assert "q1" in result
    assert "a" in result


def test_describe_epsilon_transition():
    transition = make_transition(input_symbol="", pop_symbol="")
    result = _describe(transition)

    assert "ε" in result


# 3. Kiểm tra loại transition trùng lặp
def test_unique_transitions_removes_duplicates():
    t1 = make_transition()
    t2 = make_transition()
    t3 = make_transition(input_symbol="b")

    pda = make_pda(
        ["q0", "q1"],
        [t1, t2, t3],
    )

    result = _unique_transitions(pda)

    assert len(result) == 2
    assert result[0] == t1
    assert result[1] == t3


def test_unique_transitions_preserves_order():
    t1 = make_transition(input_symbol="a")
    t2 = make_transition(input_symbol="b")

    pda = make_pda(["q0", "q1"], [t1, t2])

    result = _unique_transitions(pda)

    assert result == [t1, t2]


# 4. Kiểm tra xung đột transition
def test_find_conflicts_same_input_and_pop():
    t1 = make_transition(to_state="q1")
    t2 = make_transition(to_state="q2")

    pda = make_pda(["q0", "q1", "q2"], [t1, t2])

    conflicts = find_conflicts(pda)

    assert len(conflicts) == 1
    assert conflicts[0].kind == "symbol_conflict"


def test_find_conflicts_epsilon_and_symbol():
    t1 = make_transition(input_symbol="")
    t2 = make_transition(input_symbol="a")

    pda = make_pda(["q0", "q1"], [t1, t2])

    conflicts = find_conflicts(pda)

    assert len(conflicts) == 1
    assert conflicts[0].kind == "epsilon_conflict"


def test_find_conflicts_different_pop_symbols():
    t1 = make_transition(pop_symbol="A")
    t2 = make_transition(pop_symbol="B")

    pda = make_pda(["q0", "q1", "q2"], [t1, t2])

    assert find_conflicts(pda) == ()


def test_find_conflicts_no_conflict_different_input():
    t1 = make_transition(input_symbol="a")
    t2 = make_transition(input_symbol="b")

    pda = make_pda(["q0", "q1"], [t1, t2])

    assert find_conflicts(pda) == ()


def test_find_conflicts_ignores_exact_duplicates():
    t1 = make_transition()
    t2 = make_transition()

    pda = make_pda(["q0", "q1"], [t1, t2])

    assert find_conflicts(pda) == ()


def test_find_conflicts_keeps_declaration_order():
    t1 = make_transition(to_state="q1")
    t2 = make_transition(to_state="q2")
    t3 = make_transition(to_state="q3")

    pda = make_pda(
        ["q0", "q1", "q2", "q3"],
        [t1, t2, t3],
    )

    conflicts = find_conflicts(pda)

    assert len(conflicts) == 3
    assert conflicts[0].t1 == t1
    assert conflicts[0].t2 == t2


# 5. Kiểm tra trạng thái không thể đi tới
def test_find_unreachable_states():
    transitions = [
        make_transition(state="q0", to_state="q1"),
        make_transition(state="q1", to_state="q2"),
    ]

    pda = make_pda(
        ["q0", "q1", "q2", "q3", "q4"],
        transitions,
    )

    assert find_unreachable_states(pda) == ("q3", "q4")


def test_find_unreachable_states_all_reachable():
    transitions = [
        make_transition(state="q0", to_state="q1"),
        make_transition(state="q1", to_state="q2"),
    ]

    pda = make_pda(["q0", "q1", "q2"], transitions)

    assert find_unreachable_states(pda) == ()


def test_find_unreachable_states_cycle():
    transitions = [
        make_transition(state="q0", to_state="q1"),
        make_transition(state="q1", to_state="q2"),
        make_transition(state="q2", to_state="q0"),
    ]

    pda = make_pda(["q0", "q1", "q2", "q3"], transitions)

    assert find_unreachable_states(pda) == ("q3",)


# 6. Kiểm tra phân tích PDA tổng hợp
def test_analyze_pda_deterministic():
    transitions = [
        make_transition(input_symbol="a"),
        make_transition(input_symbol="b"),
    ]

    pda = make_pda(["q0", "q1"], transitions)

    report = analyze_pda(pda)

    assert report.is_deterministic is True
    assert report.conflicts == ()


def test_analyze_pda_non_deterministic():
    transitions = [
        make_transition(to_state="q1"),
        make_transition(to_state="q2"),
    ]

    pda = make_pda(["q0", "q1", "q2"], transitions)

    report = analyze_pda(pda)

    assert report.is_deterministic is False
    assert len(report.conflicts) == 1


# 7. Kiểm tra chuyển báo cáo thành dictionary
def test_conflict_to_dict():
    t1 = make_transition(to_state="q1")
    t2 = make_transition(to_state="q2")

    conflict = Conflict(
        kind="symbol_conflict",
        t1=t1,
        t2=t2,
        detail="Test conflict",
    )

    result = conflict.to_dict()

    assert result["kind"] == "symbol_conflict"
    assert result["detail"] == "Test conflict"
    assert "t1" in result
    assert "t2" in result


def test_analysis_report_to_dict():
    report = AnalysisReport(
        is_deterministic=True,
        conflicts=(),
        unreachable_states=("q3",),
    )

    result = report.to_dict()

    assert result["is_deterministic"] is True
    assert result["conflicts"] == []
    assert result["unreachable_states"] == ["q3"]


# 8. Kiểm tra xuất báo cáo dạng văn bản
def test_format_deterministic_report():
    pda = make_pda(["q0", "q1"], [make_transition()])

    report = AnalysisReport(
        is_deterministic=True,
        conflicts=(),
        unreachable_states=(),
    )

    result = format_analysis_report(report, pda)

    assert "PDA: Test PDA" in result
    assert "TẤT ĐỊNH" in result
    assert "không có" in result


def test_format_non_deterministic_report():
    t1 = make_transition(to_state="q1")
    t2 = make_transition(to_state="q2")

    conflict = Conflict(
        kind="symbol_conflict",
        t1=t1,
        t2=t2,
        detail="Có xung đột",
    )

    report = AnalysisReport(
        is_deterministic=False,
        conflicts=(conflict,),
        unreachable_states=("q3",),
    )

    result = format_analysis_report(report)

    assert "KHÔNG TẤT ĐỊNH" in result
    assert "xung đột đọc ký tự" in result
    assert "q3" in result
    assert "Có xung đột" in result


def test_format_report_without_pda():
    report = AnalysisReport(
        is_deterministic=True,
        conflicts=(),
        unreachable_states=("q4",),
    )

    result = format_analysis_report(report)

    assert "PDA:" not in result
    assert "q4" in result
