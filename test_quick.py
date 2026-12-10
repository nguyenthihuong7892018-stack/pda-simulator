#!/usr/bin/env python3
"""Kiểm tra nhanh kết nối & hoạt động giữa tất cả các module hiện có (TV1 + TV2).

Chạy từ thư mục gốc pda-simulator/:
    python3 test_quick.py
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import pda
from pda.analysis import analyze_pda, format_analysis_report
from pda.cfg_to_pda import CFGError, cfg_to_pda, find_left_recursive, parse_cfg
from pda.loader import PDAValidationError, load_pda, load_pda_from_dict, load_pda_from_json
from pda.model import PDA, Reason, StepSnapshot
from pda.simulator import Simulator, next_configs, run, step
from pda.trace import (
    export_trace_csv,
    export_trace_markdown,
    format_config_tree,
    format_trace_table,
)

ANBN_DICT = {
    "name": "a^n b^n",
    "description": "Accepts a^n b^n (n >= 0)",
    "states": ["q0", "q1", "q2", "q3", "q_dead"],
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

WWR_DICT = {
    "name": "w w^R",
    "description": "NPDA for even-length palindromes over {a, b}",
    "states": ["q0", "q1", "q2"],
    "input_alphabet": ["a", "b"],
    "stack_alphabet": ["Z", "A", "B"],
    "start_state": "q0",
    "start_stack": "Z",
    "accept_states": ["q2"],
    "acceptance_mode": "final_state",
    "transitions": [
        {"from": "q0", "input": "a", "pop": "", "to": "q0", "push": ["A"]},
        {"from": "q0", "input": "b", "pop": "", "to": "q0", "push": ["B"]},
        {"from": "q0", "input": "", "pop": "", "to": "q1", "push": []},
        {"from": "q1", "input": "a", "pop": "A", "to": "q1", "push": []},
        {"from": "q1", "input": "b", "pop": "B", "to": "q1", "push": []},
        {"from": "q1", "input": "", "pop": "Z", "to": "q2", "push": ["Z"]},
    ],
}


def check_core_model_loader() -> None:
    # 1. Package exports
    for name in ("PDA", "Simulator", "load_pda", "run", "step", "next_configs"):
        assert hasattr(pda, name), f"pda.__init__ thiếu export {name}"

    # 2. Load + round-trip JSON
    anbn = load_pda_from_dict(ANBN_DICT)
    reloaded = load_pda_from_json(json.dumps(anbn.to_dict()))
    assert reloaded == anbn, "Round-trip to_dict -> load_pda_from_json không khớp"

    # 3. Validation gom đủ nhiều lỗi cùng lúc
    try:
        load_pda_from_dict({"name": "", "states": [], "start_state": "q9"})
        raise AssertionError("Đáng lẽ phải ném PDAValidationError")
    except PDAValidationError as exc:
        assert len(exc.errors) >= 3, f"Gom lỗi chưa đủ: {exc.errors}"


def check_simulator() -> None:
    anbn = load_pda_from_dict(ANBN_DICT)
    wwr = load_pda_from_dict(WWR_DICT)

    # DPDA accept / reject / invalid symbol
    assert run(anbn, "").accepted is True
    assert run(anbn, "aabb").reason == Reason.ACCEPTED_FINAL_STATE
    assert run(anbn, "aab").reason == Reason.REJECTED_NO_ACCEPTING_PATH
    assert run(anbn, "abc").reason == Reason.REJECTED_INVALID_SYMBOL

    # NPDA ww^R
    for s, expected in [("", True), ("aa", True), ("abba", True), ("aba", False), ("ab", False)]:
        assert run(wwr, s).accepted is expected, f"wwR sai ở chuỗi {s!r}"

    # Chống vòng ε + max_steps + max_stack
    eps_loop = load_pda_from_dict({
        "name": "eps_loop",
        "states": ["q0", "q1"],
        "input_alphabet": ["a"],
        "stack_alphabet": ["Z"],
        "start_state": "q0",
        "start_stack": "Z",
        "accept_states": ["q1"],
        "transitions": [
            {"from": "q0", "input": "", "pop": "Z", "to": "q0", "push": ["Z"]},
            {"from": "q0", "input": "a", "pop": "Z", "to": "q1", "push": ["Z"]},
        ],
    })
    r_loop = run(eps_loop, "a")
    assert r_loop.accepted is True
    assert any(n.status == "pruned_visited" for n in r_loop.tree)

    stack_grow = load_pda_from_dict({
        "name": "stack_grow",
        "states": ["q0"],
        "input_alphabet": ["a"],
        "stack_alphabet": ["Z", "A"],
        "start_state": "q0",
        "start_stack": "Z",
        "accept_states": [],
        "transitions": [
            {"from": "q0", "input": "", "pop": "", "to": "q0", "push": ["A"]},
        ],
    })
    assert run(stack_grow, "", max_steps=100, max_stack=5).reason == Reason.REJECTED_MAX_STACK
    assert run(stack_grow, "", max_steps=5, max_stack=100).reason == Reason.REJECTED_MAX_STEPS

    # StepSnapshot khớp run() & round-trip JSON
    sim = Simulator(wwr)
    snap = sim.init_step("abba")
    assert StepSnapshot.from_dict(snap.to_dict("abba")) == snap
    while not snap.done:
        snap = step(wwr, snap, "abba")
        assert StepSnapshot.from_dict(snap.to_dict("abba")) == snap
    assert snap.accepted is True and snap.reason == Reason.ACCEPTED_FINAL_STATE
    assert next_configs(anbn, anbn.initial_config(), "ab")


def check_trace() -> None:
    wwr = load_pda_from_dict(WWR_DICT)
    res = run(wwr, "abba")

    table = format_trace_table(res)
    assert "step | state | remaining input | stack | transition" in table

    tree = format_config_tree(res)
    assert "[ACCEPTED]" in tree
    tree_cut = format_config_tree(res, max_nodes=2)
    assert "đã rút gọn" in tree_cut

    with tempfile.TemporaryDirectory() as td:
        md_path = Path(td) / "sub" / "trace.md"
        csv_path = Path(td) / "sub" / "trace.csv"
        export_trace_markdown(res, md_path)
        export_trace_csv(res, csv_path)
        assert "## Bảng trace" in md_path.read_text(encoding="utf-8")
        assert "step,state,remaining_input,stack,transition" in csv_path.read_text(encoding="utf-8")


def check_analysis() -> None:
    anbn = load_pda_from_dict(ANBN_DICT)
    rep_anbn = analyze_pda(anbn)
    assert rep_anbn.is_deterministic is True
    assert rep_anbn.unreachable_states == ("q_dead",)
    assert "TẤT ĐỊNH" in format_analysis_report(rep_anbn, anbn)

    wwr = load_pda_from_dict(WWR_DICT)
    rep_wwr = analyze_pda(wwr)
    assert rep_wwr.is_deterministic is False
    assert len(rep_wwr.conflicts) == 2
    assert all(c.kind == "epsilon_conflict" for c in rep_wwr.conflicts)
    d = rep_wwr.to_dict()
    assert "label" in d["conflicts"][0]["t1"]

    # Edge case: ký tự '→' trong bảng chữ cái + symbol_conflict
    arrow_pda = load_pda_from_dict({
        "name": "arrow",
        "states": ["q0"],
        "input_alphabet": ["→"],
        "stack_alphabet": ["Z"],
        "start_state": "q0",
        "start_stack": "Z",
        "accept_states": [],
        "transitions": [
            {"from": "q0", "input": "→", "pop": "Z", "to": "q0", "push": ["Z"]},
            {"from": "q0", "input": "→", "pop": "Z", "to": "q0", "push": []},
        ],
    })
    rep_arrow = analyze_pda(arrow_pda)
    assert rep_arrow.conflicts[0].kind == "symbol_conflict"
    assert "(q0, Z)" in rep_arrow.conflicts[0].detail, (
        f"_describe vẫn bị lỗi split('→'): {rep_arrow.conflicts[0].detail}"
    )


def check_cfg_to_pda() -> None:
    cfg = parse_cfg("# a^n b^n\nS -> a S b | eps\n")
    pda_cfg = cfg_to_pda(cfg)

    # Phải hợp lệ 100% khi nạp lại bằng loader.py
    reloaded = load_pda_from_dict(pda_cfg.to_dict())
    assert reloaded == pda_cfg
    assert reloaded.acceptance_mode == "empty_stack"

    # Chạy thật trên Simulator
    for s, expected in [("", True), ("ab", True), ("aabb", True), ("aab", False), ("ba", False)]:
        assert run(reloaded, s).accepted is expected, f"CFG→PDA sai ở {s!r}"

    # Văn phạm chỉ có ε (input_alphabet rỗng)
    pda_eps = load_pda_from_dict(cfg_to_pda(parse_cfg("S -> eps\n")).to_dict())
    assert run(pda_eps, "").accepted is True
    assert run(pda_eps, "a").reason == Reason.REJECTED_INVALID_SYMBOL

    # Đệ quy trái & lỗi cú pháp
    assert find_left_recursive(parse_cfg("E -> E + T | T\nT -> a\n")) == ("E",)
    try:
        parse_cfg("S -> a | ")
        raise AssertionError("Đáng lẽ phải ném CFGError")
    except CFGError as exc:
        assert exc.errors


def check_cli() -> None:
    root_cli = ROOT / "cli.py"
    pkg_cli = ROOT / "pda" / "cli.py"

    if root_cli.exists():
        base_cmd = [sys.executable, str(root_cli)]
        print("  [info] Tìm thấy cli.py ở thư mục gốc (đúng chuẩn)")
    elif pkg_cli.exists():
        base_cmd = [sys.executable, "-m", "pda.cli"]
        print("  [CẢNH BÁO] cli.py đang nằm trong pda/cli.py — hãy kéo ra thư mục gốc thành cli.py!")
    else:
        raise FileNotFoundError("Không tìm thấy cli.py ở gốc hay trong pda/")

    env = os.environ.copy()
    env["PYTHONUTF8"] = "1"

    def run_cli(*argv: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [*base_cmd, *argv],
            cwd=str(ROOT),
            env=env,
            input="",
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )

    with tempfile.TemporaryDirectory() as td:
        tdp = Path(td)
        anbn_file = tdp / "anbn.json"
        wwr_file = tdp / "wwr.json"
        cfg_file = tdp / "anbn.cfg"
        md_out = tdp / "out.md"
        csv_out = tdp / "out.csv"
        pda_out = tdp / "from_cfg.json"

        anbn_file.write_text(json.dumps(ANBN_DICT), encoding="utf-8")
        wwr_file.write_text(json.dumps(WWR_DICT), encoding="utf-8")
        cfg_file.write_text("S -> a S b | eps\n", encoding="utf-8")

        # Các lệnh hợp lệ -> exit 0
        r = run_cli(str(anbn_file), "aabb", "--trace", "--tree", "--export", str(md_out))
        assert r.returncode == 0 and "ACCEPT" in r.stdout and md_out.exists(), r.stderr

        r = run_cli(str(anbn_file), "aab", "--export", str(csv_out))
        assert r.returncode == 0 and "REJECT" in r.stdout and csv_out.exists(), r.stderr

        r = run_cli(str(anbn_file), "")
        assert r.returncode == 0 and "ACCEPT" in r.stdout, r.stderr

        r = run_cli(str(anbn_file), "ab", "--step")
        assert r.returncode == 0 and "ACCEPT" in r.stdout, r.stderr

        r = run_cli("--check-dpda", str(wwr_file))
        assert r.returncode == 0 and "NPDA" in r.stdout, r.stderr

        r = run_cli("--from-cfg", str(cfg_file), "--out", str(pda_out), "--run", "aabb", "--trace")
        assert r.returncode == 0 and "ACCEPT" in r.stdout and pda_out.exists(), r.stderr
        load_pda(pda_out)  # File JSON sinh từ CLI phải đọc lại được bằng loader.py

        # Các lệnh sai cờ / thiếu file -> exit 2
        for bad_args in [
            (str(tdp / "khong_ton_tai.json"), "ab"),
            ("--from-cfg", str(cfg_file), "--out", str(pda_out), "--trace"),
            ("--check-dpda", str(wwr_file), "--trace"),
            ("--check-dpda", str(wwr_file), "--out", str(pda_out)),
        ]:
            r_bad = run_cli(*bad_args)
            assert r_bad.returncode == 2, f"Đáng lẽ exit 2 cho {bad_args}, nhận {r_bad.returncode}"


def main() -> int:
    checks = [
        ("1. Core: model + loader + __init__", check_core_model_loader),
        ("2. Core: simulator (BFS + step + ε-loop + limits)", check_simulator),
        ("3. TV2: trace (table + tree + md/csv)", check_trace),
        ("4. TV2: analysis (DPDA/NPDA + unreachable + _describe)", check_analysis),
        ("5. TV2: cfg_to_pda (round-trip loader + simulator)", check_cfg_to_pda),
        ("6. TV2: cli (end-to-end tất cả chế độ & validate cờ)", check_cli),
    ]
    failed = 0
    for title, fn in checks:
        try:
            fn()
            print(f"✔ PASS  {title}")
        except Exception as exc:
            failed += 1
            print(f"✘ FAIL  {title}\n        → {type(exc).__name__}: {exc}")

    print("-" * 60)
    if failed == 0:
        print(f"TỔNG KẾT: PASS {len(checks)}/{len(checks)} — Toàn bộ các file kết nối ổn định!")
        return 0
    print(f"TỔNG KẾT: FAIL {failed}/{len(checks)} — Xem chi tiết lỗi ở trên.")
    return 1


if __name__ == "__main__":
    sys.exit(main())