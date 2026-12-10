import cli 
import argparse
import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest



@pytest.fixture
def args():
    return argparse.Namespace(
        max_steps=1000,
        max_stack=200,
        check_dpda=None,
        from_cfg=None,
        export=None,
        pda="sample.json",
        input="aabb",
        step=False,
        trace=False,
        tree=False,
        mode=None,
        out=None,
        run=None,
    )


@pytest.fixture
def fake_pda():
    return SimpleNamespace(
        name="Test PDA",
        acceptance_mode="empty_stack",
        states=["q0"],
        transitions=[],
        to_dict=lambda: {},
    )


@pytest.fixture
def fake_result():
    return SimpleNamespace(
        accepted=True,
        reason="ACCEPTED",
        reason_detail="Chuỗi được chấp nhận",
        steps_explored=3,
        max_stack_reached=2,
        input_str="aabb",
        acceptance_mode="empty_stack",
    )


# =========================
# Các hàm hiển thị
# =========================

def test_use_color_without_tty(monkeypatch):
    monkeypatch.setattr(cli.sys.stdout, "isatty", lambda: False)
    assert cli._use_color() is False


def test_use_color_no_color_env(monkeypatch):
    monkeypatch.setattr(cli.sys.stdout, "isatty", lambda: True)
    monkeypatch.setenv("NO_COLOR", "1")
    assert cli._use_color() is False


def test_use_color_enabled(monkeypatch):
    monkeypatch.setattr(cli.sys.stdout, "isatty", lambda: True)
    monkeypatch.delenv("NO_COLOR", raising=False)
    assert cli._use_color() is True


def test_paint_without_color(monkeypatch):
    monkeypatch.setattr(cli, "_use_color", lambda: False)
    assert cli._paint("Hello", "31") == "Hello"


def test_paint_with_color(monkeypatch):
    monkeypatch.setattr(cli, "_use_color", lambda: True)
    assert cli._paint("Hello", "31") == "\033[31mHello\033[0m"


def test_verdict_line_accept(monkeypatch):
    monkeypatch.setattr(cli, "_paint", lambda text, code: text)
    assert cli._verdict_line(True, "OK") == "✔ ACCEPT (OK)"


def test_verdict_line_reject(monkeypatch):
    monkeypatch.setattr(cli, "_paint", lambda text, code: text)
    assert cli._verdict_line(False, "FAIL") == "✘ REJECT (FAIL)"


def test_quote_normal_input():
    assert cli._quote("abc") == '"abc"'


def test_quote_empty_input():
    assert cli._quote("") == '"" (ε)'


def test_print_header(capsys, fake_pda):
    cli._print_header(fake_pda, "aabb", "empty_stack")
    output = capsys.readouterr().out

    assert "Test PDA" in output
    assert '"aabb"' in output
    assert "empty_stack" in output


# =========================
# Parser và kiểm tra tham số
# =========================

def test_build_parser_defaults():
    parser = cli.build_parser()
    parsed = parser.parse_args(["sample.json", "aabb"])

    assert parsed.pda == "sample.json"
    assert parsed.input == "aabb"
    assert parsed.step is False
    assert parsed.trace is False
    assert parsed.mode is None


def test_build_parser_all_options():
    parser = cli.build_parser()
    parsed = parser.parse_args([
        "sample.json", "aabb",
        "--step", "--trace", "--tree",
        "--mode", "final_state",
        "--maxsteps", "50",
        "--max-stack", "20",
        "--export", "trace.csv",
    ])

    assert parsed.step is True
    assert parsed.trace is True
    assert parsed.tree is True
    assert parsed.mode == "final_state"
    assert parsed.max_steps == 50
    assert parsed.max_stack == 20
    assert parsed.export == "trace.csv"


def test_build_parser_max_steps_alias():
    parser = cli.build_parser()
    parsed = parser.parse_args([
        "sample.json", "aabb", "--max-steps", "25"
    ])
    assert parsed.max_steps == 25


def test_validate_args_valid_normal(args):
    parser = cli.build_parser()
    cli._validate_args(args, parser)


def test_validate_args_invalid_max_steps(args):
    args.max_steps = 0
    parser = cli.build_parser()

    with pytest.raises(SystemExit) as exc:
        cli._validate_args(args, parser)

    assert exc.value.code == 2


def test_validate_args_invalid_max_stack(args):
    args.max_stack = -1
    parser = cli.build_parser()

    with pytest.raises(SystemExit):
        cli._validate_args(args, parser)


def test_validate_args_conflicting_modes(args):
    args.check_dpda = "sample.json"
    args.from_cfg = "sample.cfg"
    parser = cli.build_parser()

    with pytest.raises(SystemExit):
        cli._validate_args(args, parser)


