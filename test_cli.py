"""Kiểm thử cli.py (TV2): chạy, trace, cây, export, DPDA, CFG, step và các mã lỗi."""
import builtins
import json
import sys

import pytest

import cli

ANBN = {
    "name": "a^n b^n",
    "description": "",
    "states": ["q0", "q1", "q2", "q3"],
    "input_alphabet": ["a", "b"],
    "stack_alphabet": ["Z", "A"],
    "start_state": "q0",
    "start_stack": "Z",
    "accept_states": ["q0", "q3"],
    "acceptance_mode": "final_state",
    "transitions": [
        {"from": "q0", "input": "a", "pop": "Z", "to": "q1", "push": ["A", "Z"]},
        {"from": "q1", "input": "a", "pop": "A", "to": "q1", "push": ["A", "A"]},
        {"from": "q1", "input": "b", "pop": "A", "to": "q2", "push": []},
        {"from": "q2", "input": "b", "pop": "A", "to": "q2", "push": []},
        {"from": "q2", "input": "", "pop": "Z", "to": "q3", "push": ["Z"]},
    ],
}
WWR = {
    "name": "w w^R",
    "states": ["q0", "q1", "q2"],
    "input_alphabet": ["a", "b"],
    "stack_alphabet": ["Z", "A", "B"],
    "start_state": "q0",
    "start_stack": "Z",
    "accept_states": ["q2"],
    "transitions": [
        {"from": "q0", "input": "a", "pop": "", "to": "q0", "push": ["A"]},
        {"from": "q0", "input": "b", "pop": "", "to": "q0", "push": ["B"]},
        {"from": "q0", "input": "", "pop": "", "to": "q1", "push": []},
        {"from": "q1", "input": "a", "pop": "A", "to": "q1", "push": []},
        {"from": "q1", "input": "b", "pop": "B", "to": "q1", "push": []},
        {"from": "q1", "input": "", "pop": "Z", "to": "q2", "push": ["Z"]},
    ],
}
LOOP = {  # ε-vòng tăng stack: không bao giờ nhận
    "name": "loop",
    "states": ["q0"],
    "input_alphabet": ["a"],
    "stack_alphabet": ["Z", "A"],
    "start_state": "q0",
    "start_stack": "Z",
    "accept_states": [],
    "transitions": [{"from": "q0", "input": "", "pop": "", "to": "q0", "push": ["A"]}],
}


@pytest.fixture
def files(tmp_path):
    paths = {}
    for name, data in (("anbn", ANBN), ("wwr", WWR), ("loop", LOOP)):
        p = tmp_path / f"{name}.json"
        p.write_text(json.dumps(data), encoding="utf-8")
        paths[name] = str(p)
    cfg = tmp_path / "anbn.cfg"
    cfg.write_text("# demo\nS -> a S b | eps\n", encoding="utf-8")
    paths["cfg"] = str(cfg)
    paths["dir"] = tmp_path
    return paths


def call(capsys, *argv):
    code = cli.main(list(argv))
    cap = capsys.readouterr()
    return code, cap.out, cap.err


# ------------------------------ chạy thường -------------------------------- #
def test_accept_run(files, capsys):
    code, out, err = call(capsys, files["anbn"], "aabb")
    assert code == 0 and err == ""
    assert "ACCEPT (ACCEPTED_FINAL_STATE)" in out
    assert 'Chuỗi    : "aabb"' in out and "Chế độ   : final_state" in out


def test_reject_still_exit_zero(files, capsys):
    code, out, _ = call(capsys, files["anbn"], "aab")
    assert code == 0
    assert "REJECT (REJECTED_NO_ACCEPTING_PATH)" in out


def test_invalid_symbol_reported(files, capsys):
    code, out, _ = call(capsys, files["anbn"], "abc")
    assert code == 0 and "REJECTED_INVALID_SYMBOL" in out


def test_empty_string_input(files, capsys):
    code, out, _ = call(capsys, files["anbn"], "")
    assert code == 0 and "ACCEPT" in out and "(ε)" in out


def test_trace_flag_prints_five_column_table(files, capsys):
    _, out, _ = call(capsys, files["anbn"], "aabb", "--trace")
    assert "step | state | remaining input | stack | transition" in out
    assert "a, Z → AZ" in out


