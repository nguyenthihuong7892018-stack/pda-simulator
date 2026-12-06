"""Kiểm thử pda/analysis.py (TV2): kiểm tra DPDA, liệt kê xung đột, trạng thái không tới được."""
import json

from pda.analysis import (
    AnalysisReport,
    analyze_pda,
    find_conflicts,
    find_unreachable_states,
    format_analysis_report,
)
from pda.loader import load_pda_from_dict


def t(frm, inp, pop, to, push):
    return {"from": frm, "input": inp, "pop": pop, "to": to, "push": push}


def make(transitions, states=("q0", "q1", "q2"), stack=("Z", "A", "B")):
    return load_pda_from_dict(
        {
            "name": "test",
            "states": list(states),
            "input_alphabet": ["a", "b"],
            "stack_alphabet": list(stack),
            "start_state": "q0",
            "start_stack": "Z",
            "accept_states": [states[-1]],
            "transitions": transitions,
        }
    )


def test_deterministic_machine_has_no_conflict():
    pda = make(
        [
            t("q0", "a", "Z", "q1", ["A", "Z"]),
            t("q1", "a", "A", "q1", ["A", "A"]),
            t("q1", "b", "A", "q2", []),
            t("q2", "", "Z", "q2", ["Z"]),
        ]
    )
    report = analyze_pda(pda)
    assert isinstance(report, AnalysisReport)
    assert report.is_deterministic is True
    assert report.conflicts == ()
    assert report.unreachable_states == ()


def test_symbol_conflict_same_input_same_pop():
    pda = make([t("q0", "a", "Z", "q1", ["A", "Z"]), t("q0", "a", "Z", "q2", ["Z"])])
    report = analyze_pda(pda)
    assert report.is_deterministic is False
    assert len(report.conflicts) == 1
    assert report.conflicts[0].kind == "symbol_conflict"


def test_symbol_conflict_when_one_pop_is_empty():
    # pop "" khớp mọi đỉnh stack nên đè lên transition pop "Z"
    pda = make([t("q0", "a", "", "q1", ["A"]), t("q0", "a", "Z", "q2", ["Z"])])
    conflicts = find_conflicts(pda)
    assert [c.kind for c in conflicts] == ["symbol_conflict"]


def test_epsilon_conflict_read_vs_epsilon():
    pda = make([t("q0", "a", "Z", "q1", ["A", "Z"]), t("q0", "", "Z", "q2", ["Z"])])
    conflicts = find_conflicts(pda)
    assert [c.kind for c in conflicts] == ["epsilon_conflict"]
    assert "Z" in conflicts[0].detail


def test_epsilon_conflict_with_empty_pop_on_epsilon_side():
    pda = make([t("q0", "a", "Z", "q1", ["A", "Z"]), t("q0", "", "", "q2", [])])
    assert [c.kind for c in find_conflicts(pda)] == ["epsilon_conflict"]


def test_two_epsilon_transitions_are_symbol_conflict():
    pda = make([t("q0", "", "Z", "q1", ["Z"]), t("q0", "", "Z", "q2", ["Z"])])
    assert [c.kind for c in find_conflicts(pda)] == ["symbol_conflict"]


def test_different_pop_symbols_do_not_conflict():
    pda = make([t("q0", "", "Z", "q1", ["Z"]), t("q0", "a", "A", "q2", ["A"])])
    assert find_conflicts(pda) == ()


def test_different_states_do_not_conflict():
    pda = make([t("q0", "a", "Z", "q1", ["Z"]), t("q1", "a", "Z", "q2", ["Z"])])
    assert find_conflicts(pda) == ()


def test_different_input_symbols_do_not_conflict():
    pda = make([t("q0", "a", "", "q1", ["A"]), t("q0", "b", "", "q2", ["B"])])
    assert find_conflicts(pda) == ()


def test_duplicate_transitions_are_not_nondeterminism():
    same = t("q0", "a", "Z", "q1", ["A", "Z"])
    pda = make([same, dict(same)])
    assert analyze_pda(pda).is_deterministic is True


def test_ww_reverse_is_nondeterministic_at_q0():
    pda = make(
        [
            t("q0", "a", "", "q0", ["A"]),
            t("q0", "b", "", "q0", ["B"]),
            t("q0", "", "", "q1", []),
            t("q1", "a", "A", "q1", []),
            t("q1", "b", "B", "q1", []),
            t("q1", "", "Z", "q2", ["Z"]),
        ]
    )
    report = analyze_pda(pda)
    assert report.is_deterministic is False
    assert len(report.conflicts) == 2
    assert all(c.kind == "epsilon_conflict" for c in report.conflicts)
    assert all(c.t1.from_state == "q0" and c.t2.from_state == "q0" for c in report.conflicts)


def test_conflicts_follow_declaration_order():
    pda = make(
        [
            t("q0", "a", "Z", "q1", ["Z"]),
            t("q0", "a", "Z", "q2", ["Z"]),
            t("q0", "a", "Z", "q0", ["Z"]),
        ]
    )
    pairs = [(c.t1.to_state, c.t2.to_state) for c in find_conflicts(pda)]
    assert pairs == [("q1", "q2"), ("q1", "q0"), ("q2", "q0")]


def test_unreachable_states_detected():
    pda = make([t("q0", "a", "Z", "q1", ["Z"])], states=("q0", "q1", "q2"))
    assert find_unreachable_states(pda) == ("q2",)
    assert analyze_pda(pda).unreachable_states == ("q2",)


def test_unreachable_keeps_declared_order_and_follows_chains():
    pda = make(
        [t("q0", "a", "Z", "q1", ["Z"]), t("q2", "a", "Z", "q1", ["Z"])],
        states=("q0", "q1", "q2", "q3"),
    )
    assert find_unreachable_states(pda) == ("q2", "q3")


def test_report_to_dict_is_json_serializable():
    pda = make([t("q0", "a", "Z", "q1", ["Z"]), t("q0", "", "Z", "q1", ["Z"])])
    data = analyze_pda(pda).to_dict()
    assert set(data) == {"is_deterministic", "conflicts", "unreachable_states"}
    assert data["is_deterministic"] is False
    assert data["conflicts"][0]["kind"] == "epsilon_conflict"
    assert data["conflicts"][0]["t1"]["label"]
    json.dumps(data, ensure_ascii=False)


def test_format_report_deterministic_and_not():
    ok = make([t("q0", "a", "Z", "q1", ["Z"])], states=("q0", "q1"))
    text_ok = format_analysis_report(analyze_pda(ok), ok)
    assert "TẤT ĐỊNH (DPDA)" in text_ok and "KHÔNG TẤT ĐỊNH" not in text_ok
    assert "(không có)" in text_ok

    bad = make([t("q0", "a", "Z", "q1", ["Z"]), t("q0", "", "Z", "q1", ["Z"])], states=("q0", "q1", "q2"))
    text_bad = format_analysis_report(analyze_pda(bad))
    assert "KHÔNG TẤT ĐỊNH" in text_bad
    assert "epsilon_conflict" in text_bad
    assert "q2" in text_bad