def test_validate_args_invalid_export(args):
    args.export = "trace.txt"
    parser = cli.build_parser()

    with pytest.raises(SystemExit):
        cli._validate_args(args, parser)


def test_validate_args_missing_pda(args):
    args.pda = None
    parser = cli.build_parser()

    with pytest.raises(SystemExit):
        cli._validate_args(args, parser)


def test_validate_args_missing_input(args):
    args.input = None
    parser = cli.build_parser()

    with pytest.raises(SystemExit):
        cli._validate_args(args, parser)


def test_validate_args_check_dpda_with_trace(args):
    args.check_dpda = "sample.json"
    args.pda = None
    args.input = None
    args.trace = True
    parser = cli.build_parser()

    with pytest.raises(SystemExit):
        cli._validate_args(args, parser)


def test_validate_args_from_cfg_requires_run(args):
    args.from_cfg = "sample.cfg"
    args.pda = None
    args.input = None
    args.trace = True
    parser = cli.build_parser()

    with pytest.raises(SystemExit):
        cli._validate_args(args, parser)


def test_validate_args_utility_rejects_step(args):
    args.check_dpda = "sample.json"
    args.pda = None
    args.input = None
    args.step = True
    parser = cli.build_parser()

    with pytest.raises(SystemExit):
        cli._validate_args(args, parser)


def test_validate_args_rejects_out_without_utility(args):
    args.out = "out.json"
    parser = cli.build_parser()

    with pytest.raises(SystemExit):
        cli._validate_args(args, parser)


# =========================
# Các hàm chạy và xuất kết quả
# =========================

def test_load_calls_load_pda(monkeypatch, fake_pda):
    monkeypatch.setattr(cli, "load_pda", lambda path: fake_pda)
    assert cli._load("sample.json") is fake_pda


def test_emit_extras_trace(monkeypatch, capsys, fake_result):
    args = argparse.Namespace(
        trace=True, tree=False, export=None
    )
    monkeypatch.setattr(cli, "format_trace_table", lambda result: "TRACE")

    cli._emit_extras(fake_result, args)

    output = capsys.readouterr().out
    assert "Bảng trace" in output
    assert "TRACE" in output


def test_emit_extras_rejected_trace(monkeypatch, capsys, fake_result):
    fake_result.accepted = False
    args = argparse.Namespace(
        trace=True, tree=False, export=None
    )
    monkeypatch.setattr(cli, "format_trace_table", lambda result: "TRACE")

    cli._emit_extras(fake_result, args)

    assert "đường đi sâu nhất" in capsys.readouterr().out


def test_emit_extras_tree(monkeypatch, capsys, fake_result):
    args = argparse.Namespace(
        trace=False, tree=True, export=None
    )
    monkeypatch.setattr(cli, "format_config_tree", lambda result: "TREE")

    cli._emit_extras(fake_result, args)

    output = capsys.readouterr().out
    assert "Cây cấu hình" in output
    assert "TREE" in output
    assert "[ACCEPTED]" in output


def test_emit_extras_export_csv(monkeypatch, tmp_path, capsys, fake_result):
    output_file = tmp_path / "trace.csv"
    args = argparse.Namespace(
        trace=False, tree=False, export=str(output_file)
    )
    called = []
    monkeypatch.setattr(
        cli, "export_trace_csv",
        lambda result, path: called.append((result, path))
    )

    cli._emit_extras(fake_result, args)

    assert len(called) == 1
    assert called[0][0] is fake_result
    assert "Đã xuất trace" in capsys.readouterr().out


def test_emit_extras_export_markdown(monkeypatch, tmp_path, fake_result):
    output_file = tmp_path / "trace.md"
    args = argparse.Namespace(
        trace=False, tree=False, export=str(output_file)
    )
    called = []
    monkeypatch.setattr(
        cli, "export_trace_markdown",
        lambda result, path: called.append(path)
    )

    cli._emit_extras(fake_result, args)

    assert called == [output_file]


def test_print_summary(capsys, fake_pda, fake_result):
    cli._print_summary(fake_pda, fake_result)
    output = capsys.readouterr().out

    assert "Test PDA" in output
    assert "ACCEPT" in output
    assert "Chuỗi được chấp nhận" in output
    assert "3 cấu hình" in output


