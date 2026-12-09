from __future__ import annotations
import pytest
from pda.simulator import Simulator, run, next_configs
from pda.model import Reason, Config

def test_anbn_accepts_and_rejects(pda_anbn):
    assert run(pda_anbn, "").accepted is True
    assert run(pda_anbn, "aabb").accepted is True
    assert run(pda_anbn, "aaabbb").accepted is True
    assert run(pda_anbn, "aab").accepted is False
    assert run(pda_anbn, "aabbb").accepted is False

def test_invalid_symbol_has_specific_reason(pda_anbn):
    result = run(pda_anbn, "abx")
    assert result.accepted is False
    assert result.reason == Reason.REJECTED_INVALID_SYMBOL

def test_stack_push_and_pop_order(pda_anbn):
    sim = Simulator(pda_anbn)
    initial = pda_anbn.initial_config()
    successors = sim.next_configs(initial, "a")
    assert len(successors) == 1
    next_config, _ = successors[0]
    assert next_config.stack == ("A", "Z")  # index 0 là đỉnh stack

def test_npda_explores_branches(pda_wwr):
    result = run(pda_wwr, "abba")
    assert result.accepted is True
    assert len(result.tree) > len(result.path)

def test_step_snapshot_reaches_same_result(pda_wwr):
    sim = Simulator(pda_wwr)
    snapshot = sim.init_step("abba")
    while not snapshot.done:
        snapshot = sim.step(snapshot, "abba")
    assert snapshot.accepted is True

def test_final_state_and_empty_stack_modes(pda_anbn):
    # Cùng một PDA nhưng chọn mode khác nhau phải áp dụng đúng điều kiện.
    final = run(pda_anbn, "aabb", mode="final_state")
    empty = run(pda_anbn, "aabb", mode="empty_stack")
    assert final.accepted is True
    assert empty.accepted is False  # PDA mẫu này giữ Z ở đáy stack.

def test_epsilon_loop_is_pruned(pda_anbn):
    from pda.loader import load_pda_from_dict
    loop = load_pda_from_dict({
        "name":"epsilon-loop", "states":["q0","q1"], "input_alphabet":["a"],
        "stack_alphabet":["Z"], "start_state":"q0", "start_stack":"Z",
        "accept_states":["q1"], "transitions":[
            {"from":"q0","input":"","pop":"Z","to":"q0","push":["Z"]},
            {"from":"q0","input":"a","pop":"Z","to":"q1","push":["Z"]}
        ]
    })
    result = run(loop, "a")
    assert result.accepted is True
    assert any(node.status == "pruned_visited" for node in result.tree)

def test_max_steps_and_max_stack_limits():
    from pda.loader import load_pda_from_dict
    grow = load_pda_from_dict({
        "name":"grow", "states":["q0"], "input_alphabet":["a"],
        "stack_alphabet":["Z","A"], "start_state":"q0", "start_stack":"Z",
        "accept_states":[], "transitions":[
            {"from":"q0","input":"","pop":"","to":"q0","push":["A"]}
        ]
    })
    assert run(grow, "", max_steps=4, max_stack=100).reason == Reason.REJECTED_MAX_STEPS
    assert run(grow, "", max_steps=100, max_stack=3).reason == Reason.REJECTED_MAX_STACK

@pytest.mark.parametrize("kwargs", [{"max_steps":0},{"max_stack":0},{"mode":"bad"}])
def test_invalid_simulator_options_raise(pda_anbn, kwargs):
    with pytest.raises(ValueError):
        Simulator(pda_anbn, **kwargs)

def test_non_string_input_raises(pda_anbn):
    with pytest.raises(TypeError):
        run(pda_anbn, None)
