from __future__ import annotations
import pytest
from pda.loader import load_pda_from_dict

def _base(name, states, alphabet, stack_alphabet, start, start_stack, accepts, transitions, mode="final_state"):
    return {
        "name": name, "states": states, "input_alphabet": alphabet,
        "stack_alphabet": stack_alphabet, "start_state": start,
        "start_stack": start_stack, "accept_states": accepts,
        "acceptance_mode": mode, "transitions": transitions,
    }

@pytest.fixture
def pda_anbn():
    # L = {a^n b^n | n >= 0}; khớp test_quick.py hiện có (epsilon được chấp nhận).
    return load_pda_from_dict(_base("anbn", ["q0","q1","q2","q3"], ["a","b"], ["Z","A"], "q0", "Z", ["q0","q3"], [
        {"from":"q0","input":"a","pop":"Z","to":"q1","push":["A","Z"]},
        {"from":"q1","input":"a","pop":"A","to":"q1","push":["A","A"]},
        {"from":"q1","input":"b","pop":"A","to":"q2","push":[]},
        {"from":"q2","input":"b","pop":"A","to":"q2","push":[]},
        {"from":"q2","input":"","pop":"Z","to":"q3","push":["Z"]},
    ]))

@pytest.fixture
def pda_balanced():
    # Dấu ngoặc (), [], {} phải cân bằng và đúng thứ tự lồng nhau.
    symbols = {"(": "P", "[": "B", "{": "C"}
    transitions = []
    for ch, marker in symbols.items():
        transitions.append({"from":"q0","input":ch,"pop":"","to":"q0","push":[marker]})
    for ch, marker in [(")","P"), ("]","B"), ("}","C")]:
        transitions.append({"from":"q0","input":ch,"pop":marker,"to":"q0","push":[]})
    transitions.append({"from":"q0","input":"","pop":"Z","to":"qf","push":[]})
    return load_pda_from_dict(_base("balanced", ["q0","qf"], list("()[]{}"), ["Z","P","B","C"], "q0", "Z", ["qf"], transitions))

@pytest.fixture
def pda_wwr():
    # L = {ww^R | w thuộc {a,b}*}; NPDA đoán điểm giữa bằng epsilon.
    return load_pda_from_dict(_base("wwr", ["q0","q1","q2"], ["a","b"], ["Z","A","B"], "q0", "Z", ["q2"], [
        {"from":"q0","input":"a","pop":"","to":"q0","push":["A"]},
        {"from":"q0","input":"b","pop":"","to":"q0","push":["B"]},
        {"from":"q0","input":"","pop":"","to":"q1","push":[]},
        {"from":"q1","input":"a","pop":"A","to":"q1","push":[]},
        {"from":"q1","input":"b","pop":"B","to":"q1","push":[]},
        {"from":"q1","input":"","pop":"Z","to":"q2","push":["Z"]},
    ]))

@pytest.fixture
def pda_anb2n():
    # L = {a^n b^(2n) | n >= 1}; mỗi a push hai A, mỗi b pop một A.
    return load_pda_from_dict(_base("anb2n", ["q0","q1","qf"], ["a","b"], ["Z","A"], "q0", "Z", ["qf"], [
        {"from":"q0","input":"a","pop":"Z","to":"q0","push":["A","A","Z"]},
        {"from":"q0","input":"a","pop":"A","to":"q0","push":["A","A","A"]},
        {"from":"q0","input":"b","pop":"A","to":"q1","push":[]},
        {"from":"q1","input":"b","pop":"A","to":"q1","push":[]},
        {"from":"q1","input":"","pop":"Z","to":"qf","push":["Z"]},
    ]))

@pytest.fixture
def pda_equal_ab():
    # L = {s in {a,b}* | #a(s) = #b(s)}; stack giữ phần chênh lệch.
    return load_pda_from_dict(_base("equal_ab", ["q0","qf"], ["a","b"], ["Z","A","B"], "q0", "Z", ["qf"], [
        {"from":"q0","input":"a","pop":"B","to":"q0","push":[]},
        {"from":"q0","input":"a","pop":"","to":"q0","push":["A"]},
        {"from":"q0","input":"b","pop":"A","to":"q0","push":[]},
        {"from":"q0","input":"b","pop":"","to":"q0","push":["B"]},
        {"from":"q0","input":"","pop":"Z","to":"qf","push":["Z"]},
    ]))
