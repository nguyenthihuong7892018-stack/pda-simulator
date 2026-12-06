"""Bộ đọc và kiểm tra tính hợp lệ (loader & validator) cho file JSON mô tả PDA.

File này tuân thủ 100% Hợp đồng Dữ liệu v1.0 (Mục 3.1 & Mục 4.2) và chỉ dùng
thư viện chuẩn Python + ``pda.model``:
- ``PDAValidationError``: ngoại lệ chứa danh sách đầy đủ các lỗi phát hiện được
  (``errors: list[str]``) để CLI (TV2), pytest (TV4) và ``POST /api/validate`` (TV5)
  hiển thị chi tiết cùng lúc.
- ``load_pda(path)``: đọc file ``.json`` theo mã hóa UTF-8.
- ``load_pda_from_json(json_str)``: parse chuỗi JSON rồi kiểm tra schema.
- ``load_pda_from_dict(data)``: kiểm tra schema từ ``dict`` Python và dựng đối tượng
  ``PDA`` bất biến.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from pda.model import (
    EPSILON,
    PDA,
    VALID_ACCEPTANCE_MODES,
    AcceptanceMode,
    Transition,
)

_REQUIRED_TOP_LEVEL_FIELDS: tuple[str, ...] = (
    "name",
    "states",
    "input_alphabet",
    "stack_alphabet",
    "start_state",
    "start_stack",
    "accept_states",
    "transitions",
)

_REQUIRED_TRANSITION_FIELDS: tuple[str, ...] = (
    "from",
    "input",
    "pop",
    "to",
    "push",
)


class PDAValidationError(ValueError):
    """Ném ra khi chuỗi JSON sai cú pháp hoặc dữ liệu vi phạm schema PDA."""

    def __init__(self, errors: list[str]) -> None:
        self.errors: list[str] = list(errors)
        super().__init__("; ".join(self.errors))


def _validate_string_list(
    raw: Any,
    field_name: str,
    errors: list[str],
    *,
    allow_empty_list: bool,
    allow_empty_item: bool = False,
    require_single_char: bool = False,
    forbid_whitespace_only: bool = False,
) -> tuple[str, ...] | None:
    """Kiểm tra một trường danh sách chuỗi không trùng lặp và trả về tuple nếu hợp lệ."""
    if not isinstance(raw, list):
        errors.append(f"Trường '{field_name}' phải là mảng (list[str]).")
        return None

    if not allow_empty_list and len(raw) == 0:
        errors.append(f"Trường '{field_name}' không được để mảng rỗng.")
        return None

    seen: set[str] = set()
    items: list[str] = []

    for idx, elem in enumerate(raw):
        if not isinstance(elem, str):
            errors.append(
                f"{field_name}[{idx}] phải là chuỗi (string), nhận được {type(elem).__name__}."
            )
            continue

        if not allow_empty_item and elem == EPSILON:
            errors.append(
                f"{field_name}[{idx}] không được là chuỗi rỗng \"\" (ε không khai báo trong bảng chữ cái)."
            )
            continue

        if forbid_whitespace_only and elem.strip() == "":
            errors.append(f"{field_name}[{idx}] không được chỉ chứa khoảng trắng.")
            continue

        if require_single_char and len(elem) != 1:
            errors.append(
                f"{field_name}[{idx}] = {elem!r} phải dài đúng 1 ký tự."
            )
            continue

        if elem in seen:
            errors.append(
                f"{field_name}[{idx}] = {elem!r} bị trùng lặp trong '{field_name}'."
            )
            continue

        seen.add(elem)
        items.append(elem)

    return tuple(items)


def _validate_transition(
    raw: Any,
    idx: int,
    states_set: set[str] | None,
    input_set: set[str] | None,
    stack_set: set[str] | None,
    errors: list[str],
) -> Transition | None:
    """Kiểm tra một phần tử trong mảng ``transitions`` và dựng ``Transition`` nếu hợp lệ."""
    prefix = f"transitions[{idx}]"
    if not isinstance(raw, dict):
        errors.append(f"{prefix} phải là một object (dict).")
        return None

    missing = [key for key in _REQUIRED_TRANSITION_FIELDS if key not in raw]
    if missing:
        errors.append(f"{prefix} thiếu trường bắt buộc: {', '.join(missing)}.")
        return None

    t_ok = True

    from_state = raw["from"]
    if not isinstance(from_state, str) or from_state.strip() == "":
        errors.append(f"{prefix}.from phải là chuỗi trạng thái không rỗng.")
        t_ok = False
    elif states_set is not None and from_state not in states_set:
        errors.append(f"{prefix}.from = {from_state!r} không thuộc 'states'.")
        t_ok = False

    to_state = raw["to"]
    if not isinstance(to_state, str) or to_state.strip() == "":
        errors.append(f"{prefix}.to phải là chuỗi trạng thái không rỗng.")
        t_ok = False
    elif states_set is not None and to_state not in states_set:
        errors.append(f"{prefix}.to = {to_state!r} không thuộc 'states'.")
        t_ok = False

    input_sym = raw["input"]
    if not isinstance(input_sym, str):
        errors.append(
            f"{prefix}.input phải là chuỗi (dùng \"\" cho ε), nhận được {type(input_sym).__name__}."
        )
        t_ok = False
    elif input_sym != EPSILON and input_set is not None and input_sym not in input_set:
        hint = " (dùng \"\" cho ε)" if input_sym.lower() in {"eps", "epsilon", "lambda", "ε"} else ""
        errors.append(
            f"{prefix}.input = {input_sym!r} không thuộc 'input_alphabet'{hint}."
        )
        t_ok = False

    pop_sym = raw["pop"]
    if not isinstance(pop_sym, str):
        errors.append(
            f"{prefix}.pop phải là chuỗi (dùng \"\" nếu không pop), nhận được {type(pop_sym).__name__}."
        )
        t_ok = False
    elif pop_sym != EPSILON and stack_set is not None and pop_sym not in stack_set:
        hint = " (dùng \"\" nếu không pop)" if pop_sym.lower() in {"eps", "epsilon", "lambda", "ε"} else ""
        errors.append(
            f"{prefix}.pop = {pop_sym!r} không thuộc 'stack_alphabet'{hint}."
        )
        t_ok = False

    push_raw = raw["push"]
    push_items: list[str] = []
    if not isinstance(push_raw, list):
        errors.append(
            f"{prefix}.push phải là mảng list[str] (VD: [\"A\", \"Z\"] hoặc []), "
            f"không dùng kiểu {type(push_raw).__name__}."
        )
        t_ok = False
    else:
        for p_idx, sym in enumerate(push_raw):
            if not isinstance(sym, str):
                errors.append(
                    f"{prefix}.push[{p_idx}] phải là chuỗi (string), nhận được {type(sym).__name__}."
                )
                t_ok = False
                continue
            if sym == EPSILON:
                errors.append(
                    f"{prefix}.push[{p_idx}] không được chứa chuỗi rỗng \"\" "
                    f"(muốn push ε hãy dùng mảng rỗng [])."
                )
                t_ok = False
                continue
            if stack_set is not None and sym not in stack_set:
                errors.append(
                    f"{prefix}.push[{p_idx}] = {sym!r} không thuộc 'stack_alphabet'."
                )
                t_ok = False
                continue
            push_items.append(sym)

    if not t_ok:
        return None

    return Transition(
        from_state=from_state,
        input_symbol=input_sym,
        pop_symbol=pop_sym,
        to_state=to_state,
        push_symbols=tuple(push_items),
    )


def load_pda_from_dict(data: dict[str, Any]) -> PDA:
    """Kiểm tra tính hợp lệ của ``data`` theo JSON Schema và trả về ``PDA`` bất biến.

    Thu thập toàn bộ lỗi trước khi ném ``PDAValidationError`` để người dùng,
    CLI và Web UI xem đầy đủ tất cả lỗi trong một lần kiểm tra.
    """
    if not isinstance(data, dict):
        raise PDAValidationError(["Dữ liệu PDA phải là một JSON object (dict)."])

    errors: list[str] = []

    missing_top = [field for field in _REQUIRED_TOP_LEVEL_FIELDS if field not in data]
    for field in missing_top:
        errors.append(f"Thiếu trường bắt buộc '{field}'.")

    # 1. name
    name_val: str | None = None
    if "name" in data:
        raw_name = data["name"]
        if not isinstance(raw_name, str) or raw_name.strip() == "":
            errors.append("Trường 'name' phải là chuỗi không rỗng.")
        else:
            name_val = raw_name.strip()

    # 2. description (tùy chọn, mặc định "")
    desc_val = ""
    if "description" in data:
        raw_desc = data["description"]
        if not isinstance(raw_desc, str):
            errors.append("Trường 'description' phải là chuỗi (string).")
        else:
            desc_val = raw_desc

    # 3. states, input_alphabet, stack_alphabet
    states: tuple[str, ...] | None = None
    if "states" in data:
        states = _validate_string_list(
            data["states"],
            "states",
            errors,
            allow_empty_list=False,
            allow_empty_item=False,
            forbid_whitespace_only=True,
        )

    input_alphabet: tuple[str, ...] | None = None
    if "input_alphabet" in data:
        input_alphabet = _validate_string_list(
            data["input_alphabet"],
            "input_alphabet",
            errors,
            allow_empty_list=True,
            allow_empty_item=False,
            require_single_char=True,
        )

    stack_alphabet: tuple[str, ...] | None = None
    if "stack_alphabet" in data:
        stack_alphabet = _validate_string_list(
            data["stack_alphabet"],
            "stack_alphabet",
            errors,
            allow_empty_list=False,
            allow_empty_item=False,
        )

    states_set = set(states) if states is not None else None
    input_set = set(input_alphabet) if input_alphabet is not None else None
    stack_set = set(stack_alphabet) if stack_alphabet is not None else None

    # 4. start_state
    start_state: str | None = None
    if "start_state" in data:
        raw_start = data["start_state"]
        if not isinstance(raw_start, str) or raw_start.strip() == "":
            errors.append("Trường 'start_state' phải là chuỗi không rỗng.")
        elif states_set is not None and raw_start not in states_set:
            errors.append(f"start_state = {raw_start!r} không thuộc 'states'.")
        else:
            start_state = raw_start

    # 5. start_stack
    start_stack: str | None = None
    if "start_stack" in data:
        raw_start_stack = data["start_stack"]
        if not isinstance(raw_start_stack, str) or raw_start_stack == EPSILON:
            errors.append("Trường 'start_stack' phải là chuỗi không rỗng.")
        elif stack_set is not None and raw_start_stack not in stack_set:
            errors.append(
                f"start_stack = {raw_start_stack!r} không thuộc 'stack_alphabet'."
            )
        else:
            start_stack = raw_start_stack

    # 6. accept_states
    accept_states: tuple[str, ...] | None = None
    if "accept_states" in data:
        accept_states = _validate_string_list(
            data["accept_states"],
            "accept_states",
            errors,
            allow_empty_list=True,
            allow_empty_item=False,
            forbid_whitespace_only=True,
        )
        if accept_states is not None and states_set is not None:
            for idx, st in enumerate(accept_states):
                if st not in states_set:
                    errors.append(
                        f"accept_states[{idx}] = {st!r} không thuộc 'states'."
                    )

    # 7. acceptance_mode (tùy chọn, mặc định "final_state")
    mode_val: AcceptanceMode = "final_state"
    if "acceptance_mode" in data:
        raw_mode = data["acceptance_mode"]
        if not isinstance(raw_mode, str) or raw_mode not in VALID_ACCEPTANCE_MODES:
            allowed = ", ".join(sorted(VALID_ACCEPTANCE_MODES))
            errors.append(
                f"acceptance_mode = {raw_mode!r} không hợp lệ (chỉ chấp nhận: {allowed})."
            )
        else:
            mode_val = raw_mode  # type: ignore[assignment]

    # 8. transitions
    transitions: list[Transition] = []
    if "transitions" in data:
        raw_transitions = data["transitions"]
        if not isinstance(raw_transitions, list):
            errors.append("Trường 'transitions' phải là mảng (list[object]).")
        else:
            for idx, item in enumerate(raw_transitions):
                parsed = _validate_transition(
                    item, idx, states_set, input_set, stack_set, errors
                )
                if parsed is not None:
                    transitions.append(parsed)

    if errors:
        raise PDAValidationError(errors)

    assert name_val is not None
    assert states is not None
    assert input_alphabet is not None
    assert stack_alphabet is not None
    assert start_state is not None
    assert start_stack is not None
    assert accept_states is not None

    return PDA(
        name=name_val,
        description=desc_val,
        states=states,
        input_alphabet=input_alphabet,
        stack_alphabet=stack_alphabet,
        start_state=start_state,
        start_stack=start_stack,
        accept_states=accept_states,
        acceptance_mode=mode_val,
        transitions=tuple(transitions),
    )


def load_pda_from_json(json_str: str) -> PDA:
    """Parse chuỗi JSON mô tả PDA và kiểm tra hợp lệ theo schema.

    Ném ``PDAValidationError`` nếu chuỗi không phải JSON hợp lệ hoặc sai schema.
    """
    if not isinstance(json_str, str):
        raise PDAValidationError(["Chuỗi JSON đầu vào phải có kiểu str."])

    try:
        parsed = json.loads(json_str)
    except json.JSONDecodeError as exc:
        raise PDAValidationError(
            [f"Lỗi cú pháp JSON tại dòng {exc.lineno}, cột {exc.colno}: {exc.msg}."]
        ) from exc

    return load_pda_from_dict(parsed)


def load_pda(path: str | Path) -> PDA:
    """Đọc file JSON mô tả PDA từ đường dẫn ``path`` (UTF-8) và trả về ``PDA``.

    Ném ``FileNotFoundError`` nếu file không tồn tại, hoặc ``PDAValidationError``
    nếu file sai cú pháp JSON / vi phạm schema PDA.
    """
    file_path = Path(path)
    content = file_path.read_text(encoding="utf-8")
    return load_pda_from_json(content)
