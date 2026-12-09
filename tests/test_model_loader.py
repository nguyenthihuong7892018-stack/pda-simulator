from __future__ import annotations
import json
import pytest
from pda.loader import PDAValidationError, load_pda, load_pda_from_dict, load_pda_from_json

def valid_data():
    return {
        "name":"tiny", "states":["q0","qf"], "input_alphabet":["a"],
        "stack_alphabet":["Z"], "start_state":"q0", "start_stack":"Z",
        "accept_states":["qf"], "transitions":[
            {"from":"q0","input":"a","pop":"Z","to":"qf","push":["Z"]}
        ]
    }

def test_load_valid_dict_and_optional_defaults():
    pda = load_pda_from_dict(valid_data())
    assert pda.name == "tiny"
    assert pda.acceptance_mode == "final_state"
    assert pda.description == ""

def test_json_round_trip(tmp_path):
    data = valid_data()
    loaded = load_pda_from_json(json.dumps(data))
    path = tmp_path / "pda.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    assert load_pda(path) == loaded

@pytest.mark.parametrize("bad", [
    "{not-json",
    "[]",
    "null",
])
def test_invalid_json_or_root_raises(bad):
    with pytest.raises(PDAValidationError):
        load_pda_from_json(bad)

def test_missing_required_fields_reports_errors():
    with pytest.raises(PDAValidationError) as exc:
        load_pda_from_dict({"name":"", "states":[], "start_state":"q9"})
    assert len(exc.value.errors) >= 3

def test_invalid_start_state_is_reported():
    data = valid_data()
    data["start_state"] = "q9"
    with pytest.raises(PDAValidationError) as exc:
        load_pda_from_dict(data)
    assert any("start_state" in e for e in exc.value.errors)

def test_invalid_transition_state_is_reported():
    data = valid_data()
    data["transitions"][0]["to"] = "missing"
    with pytest.raises(PDAValidationError) as exc:
        load_pda_from_dict(data)
    assert any("transitions[0].to" in e for e in exc.value.errors)

def test_epsilon_push_must_be_empty_list():
    data = valid_data()
    data["transitions"][0]["push"] = [""]
    with pytest.raises(PDAValidationError):
        load_pda_from_dict(data)

def test_unknown_input_symbol_in_transition_is_rejected():
    data = valid_data()
    data["transitions"][0]["input"] = "b"
    with pytest.raises(PDAValidationError):
        load_pda_from_dict(data)

def test_missing_file_raises(tmp_path):
    with pytest.raises(FileNotFoundError):
        load_pda(tmp_path / "missing.json")
