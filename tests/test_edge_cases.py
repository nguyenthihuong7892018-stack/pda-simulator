from __future__ import annotations
import pytest
from pda.loader import load_pda_from_dict
from pda.simulator import run
from pda.model import Reason

def test_empty_input_is_language_specific(pda_anbn, pda_balanced, pda_wwr, pda_anb2n, pda_equal_ab):
    assert run(pda_anbn, "").accepted is True
    assert run(pda_balanced, "").accepted is True
    assert run(pda_wwr, "").accepted is True
    assert run(pda_anb2n, "").accepted is False
    assert run(pda_equal_ab, "").accepted is True

def test_very_long_input_does_not_crash(pda_anbn):
    word = "a" * 100 + "b" * 100
    assert run(pda_anbn, word).accepted is True

def test_stack_underflow_rejects(pda_balanced):
    assert run(pda_balanced, ")").accepted is False
    assert run(pda_balanced, "())").accepted is False

def test_mismatched_brackets_reject(pda_balanced):
    assert run(pda_balanced, "([)]").accepted is False

def test_unknown_character_rejects(pda_anbn):
    result = run(pda_anbn, "abx")
    assert result.accepted is False
    assert result.reason == Reason.REJECTED_INVALID_SYMBOL

def test_max_steps_boundary():
    pda = load_pda_from_dict({
        "name":"long", "states":["q0","q1"], "input_alphabet":["a"],
        "stack_alphabet":["Z"], "start_state":"q0", "start_stack":"Z",
        "accept_states":["q1"], "transitions":[
            {"from":"q0","input":"a","pop":"Z","to":"q1","push":["Z"]}
        ]
    })
    assert run(pda, "a", max_steps=1).accepted is True

def test_acceptance_by_empty_stack():
    pda = load_pda_from_dict({
        "name":"empty-stack", "states":["q0"], "input_alphabet":["a"],
        "stack_alphabet":["Z"], "start_state":"q0", "start_stack":"Z",
        "accept_states":[], "acceptance_mode":"empty_stack", "transitions":[
            {"from":"q0","input":"a","pop":"Z","to":"q0","push":[]}
        ]
    })
    assert run(pda, "a").accepted is True
    assert run(pda, "").accepted is False

def test_epsilon_transition_can_be_used():
    pda = load_pda_from_dict({
        "name":"epsilon", "states":["q0","q1"], "input_alphabet":[],
        "stack_alphabet":["Z"], "start_state":"q0", "start_stack":"Z",
        "accept_states":["q1"], "transitions":[
            {"from":"q0","input":"","pop":"Z","to":"q1","push":["Z"]}
        ]
    })
    assert run(pda, "").accepted is True
