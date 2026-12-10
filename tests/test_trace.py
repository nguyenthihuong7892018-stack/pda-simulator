
import csv

from pda.model import (
    Config,
    RunResult,
    TraceStep,
    TreeNode,
    Transition,
)
from pda.trace import (
    format_stack,
    format_remaining,
    format_transition,
    format_config,
    verdict_text,
    trace_rows,
    format_trace_table,
    _node_text,
    format_config_tree,
    _md_cell,
    _prepare,
    export_trace_markdown,
    export_trace_csv,
)


def make_transition():
    return Transition(
        from_state="q0",
        input_symbol="a",
        pop_symbol="Z",
        to_state="q1",
        push_symbols=("A", "Z"),
    )


def make_step(step=0, state="q0", index=0, stack=("Z",), transition=None, remaining="ab"):
    return TraceStep(
        step=step,
        config=Config(
            state=state,
            input_index=index,
            stack=stack,
        ),
        remaining_input=remaining,
        transition=transition,
    )


def make_node(
    node_id=0,
    parent_id=None,
    state="q0",
    index=0,
    stack=("Z",),
    transition=None,
    status="active",
):
    return TreeNode(
        id=node_id,
        parent_id=parent_id,
        depth=0,
        config=Config(
            state=state,
            input_index=index,
            stack=stack,
        ),
        transition=transition,
        status=status,
    )


def make_result(
    accepted=True,
    path=None,
    tree=None,
    input_str="ab",
):
    return RunResult(
        accepted=accepted,
        reason="TEST_REASON",
        reason_detail="Test detail",
        acceptance_mode="final_state",
        input_str=input_str,
        path=tuple(path or []),
        tree=tuple(tree or []),
        steps_explored=2,
        max_stack_reached=2,
    )


# 1. Kiểm thử định dạng stack
def test_format_stack_normal():
    assert format_stack(("A", "A", "Z")) == "A A Z"


def test_format_stack_empty():
    assert format_stack(()) == "ε"


def test_format_stack_multiple_character_symbols():
    assert format_stack(("Z0", "A1")) == "Z0 A1"


# 2. Kiểm thử chuỗi đầu vào còn lại
def test_format_remaining_normal():
    assert format_remaining("abc") == "abc"


def test_format_remaining_empty():
    assert format_remaining("") == "ε"


# 3. Kiểm thử định dạng transition
def test_format_transition_normal():
    transition = make_transition()
    assert format_transition(transition) == "a, Z → AZ"


def test_format_transition_none():
    assert format_transition(None) == "—"


# 4. Kiểm thử định dạng cấu hình
def test_format_config_normal():
    assert format_config("q1", "abb", ("A", "Z")) == "(q1, abb, A Z)"


def test_format_config_empty_values():
    assert format_config("q0", "", ()) == "(q0, ε, ε)"


# 5. Kiểm thử kết quả ACCEPT / REJECT
def test_verdict_accept():
    result = make_result(accepted=True)
    assert verdict_text(result) == "ACCEPT"


def test_verdict_reject():
    result = make_result(accepted=False)
    assert verdict_text(result) == "REJECT"


# 6. Kiểm thử chuyển TraceStep thành các dòng
def test_trace_rows_normal():
    result = make_result(
        path=[
            make_step(0, "q0", 0, ("Z",), None, "ab"),
            make_step(1, "q1", 1, ("A", "Z"), make_transition(), "b"),
        ]
    )

    rows = trace_rows(result)

    assert len(rows) == 2
    assert rows[0] == ("0", "q0", "ab", "Z", "—")
    assert rows[1][0] == "1"
    assert rows[1][1] == "q1"
    assert rows[1][2] == "b"


def test_trace_rows_empty():
    result = make_result(path=[])
    assert trace_rows(result) == []


# 7. Kiểm thử bảng trace
def test_format_trace_table_normal():
    result = make_result(
        path=[
            make_step(0, "q0", 0, ("Z",), None, "ab"),
        ]
    )

    table = format_trace_table(result)

    assert "step" in table
    assert "state" in table
    assert "remaining input" in table
    assert "stack" in table
    assert "transition" in table
    assert "q0" in table


def test_format_trace_table_empty():
    result = make_result(path=[])

    table = format_trace_table(result)

    assert "(không có bước nào để hiển thị)" in table


# 8. Kiểm thử nội dung một nút cây
def test_node_text_active():
    node = make_node(status="active")

    result = _node_text(node, "ab")

    assert "#0" in result
    assert "q0" in result
    assert "ab" in result


def test_node_text_accepted():
    node = make_node(status="accepted")

    assert "[ACCEPTED]" in _node_text(node, "ab")


def test_node_text_dead():
    node = make_node(status="dead")

    assert "[DEAD]" in _node_text(node, "ab")


def test_node_text_visited():
    node = make_node(status="pruned_visited")

    assert "[VISITED]" in _node_text(node, "ab")


def test_node_text_stack_limit():
    node = make_node(status="pruned_stack_limit")

    assert "[STACK_LIMIT]" in _node_text(node, "ab")


def test_node_text_step_limit():
    node = make_node(status="pruned_step_limit")

    assert "[STEP_LIMIT]" in _node_text(node, "ab")


