from __future__ import annotations
import json
from pathlib import Path
import pytest
from pda.simulator import run
from tests.oracles import is_anbn, is_balanced, is_wwr, is_anb2n, is_equal_ab

ROOT = Path(__file__).parent
LANGUAGES = [
    ("anbn", "pda_anbn", is_anbn),
    ("balanced", "pda_balanced", is_balanced),
    ("wwr", "pda_wwr", is_wwr),
    ("anb2n", "pda_anb2n", is_anb2n),
    ("equal_ab", "pda_equal_ab", is_equal_ab),
]

@pytest.mark.parametrize("name,fixture_name,oracle", LANGUAGES)
def test_json_cases_match_oracle_and_pda(name, fixture_name, oracle, request):
    pda = request.getfixturevalue(fixture_name)
    data = json.loads((ROOT / "cases" / f"{name}.json").read_text(encoding="utf-8"))
    assert len(data["cases"]) >= 10
    for case in data["cases"]:
        word, expected = case["input"], case["expected"]
        assert oracle(word) is expected, f"Oracle và bộ dữ liệu không thống nhất: {name}, {word!r}"
        actual = run(pda, word).accepted
        assert actual is expected, f"{name}: chuỗi {word!r}, mong đợi {expected}, nhận {actual}"

def test_all_five_case_files_exist():
    for name, _, _ in LANGUAGES:
        assert (ROOT / "cases" / f"{name}.json").is_file()
