"""Kiểm thử pda/trace.py (TV2): bảng trace, cây cấu hình, xuất Markdown/CSV."""
import csv

from pda.loader import load_pda_from_dict
from pda.model import Config, RunResult, TraceStep, Transition, TreeNode
from pda.simulator import run
from pda.trace import (
    STATUS_TAGS,
    _md_cell,
    export_trace_csv,
    export_trace_markdown,
    format_config_tree,
    format_stack,
    format_trace_table,
)

ANBN = {
    "name": "a^n b^n",
    "states": ["q0", "q1", "q2", "q3"],
    "input_alphabet": ["a", "b"],
    "stack_alphabet": ["Z", "A"],
    "start_state": "q0",
    "start_stack": "Z",
    "accept_states": ["q0", "q3"],
    "transitions": [
        {"from": "q0", "input": "a", "pop": "Z", "to": "q1", "push": ["A", "Z"]},
        {"from": "q1", "input": "a", "pop": "A", "to": "q1", "push": ["A", "A"]},
        {"from": "q1", "input": "b", "pop": "A", "to": "q2", "push": []},
        {"from": "q2", "input": "b", "pop": "A", "to": "q2", "push": []},
        {"from": "q2", "input": "", "pop": "Z", "to": "q3", "push": ["Z"]},
    ],
}


def anbn_result(s):
    return run(load_pda_from_dict(ANBN), s)


def fake_result(nodes, input_str="ab", accepted=False, path=()):
    return RunResult(
        accepted=accepted,
        reason="ACCEPTED_FINAL_STATE" if accepted else "REJECTED_NO_ACCEPTING_PATH",
        reason_detail="demo",
        acceptance_mode="final_state",
        input_str=input_str,
        path=tuple(path),
        tree=tuple(nodes),
        steps_explored=len(nodes),
        max_stack_reached=2,
    )


def node(i, parent, depth, state="q0", idx=0, stack=("Z",), tr=None, status="active"):
    return TreeNode(i, parent, depth, Config(state, idx, tuple(stack)), tr, status)


# ------------------------------- bảng trace ------------------------------- #
def test_format_stack_top_to_bottom_and_epsilon():
    assert format_stack(("A", "A", "Z")) == "A A Z"
    assert format_stack(()) == "ε"


def test_trace_table_has_exactly_five_columns_in_order():
    lines = format_trace_table(anbn_result("aabb")).splitlines()
    header = [c.strip() for c in lines[0].split("|")]
    assert header == ["step", "state", "remaining input", "stack", "transition"]
    for line in lines[2:]:
        assert len(line.split(" | ")) == 5


def test_trace_table_content_for_accepted_run():
    result = anbn_result("aabb")
    lines = format_trace_table(result).splitlines()
    assert len(lines) == 2 + len(result.path)
    first = [c.strip() for c in lines[2].split("|")]
    assert first == ["0", "q0", "aabb", "Z", "—"]
    second = [c.strip() for c in lines[3].split("|")]
    assert second[3] == "A Z" and second[4] == "a, Z → AZ"
    last = [c.strip() for c in lines[-1].split("|")]
    assert last[2] == "ε"  # chuỗi còn lại rỗng -> ε


def test_trace_table_columns_are_aligned():
    lines = format_trace_table(anbn_result("aabb")).splitlines()
    pipe_positions = {tuple(i for i, ch in enumerate(l) if ch == "|") for l in lines if "|" in l}
    assert len(pipe_positions) == 1


def test_trace_table_shows_epsilon_for_empty_stack():
    cfg0, cfg1 = Config("q", 0, ("S",)), Config("q", 0, ())
    path = (
        TraceStep(0, cfg0, "", None),
        TraceStep(1, cfg1, "", Transition("q", "", "S", "q", ())),
    )
    text = format_trace_table(fake_result([], input_str="", accepted=True, path=path))
    last = [c.strip() for c in text.splitlines()[-1].split("|")]
    assert last[3] == "ε" and last[2] == "ε" and last[4] == "ε, S → ε"


def test_trace_table_for_rejected_run_shows_deepest_path():
    result = anbn_result("aab")
    assert result.accepted is False
    assert len(format_trace_table(result).splitlines()) == 2 + len(result.path)


def test_trace_table_with_empty_path_is_still_valid():
    text = format_trace_table(anbn_result("abc"))  # ký tự lạ: chưa có bước nào
    assert text.splitlines()[0].startswith("step")
    if not anbn_result("abc").path:
        assert "không có bước nào" in text


