from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Literal

EPSILON: str = ""
EPSILON_DISPLAY: str = "ε"

AcceptanceMode = Literal["final_state", "empty_stack"]
VALID_ACCEPTANCE_MODES: frozenset[str] = frozenset({"final_state", "empty_stack"})

NodeStatus = Literal[
    "active",  #Đang được xét.
    "accepted",   #Đã chấp nhận.
    "dead",  #Không thể tiếp tục.
    "pruned_visited",  #Bị loại vì cấu hình đã được duyệt.
    "pruned_stack_limit",   #Bị loại do giới hạn stack.
    "pruned_step_limit",   #Bị loại do giới hạn số bước.
]


class Reason:

    ACCEPTED_FINAL_STATE: str = "ACCEPTED_FINAL_STATE"
    ACCEPTED_EMPTY_STACK: str = "ACCEPTED_EMPTY_STACK"
    REJECTED_NO_ACCEPTING_PATH: str = "REJECTED_NO_ACCEPTING_PATH"
    REJECTED_INVALID_SYMBOL: str = "REJECTED_INVALID_SYMBOL"
    REJECTED_MAX_STEPS: str = "REJECTED_MAX_STEPS"
    REJECTED_MAX_STACK: str = "REJECTED_MAX_STACK"


@dataclass(frozen=True)
class Transition:
    """Một luật chuyển trạng thái δ(from_state, input_symbol, pop_symbol) -> (to_state, push_symbols)."""

    from_state: str
    input_symbol: str  # "" nghĩa là ε (không đọc ký tự đầu vào)
    pop_symbol: str  # "" nghĩa là không pop khỏi stack
    to_state: str
    push_symbols: tuple[str, ...]  # () nghĩa là push ε; index 0 là đỉnh stack sau khi push

    @property
    def is_epsilon_input(self) -> bool:
        """Trả về True nếu transition không tiêu thụ ký tự đầu vào (ε-move)."""
        return self.input_symbol == EPSILON

    @property
    def is_epsilon_pop(self) -> bool:
        """Trả về True nếu transition không pop ký hiệu nào khỏi stack."""
        return self.pop_symbol == EPSILON

    def format_push(self) -> str:
        """Định dạng chuỗi ký hiệu push để hiển thị (hỗ trợ cả ký hiệu đa ký tự như Z0, E')."""
        if not self.push_symbols:
            return EPSILON_DISPLAY
        if all(len(sym) == 1 for sym in self.push_symbols):
            return "".join(self.push_symbols)
        return " ".join(self.push_symbols)

    def format_label(self) -> str:
        """Định dạng nhãn chuẩn dùng chung cho CLI trace và Graphviz (VD: 'a, Z → AZ')."""
        inp = self.input_symbol if self.input_symbol != EPSILON else EPSILON_DISPLAY
        pop = self.pop_symbol if self.pop_symbol != EPSILON else EPSILON_DISPLAY
        push = self.format_push()
        return f"{inp}, {pop} → {push}"

    def to_json_dict(self) -> dict[str, Any]:
        """Xuất dict đúng chuẩn JSON Schema PDA (không kèm trường phụ 'label')."""
        return {
            "from": self.from_state,
            "input": self.input_symbol,
            "pop": self.pop_symbol,
            "to": self.to_state,
            "push": list(self.push_symbols),
        }

    def to_dict(self) -> dict[str, Any]:
        """Xuất dict kèm trường 'label' cho RunResult / StepSnapshot / Web UI."""
        data = self.to_json_dict()
        data["label"] = self.format_label()
        return data

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Transition:
        """Khôi phục ``Transition`` từ dict JSON (dùng cho StepSnapshot.from_dict)."""
        return cls(
            from_state=str(data["from"]),
            input_symbol=str(data["input"]),
            pop_symbol=str(data["pop"]),
            to_state=str(data["to"]),
            push_symbols=tuple(str(sym) for sym in data["push"]),
        )


@dataclass(frozen=True)
class PDA:
    """Biểu diễn bất biến của bộ 7-tuple Automaton đẩy xuống (Pushdown Automaton)."""

    name: str
    description: str
    states: tuple[str, ...]  # Giữ nguyên thứ tự khai báo để vẽ đồ thị nhất quán
    input_alphabet: tuple[str, ...]
    stack_alphabet: tuple[str, ...]
    start_state: str
    start_stack: str
    accept_states: tuple[str, ...]
    acceptance_mode: AcceptanceMode
    transitions: tuple[Transition, ...]

    def initial_config(self) -> Config:
        """Tạo cấu hình khởi đầu (start_state, input_index=0, stack=(start_stack,))."""
        return Config(
            state=self.start_state,
            input_index=0,
            stack=(self.start_stack,),
        )

    def is_accept_state(self, state: str) -> bool:
        """Kiểm tra ``state`` có thuộc tập trạng thái kết thúc hay không."""
        return state in self.accept_states

    def transitions_from(self, state: str) -> tuple[Transition, ...]:
        """Trả về tất cả transition xuất phát từ ``state`` theo đúng thứ tự khai báo."""
        return tuple(t for t in self.transitions if t.from_state == state)

    def to_dict(self) -> dict[str, Any]:
        """Xuất PDA về dict đúng chuẩn JSON Schema (tương thích 1-1 với loader)."""
        return {
            "name": self.name,
            "description": self.description,
            "states": list(self.states),
            "input_alphabet": list(self.input_alphabet),
            "stack_alphabet": list(self.stack_alphabet),
            "start_state": self.start_state,
            "start_stack": self.start_stack,
            "accept_states": list(self.accept_states),
            "acceptance_mode": self.acceptance_mode,
            "transitions": [t.to_json_dict() for t in self.transitions],
        }


