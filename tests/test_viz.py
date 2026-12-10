
import json
import sys
from types import SimpleNamespace

import pytest

from pda.viz import (
    EPS,
    _sym,
    _q,
    transition_label,
    to_dot,
    to_svg,
    main,
)


@pytest.fixture
def sample_pda():
    return {
        "states": ["q0", "q1", "q2"],
        "start_state": "q0",
        "accept_states": ["q2"],
        "transitions": [
            {
                "from": "q0",
                "to": "q1",
                "input": "a",
                "pop": "Z",
                "push": ["A", "Z"],
            },
            {
                "from": "q0",
                "to": "q1",
                "input": "b",
                "pop": "A",
                "push": "AA",
            },
            {
                "from": "q1",
                "to": "q2",
                "input": "",
                "pop": "A",
                "push": "",
            },
        ],
    }


# =========================
# Test _sym()
# =========================

def test_sym_normal_value():
    assert _sym("a") == "a"


def test_sym_empty_value():
    assert _sym("") == EPS


# =========================
# Test transition_label()
# =========================

def test_transition_label_with_list_push():
    transition = {
        "input": "a",
        "pop": "Z",
        "push": ["A", "Z"],
    }
    assert transition_label(transition) == "a, Z / AZ"


def test_transition_label_with_string_push():
    transition = {
        "input": "b",
        "pop": "A",
        "push": "AA",
    }
    assert transition_label(transition) == "b, A / AA"


def test_transition_label_with_empty_symbols():
    transition = {
        "input": "",
        "pop": "",
        "push": "",
    }
    assert transition_label(transition) == "ε, ε / ε"


def test_transition_label_with_tuple_push():
    transition = {
        "input": "a",
        "pop": "Z",
        "push": ("A", "Z"),
    }
    assert transition_label(transition) == "a, Z / AZ"


# =========================
# Test _q()
# =========================

def test_quote_normal_string():
    assert _q("q0") == '"q0"'


def test_quote_escape_double_quote():
    assert _q('q"0') == '"q\\"0"'


def test_quote_escape_backslash():
    assert _q("q\\0") == '"q\\\\0"'


# =========================
# Test to_dot()
# =========================

def test_to_dot_basic_structure(sample_pda):
    result = to_dot(sample_pda)

    assert "digraph PDA {" in result
    assert "rankdir=LR" in result
    assert '"q0"' in result
    assert '"q1"' in result
    assert '"q2"' in result
    assert "__start -> \"q0\"" in result
    assert result.endswith("}")


def test_to_dot_accept_state_is_double_circle(sample_pda):
    result = to_dot(sample_pda)

    assert '"q2" [id="s_q2", shape=doublecircle];' in result


def test_to_dot_start_node(sample_pda):
    result = to_dot(sample_pda)

    assert '__start [id="start", shape=point' in result


def test_to_dot_groups_transitions(sample_pda):
    result = to_dot(sample_pda)

    # Hai transition q0 -> q1 được gộp thành một cạnh.
    assert result.count('"q0" -> "q1"') == 1
    assert "a, Z / AZ" in result
    assert "b, A / AA" in result


def test_to_dot_epsilon_transition(sample_pda):
    result = to_dot(sample_pda)

    assert "ε, A / ε" in result


def test_to_dot_active_state(sample_pda):
    result = to_dot(sample_pda, active_state="q1")

    assert 'style=filled, fillcolor="#ffd23f"' in result


def test_to_dot_inactive_state(sample_pda):
    result = to_dot(sample_pda, active_state="unknown")

    assert 'style=filled, fillcolor="#ffd23f"' not in result


def test_to_dot_active_edge(sample_pda):
    result = to_dot(
        sample_pda,
        active_edge=("q0", "q1"),
    )

    assert 'color="#ff5c8a"' in result
    assert 'penwidth=2.5' in result


def test_to_dot_inactive_edge(sample_pda):
    result = to_dot(
        sample_pda,
        active_edge=("q2", "q0"),
    )

    assert 'color="#ff5c8a"' not in result


def test_to_dot_without_accept_states():
    pda = {
        "states": ["q0"],
        "start_state": "q0",
        "transitions": [],
    }

    result = to_dot(pda)

    assert "digraph PDA {" in result
    assert "doublecircle" not in result


def test_to_dot_without_transitions():
    pda = {
        "states": ["q0", "q1"],
        "start_state": "q0",
        "accept_states": [],
        "transitions": [],
    }

    result = to_dot(pda)

    assert '"q0" -> "q1"' not in result
    assert "__start -> \"q0\"" in result


# =========================
# Test to_svg()
# =========================

def test_to_svg_uses_graphviz(monkeypatch, sample_pda):
    class FakeSource:
        def __init__(self, source):
            self.source = source

        def pipe(self, format):
            assert format == "svg"
            assert "digraph PDA {" in self.source
            return b"<svg>test</svg>"

    fake_graphviz = SimpleNamespace(Source=FakeSource)
    monkeypatch.setitem(sys.modules, "graphviz", fake_graphviz)

    result = to_svg(sample_pda)

    assert result == "<svg>test</svg>"


# =========================
# Test main()
# =========================

def test_main_export_dot(tmp_path, monkeypatch):
    pda_file = tmp_path / "sample.json"
    output_file = tmp_path / "sample.dot"

    pda = {
        "states": ["q0"],
        "start_state": "q0",
        "accept_states": [],
        "transitions": [],
    }

    pda_file.write_text(
        json.dumps(pda),
        encoding="utf-8",
    )

    monkeypatch.setattr(
        sys,
        "argv",
        ["pda.viz", str(pda_file), "-o", str(output_file)],
    )

    main()

    content = output_file.read_text(encoding="utf-8")
    assert "digraph PDA {" in content


def test_main_print_dot(tmp_path, monkeypatch, capsys):
    pda_file = tmp_path / "sample.json"

    pda = {
        "states": ["q0"],
        "start_state": "q0",
        "accept_states": [],
        "transitions": [],
    }

    pda_file.write_text(
        json.dumps(pda),
        encoding="utf-8",
    )

    monkeypatch.setattr(
        sys,
        "argv",
        ["pda.viz", str(pda_file)],
    )

    main()

    captured = capsys.readouterr()
    assert "digraph PDA {" in captured.out


def test_main_export_svg(tmp_path, monkeypatch):
    pda_file = tmp_path / "sample.json"
    output_file = tmp_path / "sample.svg"

    pda = {
        "states": ["q0"],
        "start_state": "q0",
        "accept_states": [],
        "transitions": [],
    }

    pda_file.write_text(
        json.dumps(pda),
        encoding="utf-8",
    )

    class FakeSource:
        def __init__(self, source):
            self.source = source

        def pipe(self, format):
            assert format == "svg"
            return b"<svg>test</svg>"

    fake_graphviz = SimpleNamespace(Source=FakeSource)
    monkeypatch.setitem(sys.modules, "graphviz", fake_graphviz)

    monkeypatch.setattr(
        sys,
        "argv",
        ["pda.viz", str(pda_file), "-o", str(output_file)],
    )

    main()

    assert output_file.read_text(encoding="utf-8") == "<svg>test</svg>"
