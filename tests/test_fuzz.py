
from __future__ import annotations

from hypothesis import given, settings, strategies as st
from hypothesis import HealthCheck

from pda.simulator import run
from tests.oracles import (
    is_anbn,
    is_balanced,
    is_wwr,
    is_anb2n,
    is_equal_ab,
)


FUZZ_SETTINGS = settings(
    max_examples=1000,
    deadline=None,
    suppress_health_check=[HealthCheck.function_scoped_fixture],
)


@FUZZ_SETTINGS
@given(st.text(alphabet="abx", min_size=0, max_size=12))
def test_fuzz_anbn(pda_anbn, word):
    assert run(pda_anbn, word).accepted == is_anbn(word)


@FUZZ_SETTINGS
@given(st.text(alphabet="()[]{}x", min_size=0, max_size=12))
def test_fuzz_balanced(pda_balanced, word):
    assert run(pda_balanced, word).accepted == is_balanced(word)


@FUZZ_SETTINGS
@given(st.text(alphabet="abx", min_size=0, max_size=12))
def test_fuzz_wwr(pda_wwr, word):
    assert run(pda_wwr, word).accepted == is_wwr(word)


@FUZZ_SETTINGS
@given(st.text(alphabet="abx", min_size=0, max_size=12))
def test_fuzz_anb2n(pda_anb2n, word):
    assert run(pda_anb2n, word).accepted == is_anb2n(word)


@FUZZ_SETTINGS
@given(st.text(alphabet="abx", min_size=0, max_size=12))
def test_fuzz_equal_ab(pda_equal_ab, word):
    assert run(pda_equal_ab, word).accepted == is_equal_ab(word)