def test_tree_flag_prints_tree_and_legend(files, capsys):
    _, out, _ = call(capsys, files["wwr"], "abba", "--tree")
    assert "#0 (q0, abba, Z)" in out and "[ACCEPTED]" in out and "Chú thích" in out


def test_mode_override_changes_result(files, capsys):
    _, out, _ = call(capsys, files["anbn"], "aabb", "--mode", "empty_stack")
    assert "REJECT" in out and "Chế độ   : empty_stack" in out


def test_maxsteps_aliases_and_limit_reason(files, capsys):
    for flag in ("--maxsteps", "--max-steps"):
        _, out, _ = call(capsys, files["loop"], "", flag, "5")
        assert "REJECT" in out and "REJECTED_MAX_" in out


def test_max_stack_limit(files, capsys):
    _, out, _ = call(capsys, files["loop"], "", "--max-stack", "3")
    assert "REJECTED_MAX_STACK" in out


def test_export_markdown_and_csv(files, capsys):
    md = files["dir"] / "out" / "t.md"
    csv_ = files["dir"] / "t.csv"
    code, out, _ = call(capsys, files["anbn"], "aabb", "--export", str(md))
    assert code == 0 and md.exists() and "Đã xuất trace" in out
    code, _, _ = call(capsys, files["anbn"], "aabb", "--export", str(csv_))
    assert code == 0 and csv_.read_text(encoding="utf-8").startswith("step,state,remaining_input,stack,transition")


# --------------------------------- lỗi ------------------------------------- #
def test_missing_pda_file_exit_2(files, capsys):
    code, _, err = call(capsys, str(files["dir"] / "nope.json"), "a")
    assert code == 2 and "không hợp lệ" in err


def test_invalid_json_and_invalid_schema_exit_2(files, capsys):
    bad = files["dir"] / "bad.json"
    bad.write_text("{not json", encoding="utf-8")
    assert call(capsys, str(bad), "a")[0] == 2
    bad.write_text('{"name": "x"}', encoding="utf-8")
    code, _, err = call(capsys, str(bad), "a")
    assert code == 2 and "  - " in err


@pytest.mark.parametrize(
    "argv",
    [
        [],  # thiếu tất cả
        ["{anbn}"],  # thiếu input
        ["{anbn}", "a", "--mode", "foo"],
        ["{anbn}", "a", "--export", "x.txt"],
        ["{anbn}", "a", "--maxsteps", "0"],
        ["{anbn}", "a", "--max-stack", "-1"],
        ["{anbn}", "a", "--out", "x.json"],
        ["{anbn}", "a", "--run", "ab"],
        ["--check-dpda", "{anbn}", "--from-cfg", "{cfg}"],
        ["--check-dpda", "{anbn}", "extra", "a"],
        ["--from-cfg", "{cfg}", "--trace"],
        ["--from-cfg", "{cfg}", "--step"],
    ],
)
def test_argument_errors_exit_2(files, capsys, argv):
    argv = [a.format(**{k: v for k, v in files.items() if k != "dir"}) for a in argv]
    with pytest.raises(SystemExit) as exc:
        cli.main(argv)
    assert exc.value.code == 2


def test_broken_pipe_exits_quietly(files, capsys, monkeypatch):
    def boom(*a, **k):
        raise BrokenPipeError
    monkeypatch.setattr(cli, "_run_plain", boom)
    assert cli.main([files["anbn"], "ab"]) == 0


# ------------------------------- --check-dpda ------------------------------ #
def test_check_dpda_on_deterministic(files, capsys):
    code, out, _ = call(capsys, "--check-dpda", files["anbn"])
    assert code == 0 and "TẤT ĐỊNH (DPDA)" in out and "KHÔNG TẤT ĐỊNH" not in out


def test_check_dpda_on_nondeterministic(files, capsys):
    code, out, _ = call(capsys, "--check-dpda", files["wwr"])
    assert code == 0 and "KHÔNG TẤT ĐỊNH" in out and "epsilon_conflict" in out


def test_check_dpda_bad_file(files, capsys):
    assert call(capsys, "--check-dpda", str(files["dir"] / "x.json"))[0] == 2