def test_run_plain(monkeypatch, fake_pda, fake_result):
    class FakeSimulator:
        def __init__(self, *args, **kwargs):
            pass

        def run(self, input_str):
            assert input_str == "aabb"
            return fake_result

    monkeypatch.setattr(cli, "Simulator", FakeSimulator)
    monkeypatch.setattr(cli, "_print_summary", lambda *a: None)
    monkeypatch.setattr(cli, "_emit_extras", lambda *a: None)

    result = cli._run_plain(fake_pda, "aabb", args_fixture())

    assert result == cli.EXIT_OK


def args_fixture():
    return argparse.Namespace(
        mode=None,
        max_steps=1000,
        max_stack=200,
        trace=False,
        tree=False,
        export=None,
    )


# =========================
# Hiển thị frontier
# =========================

def test_show_frontier_empty(capsys):
    snapshot = SimpleNamespace(
        nodes=[],
        frontier_ids=[],
    )

    cli._show_frontier(snapshot, "abc")

    assert "không còn cấu hình" in capsys.readouterr().out


def test_show_frontier_with_node(monkeypatch, capsys):
    config = SimpleNamespace(
        state="q0",
        remaining_input=lambda input_str: input_str,
        stack=("Z",),
    )
    node = SimpleNamespace(
        id=1,
        config=config,
        transition=None,
        status="active",
    )
    snapshot = SimpleNamespace(
        nodes=[node],
        frontier_ids=[1],
    )

    monkeypatch.setattr(
        cli, "format_config",
        lambda state, remaining, stack: "q0, abc, Z"
    )

    cli._show_frontier(snapshot, "abc")

    assert "#1" in capsys.readouterr().out


def test_show_frontier_accepted_node(monkeypatch, capsys):
    config = SimpleNamespace(
        state="q1",
        remaining_input=lambda input_str: "",
        stack=(),
    )
    transition = SimpleNamespace(format_label=lambda: "a, Z / AZ")
    node = SimpleNamespace(
        id=2,
        config=config,
        transition=transition,
        status="accepted",
    )
    snapshot = SimpleNamespace(
        nodes=[node],
        frontier_ids=[2],
    )

    monkeypatch.setattr(
        cli, "format_config",
        lambda *a: "q1, ε, Z"
    )

    cli._show_frontier(snapshot, "")

    output = capsys.readouterr().out
    assert "chấp nhận" in output
    assert "a, Z / AZ" in output


# =========================
# Các lệnh tiện ích
# =========================

def test_cmd_check_dpda(monkeypatch, fake_pda, capsys):
    monkeypatch.setattr(cli, "_load", lambda path: fake_pda)
    monkeypatch.setattr(cli, "analyze_pda", lambda pda: "analysis")
    monkeypatch.setattr(
        cli, "format_analysis_report",
        lambda analysis, pda: "DPDA REPORT"
    )

    result = cli._cmd_check_dpda("sample.json")

    assert result == cli.EXIT_OK
    assert "DPDA REPORT" in capsys.readouterr().out


def test_cmd_from_cfg_without_run(monkeypatch, capsys):
    cfg = SimpleNamespace(
        productions=[1, 2],
        start="S",
        nonterminals=["S"],
        terminals=["a"],
    )
    pda = SimpleNamespace(
        states=["q0"],
        transitions=[],
        acceptance_mode="empty_stack",
    )

    monkeypatch.setattr(cli, "load_cfg", lambda path: cfg)
    monkeypatch.setattr(cli, "cfg_to_pda", lambda cfg: pda)
    monkeypatch.setattr(cli, "find_left_recursive", lambda cfg: [])

    args = argparse.Namespace(
        from_cfg="sample.cfg",
        out=None,
        run=None,
    )

    result = cli._cmd_from_cfg(args)

    output = capsys.readouterr().out
    assert result == cli.EXIT_OK
    assert "Văn phạm" in output
    assert "PDA sinh ra" in output


def test_cmd_from_cfg_left_recursive(monkeypatch, capsys):
    cfg = SimpleNamespace(
        productions=[1],
        start="S",
        nonterminals=["S"],
        terminals=["a"],
    )
    pda = SimpleNamespace(
        states=["q0"],
        transitions=[],
        acceptance_mode="empty_stack",
    )

    monkeypatch.setattr(cli, "load_cfg", lambda path: cfg)
    monkeypatch.setattr(cli, "cfg_to_pda", lambda cfg: pda)
    monkeypatch.setattr(cli, "find_left_recursive", lambda cfg: ["S"])

    args = argparse.Namespace(
        from_cfg="sample.cfg",
        out=None,
        run=None,
    )

    cli._cmd_from_cfg(args)

    assert "Cảnh báo" in capsys.readouterr().out