def test_node_text_unknown_status():
    node = make_node(status="unknown")

    assert "[UNKNOWN]" in _node_text(node, "ab")


def test_node_text_with_transition():
    node = make_node(
        transition=make_transition(),
    )

    result = _node_text(node, "ab")

    assert "via" in result
    assert "a, Z" in result


# 9. Kiểm thử cây cấu hình
def test_format_config_tree_empty():
    result = make_result(tree=[])

    assert "cây rỗng" in format_config_tree(result)


def test_format_config_tree_single_root():
    result = make_result(
        tree=[make_node()],
    )

    tree = format_config_tree(result)

    assert "#0" in tree
    assert "q0" in tree


def test_format_config_tree_with_child():
    result = make_result(
        tree=[
            make_node(0, None, "q0"),
            make_node(1, 0, "q1", 1, ("A", "Z"), make_transition(), "accepted"),
        ]
    )

    tree = format_config_tree(result)

    assert "#0" in tree
    assert "#1" in tree
    assert "└──" in tree
    assert "[ACCEPTED]" in tree


def test_format_config_tree_with_multiple_children():
    result = make_result(
        tree=[
            make_node(0, None, "q0"),
            make_node(1, 0, "q1"),
            make_node(2, 0, "q2"),
        ]
    )

    tree = format_config_tree(result)

    assert "├──" in tree
    assert "└──" in tree


def test_format_config_tree_missing_parent_becomes_root():
    result = make_result(
        tree=[
            make_node(1, 99, "q1"),
        ]
    )

    tree = format_config_tree(result)

    assert "#1" in tree


def test_format_config_tree_max_nodes():
    result = make_result(
        tree=[
            make_node(0, None, "q0"),
            make_node(1, 0, "q1"),
            make_node(2, 0, "q2"),
        ]
    )

    tree = format_config_tree(result, max_nodes=1)

    assert "#0" in tree
    assert "đã rút gọn" in tree
    assert "1/3" in tree


def test_format_config_tree_no_limit():
    result = make_result(
        tree=[
            make_node(0, None, "q0"),
            make_node(1, 0, "q1"),
            make_node(2, 0, "q2"),
        ]
    )

    tree = format_config_tree(result, max_nodes=None)

    assert "#0" in tree
    assert "#1" in tree
    assert "#2" in tree
    assert "đã rút gọn" not in tree


# 10. Kiểm thử xử lý Markdown
def test_md_cell_escape_pipe():
    assert _md_cell("a|b") == "a\\|b"


def test_md_cell_normal():
    assert _md_cell("abc") == "abc"


# 11. Kiểm thử chuẩn bị đường dẫn xuất file
def test_prepare_creates_parent_directory(tmp_path):
    path = tmp_path / "folder" / "report.txt"

    result = _prepare(path)

    assert result == path
    assert path.parent.exists()


# 12. Kiểm thử xuất Markdown
def test_export_trace_markdown(tmp_path):
    result = make_result(
        accepted=True,
        path=[
            make_step(0, "q0", 0, ("Z",), None, "ab"),
        ],
        tree=[
            make_node(0, None, "q0", status="accepted"),
        ],
    )

    path = tmp_path / "reports" / "trace.md"

    export_trace_markdown(result, path)

    assert path.exists()

    content = path.read_text(encoding="utf-8")

    assert "# Trace mô phỏng PDA" in content
    assert "ACCEPT" in content
    assert "## Bảng trace" in content
    assert "## Cây cấu hình" in content


def test_export_trace_markdown_reject(tmp_path):
    result = make_result(
        accepted=False,
        path=[],
        tree=[],
    )

    path = tmp_path / "reject.md"

    export_trace_markdown(result, path)

    content = path.read_text(encoding="utf-8")

    assert "REJECT" in content
    assert "đường đi sâu nhất" in content


def test_export_trace_markdown_escapes_pipe(tmp_path):
    result = make_result(
        path=[
            make_step(0, "q|0", 0, ("Z",), None, "ab"),
        ],
    )

    path = tmp_path / "pipe.md"

    export_trace_markdown(result, path)

    content = path.read_text(encoding="utf-8")

    assert "q\\|0" in content


# 13. Kiểm thử xuất CSV
def test_export_trace_csv(tmp_path):
    result = make_result(
        path=[
            make_step(0, "q0", 0, ("Z",), None, "ab"),
            make_step(1, "q1", 1, ("A", "Z"), make_transition(), "b"),
        ],
    )

    path = tmp_path / "reports" / "trace.csv"

    export_trace_csv(result, path)

    assert path.exists()

    with path.open(encoding="utf-8", newline="") as file:
        rows = list(csv.reader(file))

    assert rows[0] == [
        "step",
        "state",
        "remaining_input",
        "stack",
        "transition",
    ]

    assert len(rows) == 3
    assert rows[1][1] == "q0"
    assert rows[1][4] == ""
    assert rows[2][1] == "q1"
    assert rows[2][4] == "a, Z → AZ"


def test_export_trace_csv_empty_path(tmp_path):
    result = make_result(path=[])

    path = tmp_path / "empty.csv"

    export_trace_csv(result, path)

    with path.open(encoding="utf-8", newline="") as file:
        rows = list(csv.reader(file))

    assert len(rows) == 1
    assert rows[0][0] == "step"