# --------------------------------- --from-cfg ------------------------------ #
def test_from_cfg_prints_pda_and_writes_json(files, capsys):
    out_file = files["dir"] / "gen" / "pda.json"
    code, out, _ = call(capsys, "--from-cfg", files["cfg"], "--out", str(out_file))
    assert code == 0 and "4 transition" in out and "empty_stack" in out
    data = json.loads(out_file.read_text(encoding="utf-8"))
    assert data["acceptance_mode"] == "empty_stack" and data["start_stack"] == "S"
    # PDA sinh ra phải chạy lại được qua CLI thường
    code, out, _ = call(capsys, str(out_file), "aabb")
    assert code == 0 and "ACCEPT" in out


@pytest.mark.parametrize("s, verdict", [("aabb", "ACCEPT"), ("", "ACCEPT"), ("aab", "REJECT")])
def test_from_cfg_run(files, capsys, s, verdict):
    code, out, _ = call(capsys, "--from-cfg", files["cfg"], "--run", s)
    assert code == 0 and verdict in out


def test_from_cfg_run_with_trace(files, capsys):
    _, out, _ = call(capsys, "--from-cfg", files["cfg"], "--run", "ab", "--trace")
    assert "ε, S → aSb" in out


def test_from_cfg_left_recursion_warning(files, capsys):
    cfg = files["dir"] / "lr.cfg"
    cfg.write_text("E -> E + T | T\nT -> x\n", encoding="utf-8")
    code, out, _ = call(capsys, "--from-cfg", str(cfg))
    assert code == 0 and "đệ quy trái" in out


def test_from_cfg_errors(files, capsys):
    bad = files["dir"] / "bad.cfg"
    bad.write_text("S a b\n", encoding="utf-8")
    code, _, err = call(capsys, "--from-cfg", str(bad))
    assert code == 2 and "văn phạm không hợp lệ" in err
    assert call(capsys, "--from-cfg", str(files["dir"] / "none.cfg"))[0] == 2
    multi = files["dir"] / "multi.cfg"
    multi.write_text("S -> id S | eps\n", encoding="utf-8")
    assert call(capsys, "--from-cfg", str(multi))[0] == 2


# ------------------------------------ --step ------------------------------- #
class FakeTTY:
    def isatty(self):
        return True


def test_step_mode_non_interactive_runs_to_end(files, capsys):
    code, out, _ = call(capsys, files["anbn"], "ab", "--step")
    assert code == 0
    assert "── Bước 0 ──" in out and "── Bước 1 ──" in out
    assert "Cấu hình chấp nhận" in out and "ACCEPT" in out


def test_step_mode_rejects_invalid_symbol(files, capsys):
    code, out, _ = call(capsys, files["anbn"], "abc", "--step")
    assert code == 0 and "REJECT" in out


def test_step_mode_interactive_enter_then_all(files, capsys, monkeypatch):
    monkeypatch.setattr(sys, "stdin", FakeTTY())
    answers = iter(["", "a"])
    monkeypatch.setattr(builtins, "input", lambda prompt="": next(answers))
    code, out, _ = call(capsys, files["anbn"], "aabb", "--step")
    assert code == 0 and "Điều khiển" in out and "ACCEPT" in out


def test_step_mode_interactive_quit(files, capsys, monkeypatch):
    monkeypatch.setattr(sys, "stdin", FakeTTY())
    monkeypatch.setattr(builtins, "input", lambda prompt="": "q")
    code, out, _ = call(capsys, files["anbn"], "aabb", "--step")
    assert code == 0 and "Đã dừng" in out and "ACCEPT" not in out


def test_step_mode_interactive_eof_falls_back_to_auto(files, capsys, monkeypatch):
    monkeypatch.setattr(sys, "stdin", FakeTTY())
    def eof(prompt=""):
        raise EOFError
    monkeypatch.setattr(builtins, "input", eof)
    code, out, _ = call(capsys, files["anbn"], "ab", "--step")
    assert code == 0 and "ACCEPT" in out


def test_step_mode_with_trace_prints_table_after(files, capsys):
    _, out, _ = call(capsys, files["anbn"], "ab", "--step", "--trace")
    assert out.index("Cấu hình chấp nhận") < out.index("Bảng trace")