@dataclass(frozen=True)
class Config:
    """Cấu hình tức thời (Instantaneous Description) của PDA: (state, input_index, stack).

    Bất biến và hashable để đưa trực tiếp vào ``visited: set[Config]`` chống vòng ε.
    """

    state: str
    input_index: int  # 0 <= input_index <= len(input_str)
    stack: tuple[str, ...]  # index 0 là ĐỈNH STACK (Top of Stack)

    def __post_init__(self) -> None:
        if self.input_index < 0:
            raise ValueError(f"input_index không được âm: {self.input_index}")

    @property
    def stack_top(self) -> str | None:
        """Ký hiệu đang ở đỉnh stack, hoặc ``None`` nếu stack rỗng."""
        return self.stack[0] if self.stack else None

    @property
    def stack_height(self) -> int:
        """Chiều cao hiện tại của stack."""
        return len(self.stack)

    def read_input(self, input_str: str) -> str:
        """Phần chuỗi đầu vào đã đọc xong."""
        return input_str[: self.input_index]

    def remaining_input(self, input_str: str) -> str:
        """Phần chuỗi đầu vào còn lại chưa đọc."""
        return input_str[self.input_index :]

    def current_symbol(self, input_str: str) -> str:
        """Ký tự sắp đọc tại ``input_index``, hoặc ``""`` nếu đã đọc hết chuỗi."""
        if self.input_index < len(input_str):
            return input_str[self.input_index]
        return EPSILON

    def format_stack(self) -> str:
        """Định dạng stack từ đỉnh xuống đáy cách nhau dấu cách (VD: 'A A Z' hoặc 'ε')."""
        return " ".join(self.stack) if self.stack else EPSILON_DISPLAY

    def to_dict(self, input_str: str) -> dict[str, Any]:
        """Xuất dict đầy đủ cho băng input và stack trên Web UI."""
        return {
            "state": self.state,
            "input_index": self.input_index,
            "read_input": self.read_input(input_str),
            "remaining_input": self.remaining_input(input_str),
            "stack": list(self.stack),
        }

    def to_key_dict(self) -> dict[str, Any]:
        """Xuất dạng gọn (không cần input_str) để serialize tập ``visited``."""
        return {
            "state": self.state,
            "input_index": self.input_index,
            "stack": list(self.stack),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Config:
        """Khôi phục ``Config`` từ dict JSON."""
        return cls(
            state=str(data["state"]),
            input_index=int(data["input_index"]),
            stack=tuple(str(sym) for sym in data["stack"]),
        )


@dataclass(frozen=True)
class TraceStep:
    """Một dòng trong bảng vết chạy (trace) của đường đi thực thi."""
    step: int  # 0, 1, 2, ...
    config: Config
    remaining_input: str  # input_str[config.input_index:]
    transition: Transition | None  # Bước 0 là None

    def to_dict(self, input_str: str) -> dict[str, Any]:
        return {
            "step": self.step,
            "state": self.config.state,
            "input_index": self.config.input_index,
            "read_input": self.config.read_input(input_str),
            "remaining_input": self.remaining_input,
            "stack": list(self.config.stack),
            "transition": self.transition.to_dict() if self.transition is not None else None,
        }


@dataclass(frozen=True)
class TreeNode:

    id: int  # ID tự tăng 0, 1, 2... (gốc id = 0)
    parent_id: int | None  # Nút gốc có parent_id = None
    depth: int  # Độ sâu BFS (số bước từ gốc)
    config: Config
    transition: Transition | None
    status: NodeStatus

    def to_dict(self, input_str: str) -> dict[str, Any]:
        """Xuất dict phục vụ hiển thị cây nhánh trên Web UI và khôi phục StepSnapshot."""
        return {
            "id": self.id,
            "parent_id": self.parent_id,
            "depth": self.depth,
            "state": self.config.state,
            "input_index": self.config.input_index,
            "read_input": self.config.read_input(input_str),
            "remaining_input": self.config.remaining_input(input_str),
            "stack": list(self.config.stack),
            "transition": self.transition.to_dict() if self.transition is not None else None,
            "status": self.status,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> TreeNode:
        """Khôi phục ``TreeNode`` từ dict JSON (dùng cho StepSnapshot.from_dict)."""
        raw_transition = data.get("transition")
        return cls(
            id=int(data["id"]),
            parent_id=None if data.get("parent_id") is None else int(data["parent_id"]),
            depth=int(data["depth"]),
            config=Config.from_dict(data),
            transition=None if raw_transition is None else Transition.from_dict(raw_transition),
            status=data["status"],
        )


@dataclass(frozen=True)
class RunResult:
    """Kết quả đầy đủ sau khi chạy ``Simulator.run(input_str)``."""

    accepted: bool
    reason: str  # Một trong các hằng số thuộc class Reason
    reason_detail: str  # Mô tả ngắn gọn bằng tiếng Việt/Anh cho CLI & Web UI
    acceptance_mode: AcceptanceMode
    input_str: str
    path: tuple[TraceStep, ...]  # Đường đi accept (hoặc đường đi sâu nhất nếu reject)
    tree: tuple[TreeNode, ...]  # Toàn bộ cây cấu hình BFS đã sinh
    steps_explored: int  # Tổng số cấu hình đã mở rộng
    max_stack_reached: int  # Chiều cao stack lớn nhất đạt được

    def to_dict(self) -> dict[str, Any]:
        """Chuyển thẳng sang dict thuần JSON cho REST API ``POST /api/run``."""
        return {
            "accepted": self.accepted,
            "reason": self.reason,
            "reason_detail": self.reason_detail,
            "acceptance_mode": self.acceptance_mode,
            "input_str": self.input_str,
            "steps_explored": self.steps_explored,
            "max_stack_reached": self.max_stack_reached,
            "path": [trace_step.to_dict(self.input_str) for trace_step in self.path],
            "tree": [node.to_dict(self.input_str) for node in self.tree],
        }


@dataclass(frozen=True)
class StepSnapshot:
    """Ảnh chụp trạng thái bất biến tại một tầng BFS — dùng cho Step / Back / Reset."""

    step_index: int
    frontier_ids: tuple[int, ...]  # ID các TreeNode đang kích hoạt ở bước hiện tại
    nodes: tuple[TreeNode, ...]  # Toàn bộ cây cấu hình tích lũy tính tới bước này
    visited: frozenset[Config]
    done: bool
    accepted: bool
    reason: str | None
    accepted_node_id: int | None
    steps_explored: int
    max_stack_reached: int

    def frontier_nodes(self) -> tuple[TreeNode, ...]:
        """Lấy các ``TreeNode`` nằm trong tầng hiện tại (``frontier_ids``)."""
        node_map = {node.id: node for node in self.nodes}
        return tuple(node_map[nid] for nid in self.frontier_ids if nid in node_map)

    def active_states(self) -> set[str]:
        """Tập tên trạng thái đang kích hoạt (dùng highlight sơ đồ trong ``pda/viz.py``)."""
        return {node.config.state for node in self.frontier_nodes()}

    def active_transitions(self) -> list[Transition]:
        """Danh sách transition vừa kích hoạt ở bước này (dùng highlight trong ``pda/viz.py``)."""
        seen: set[Transition] = set()
        result: list[Transition] = []
        for node in self.frontier_nodes():
            if node.transition is not None and node.transition not in seen:
                seen.add(node.transition)
                result.append(node.transition)
        return result

    def to_dict(self, input_str: str) -> dict[str, Any]:
        """Serialize snapshot sang JSON cho ``POST /api/step`` và lưu mảng ``history`` trên UI."""
        return {
            "step_index": self.step_index,
            "frontier_ids": list(self.frontier_ids),
            "nodes": [node.to_dict(input_str) for node in self.nodes],
            "visited": [cfg.to_key_dict() for cfg in sorted(
                self.visited,
                key=lambda c: (c.input_index, c.state, c.stack),
            )],
            "done": self.done,
            "accepted": self.accepted,
            "reason": self.reason,
            "accepted_node_id": self.accepted_node_id,
            "steps_explored": self.steps_explored,
            "max_stack_reached": self.max_stack_reached,
            "active_states": sorted(self.active_states()),
            "active_transitions": [t.to_dict() for t in self.active_transitions()],
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> StepSnapshot:
        """Khôi phục ``StepSnapshot`` từ JSON gửi lên ở ``POST /api/step``."""
        return cls(
            step_index=int(data["step_index"]),
            frontier_ids=tuple(int(nid) for nid in data["frontier_ids"]),
            nodes=tuple(TreeNode.from_dict(n) for n in data["nodes"]),
            visited=frozenset(Config.from_dict(c) for c in data["visited"]),
            done=bool(data["done"]),
            accepted=bool(data["accepted"]),
            reason=data.get("reason"),
            accepted_node_id=(
                None
                if data.get("accepted_node_id") is None
                else int(data["accepted_node_id"])
            ),
            steps_explored=int(data["steps_explored"]),
            max_stack_reached=int(data["max_stack_reached"]),
        )