# ------------------------------- cây cấu hình ------------------------------ #
def test_tree_from_real_run_has_root_and_accept_tag():
    tree = format_config_tree(anbn_result("aabb"))
    assert tree.splitlines()[0].startswith("#0 (q0, aabb, Z)")
    assert "[ACCEPTED]" in tree
    assert "via a, Z → AZ" in tree


def test_tree_draws_branches_and_all_status_tags():
    t_a = Transition("q0", "a", "Z", "q1", ("A", "Z"))
    nodes = [
        node(0, None, 0),
        node(1, 0, 1, "q1", 1, ("A", "Z"), t_a, "accepted"),
        node(2, 0, 1, "q1", 1, ("A", "Z"), t_a, "dead"),
        node(3, 0, 1, "q1", 1, ("A", "Z"), t_a, "pruned_visited"),
        node(4, 0, 1, "q1", 1, ("A", "Z"), t_a, "pruned_stack_limit"),
        node(5, 2, 2, "q1", 1, ("A", "Z"), t_a, "pruned_step_limit"),
    ]
    text = format_config_tree(fake_result(nodes))
    for tag in ("[ACCEPTED]", "[DEAD]", "[VISITED]", "[STACK_LIMIT]", "[STEP_LIMIT]"):
        assert tag in text
    assert "├── " in text and "└── " in text and "│   " in text
    assert text.splitlines()[0] == "#0 (q0, ab, Z)"
    assert set(STATUS_TAGS) >= {"accepted", "dead", "pruned_visited", "pruned_stack_limit", "pruned_step_limit"}


def test_tree_children_follow_id_order():
    nodes = [node(0, None, 0), node(1, 0, 1), node(2, 0, 1), node(3, 1, 2)]
    lines = format_config_tree(fake_result(nodes)).splitlines()
    ids = [int(l.split("#")[1].split(" ")[0]) for l in lines]
    assert ids == [0, 1, 3, 2]  # duyệt sâu theo thứ tự id con


def test_tree_empty_result():
    assert "cây rỗng" in format_config_tree(anbn_result("abc"))


def test_tree_truncation_and_unlimited():
    nodes = [node(0, None, 0)] + [node(i, i - 1, i) for i in range(1, 10)]
    short = format_config_tree(fake_result(nodes), max_nodes=3).splitlines()
    assert len(short) == 4 and "rút gọn" in short[-1] and "3/10" in short[-1]
    full = format_config_tree(fake_result(nodes), max_nodes=None).splitlines()
    assert len(full) == 10


def test_tree_very_deep_does_not_hit_recursion_limit():
    n = 3000  # sâu hơn giới hạn đệ quy mặc định của Python
    nodes = [node(0, None, 0)] + [node(i, i - 1, i) for i in range(1, n)]
    text = format_config_tree(fake_result(nodes), max_nodes=None)
    assert len(text.splitlines()) == n


# --------------------------------- xuất file -------------------------------- #
def test_md_cell_escapes_pipe():
    assert _md_cell("a|b") == "a\\|b"


def test_export_markdown(tmp_path):
    out = tmp_path / "sub" / "trace.md"  # thư mục cha chưa tồn tại
    result = anbn_result("aabb")
    export_trace_markdown(result, out)
    text = out.read_text(encoding="utf-8")
    assert "`aabb`" in text and "ACCEPT" in text and "ACCEPTED_FINAL_STATE" in text
    assert "| step | state | remaining input | stack | transition |" in text
    assert "|---|---|---|---|---|" in text
    assert text.count("\n| ") >= len(result.path)
    assert "```text" in text and "[ACCEPTED]" in text


def test_export_markdown_for_rejected_empty_input(tmp_path):
    out = tmp_path / "r.md"
    export_trace_markdown(anbn_result("aab"), out)
    text = out.read_text(encoding="utf-8")
    assert "REJECT" in text and "đường đi sâu nhất" in text
    export_trace_markdown(anbn_result(""), out)
    assert "`ε`" in out.read_text(encoding="utf-8")


def test_export_csv(tmp_path):
    out = tmp_path / "t.csv"
    result = anbn_result("aabb")
    export_trace_csv(result, out)
    with out.open(encoding="utf-8", newline="") as fh:
        rows = list(csv.reader(fh))
    assert rows[0] == ["step", "state", "remaining_input", "stack", "transition"]
    assert len(rows) == 1 + len(result.path)
    assert rows[1] == ["0", "q0", "aabb", "Z", ""]
    assert rows[2][4] == "a, Z → AZ"
    assert rows[-1][2] == "ε"