def test_cmd_from_cfg_export_json(monkeypatch, tmp_path, capsys):
    cfg = SimpleNamespace(
        productions=[1],
        start="S",
        nonterminals=["S"],
        terminals=[],
    )
    pda = SimpleNamespace(
        states=["q0"],
        transitions=[],
        acceptance_mode="empty_stack",
        to_dict=lambda: {"states": ["q0"]},
    )

    monkeypatch.setattr(cli, "load_cfg", lambda path: cfg)
    monkeypatch.setattr(cli, "cfg_to_pda", lambda cfg: pda)
    monkeypatch.setattr(cli, "find_left_recursive", lambda cfg: [])

    output_file = tmp_path / "folder" / "out.json"
    args = argparse.Namespace(
        from_cfg="sample.cfg",
        out=str(output_file),
        run=None,
    )

    result = cli._cmd_from_cfg(args)

    assert result == cli.EXIT_OK
    assert output_file.exists()
    assert json.loads(output_file.read_text(encoding="utf-8")) == {
        "states": ["q0"]
    }


def test_cmd_from_cfg_run(monkeypatch):
    cfg = SimpleNamespace(
        productions=[1],
        start="S",
        nonterminals=["S"],
        terminals=["a"],
    )
    pda = SimpleNamespace(
        states=["q0"],
        transitions=[],
        acceptance_mode="empty_stack",
    )

    monkeypatch.setattr(cli, "load_cfg", lambda path: cfg)
    monkeypatch.setattr(cli, "cfg_to_pda", lambda cfg: pda)
    monkeypatch.setattr(cli, "find_left_recursive", lambda cfg: [])
    monkeypatch.setattr(cli, "_run_plain", lambda *a: 123)

    args = argparse.Namespace(
        from_cfg="sample.cfg",
        out=None,
        run="aaa",
    )

    assert cli._cmd_from_cfg(args) == 123


# =========================
# Kiểm thử main()
# =========================

def test_main_normal_run(monkeypatch, fake_pda):
    monkeypatch.setattr(cli, "_load", lambda path: fake_pda)
    monkeypatch.setattr(cli, "_run_plain", lambda *a: 0)

    assert cli.main(["sample.json", "aabb"]) == 0


def test_main_step_mode(monkeypatch, fake_pda):
    monkeypatch.setattr(cli, "_load", lambda path: fake_pda)
    monkeypatch.setattr(cli, "_run_step_mode", lambda *a: 0)

    assert cli.main(["sample.json", "aabb", "--step"]) == 0


def test_main_check_dpda(monkeypatch):
    monkeypatch.setattr(cli, "_cmd_check_dpda", lambda path: 0)

    assert cli.main(["--check-dpda", "sample.json"]) == 0


def test_main_from_cfg(monkeypatch):
    monkeypatch.setattr(cli, "_cmd_from_cfg", lambda args: 0)

    assert cli.main(["--from-cfg", "sample.cfg"]) == 0


def test_main_validation_error(monkeypatch, capsys):
    def raise_error(path):
        raise cli.PDAValidationError(["Lỗi dữ liệu"])

    monkeypatch.setattr(cli, "_load", raise_error)

    result = cli.main(["sample.json", "aabb"])

    assert result == cli.EXIT_ERROR
    assert "file PDA không hợp lệ" in capsys.readouterr().err


def test_main_cfg_error(monkeypatch, capsys):
    def raise_error(path):
        raise cli.CFGError(["Lỗi văn phạm"])

    monkeypatch.setattr(cli, "load_cfg", raise_error)

    result = cli.main(["--from-cfg", "sample.cfg"])

    assert result == cli.EXIT_ERROR
    assert "văn phạm không hợp lệ" in capsys.readouterr().err


def test_main_file_not_found(monkeypatch, capsys):
    def raise_error(path):
        raise FileNotFoundError(2, "Not found", path)

    monkeypatch.setattr(cli, "_load", raise_error)

    result = cli.main(["missing.json", "a"])

    assert result == cli.EXIT_ERROR
    assert "không tìm thấy file" in capsys.readouterr().err


def test_main_unicode_error(monkeypatch, capsys):
    def raise_error(path):
        raise UnicodeDecodeError(
            "utf-8", b"\xff", 0, 1, "invalid start byte"
        )

    monkeypatch.setattr(cli, "_load", raise_error)

    result = cli.main(["sample.json", "a"])

    assert result == cli.EXIT_ERROR
    assert "UTF-8" in capsys.readouterr().err


def test_main_os_error(monkeypatch, capsys):
    def raise_error(path):
        raise OSError("Disk error")

    monkeypatch.setattr(cli, "_load", raise_error)

    result = cli.main(["sample.json", "a"])

    assert result == cli.EXIT_ERROR
    assert "không thao tác được với file" in capsys.readouterr().err

