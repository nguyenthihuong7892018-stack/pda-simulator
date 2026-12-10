from __future__ import annotations
import json
import pda.loader as loader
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


# =========================
# ADDITIONAL LOADER TESTS
# =========================

@pytest.mark.parametrize("value", [None, 123, "abc", {}])
def test_load_pda_from_json_rejects_non_string(value):
    with pytest.raises(PDAValidationError):
        load_pda_from_json(value)


@pytest.mark.parametrize("field,value", [
    ("name", 123),
    ("name", ""),
    ("description", 123),
    ("states", "q0"),
    ("states", []),
    ("states", ["q0", 123]),
    ("states", ["q0", "q0"]),
    ("states", ["   "]),
    ("input_alphabet", "a"),
    ("input_alphabet", ["ab"]),
    ("input_alphabet", [""]),
    ("input_alphabet", ["a", "a"]),
    ("stack_alphabet", []),
    ("stack_alphabet", [""]),
    ("stack_alphabet", ["Z", "Z"]),
    ("accept_states", "qf"),
    ("accept_states", [""]),
    ("accept_states", ["qf", "qf"]),
])
def test_invalid_top_level_fields(field, value):
    data = valid_data()
    data[field] = value

    with pytest.raises(PDAValidationError):
        load_pda_from_dict(data)


@pytest.mark.parametrize("field,value", [
    ("start_state", 123),
    ("start_state", ""),
    ("start_stack", ""),
    ("start_stack", 123),
    ("acceptance_mode", "invalid"),
    ("acceptance_mode", 123),
    ("transitions", "invalid"),
])
def test_invalid_other_top_level_fields(field, value):
    data = valid_data()
    data[field] = value

    with pytest.raises(PDAValidationError):
        load_pda_from_dict(data)


def test_start_stack_not_in_stack_alphabet():
    data = valid_data()
    data["start_stack"] = "X"

    with pytest.raises(PDAValidationError):
        load_pda_from_dict(data)


def test_accept_state_not_in_states():
    data = valid_data()
    data["accept_states"] = ["missing"]

    with pytest.raises(PDAValidationError):
        load_pda_from_dict(data)


def test_valid_empty_input_alphabet_and_accept_states():
    data = valid_data()
    data["input_alphabet"] = []
    data["accept_states"] = []
    data["transitions"] = []

    pda = load_pda_from_dict(data)

    assert pda.input_alphabet == ()
    assert pda.accept_states == ()
    assert pda.transitions == ()


def test_valid_empty_push_list():
    data = valid_data()
    data["transitions"][0]["push"] = []

    pda = load_pda_from_dict(data)

    assert pda.transitions[0].push_symbols == ()


def test_valid_epsilon_transition():
    data = valid_data()
    data["transitions"][0]["input"] = ""
    data["transitions"][0]["pop"] = ""

    pda = load_pda_from_dict(data)

    assert len(pda.transitions) == 1


@pytest.mark.parametrize("transition", [
    "not-a-dict",
    {},
    {"from": "q0"},
])
def test_invalid_transition_structure(transition):
    data = valid_data()
    data["transitions"] = [transition]

    with pytest.raises(PDAValidationError):
        load_pda_from_dict(data)


@pytest.mark.parametrize("field,value", [
    ("from", ""),
    ("from", 123),
    ("from", "missing"),
    ("to", ""),
    ("to", 123),
    ("to", "missing"),
    ("input", 123),
    ("input", "epsilon"),
    ("input", "b"),
    ("pop", 123),
    ("pop", "epsilon"),
    ("pop", "X"),
    ("push", "Z"),
    ("push", [123]),
    ("push", [""]),
    ("push", ["X"]),
])
def test_invalid_transition_fields(field, value):
    data = valid_data()
    data["transitions"][0][field] = value

    with pytest.raises(PDAValidationError):
        load_pda_from_dict(data)


def test_transition_multiple_invalid_fields():
    data = valid_data()
    data["transitions"][0].update({
        "from": "missing",
        "to": "missing",
        "input": "epsilon",
        "pop": "epsilon",
        "push": ["", 123, "X"],
    })

    with pytest.raises(PDAValidationError) as exc:
        load_pda_from_dict(data)

    assert len(exc.value.errors) >= 5


def test_invalid_top_level_data_type():
    with pytest.raises(PDAValidationError):
        load_pda_from_dict([])


def test_missing_all_required_fields():
    with pytest.raises(PDAValidationError) as exc:
        load_pda_from_dict({})

    assert len(exc.value.errors) == 8


def test_description_is_preserved():
    data = valid_data()
    data["description"] = "Test PDA"

    pda = load_pda_from_dict(data)

    assert pda.description == "Test PDA"


def test_name_is_stripped():
    data = valid_data()
    data["name"] = "  tiny  "

    pda = load_pda_from_dict(data)

    assert pda.name == "tiny"


def test_valid_acceptance_mode():
    data = valid_data()
    data["acceptance_mode"] = "empty_stack"

    pda = load_pda_from_dict(data)

    assert pda.acceptance_mode == "empty_stack"


def test_invalid_json_syntax_message():
    with pytest.raises(PDAValidationError) as exc:
        load_pda_from_json("{invalid")

    assert "Lỗi cú pháp JSON" in str(exc.value)


def test_load_pda_from_file_with_invalid_json(tmp_path):
    path = tmp_path / "invalid.json"
    path.write_text("{invalid", encoding="utf-8")

    with pytest.raises(PDAValidationError):
        load_pda(path)


def test_load_pda_from_file_with_invalid_schema(tmp_path):
    path = tmp_path / "invalid_schema.json"
    path.write_text(json.dumps({"name": "test"}), encoding="utf-8")

    with pytest.raises(PDAValidationError):
        load_pda(path)
