"""Bộ mô phỏng lõi (Core Simulation Engine) cho Automaton đẩy xuống (DPDA & NPDA).
- Duyệt không gian cấu hình theo chiều rộng (**BFS**) cho NPDA theo đúng thứ tự
  khai báo ``pda.transitions`` để đảm bảo kết quả tất định và tìm đường đi ngắn nhất.
- Hỗ trợ đầy đủ 2 chế độ chấp nhận: ``final_state`` và ``empty_stack``.
- Chống vòng lặp ε bằng tập cấu hình bất biến ``visited: set[Config]`` kết hợp
  giới hạn an toàn ``max_steps`` và ``max_stack``.
- Hỗ trợ cả chế độ chạy trọn chuỗi (``run``) lẫn chạy từng tầng BFS (``init_step``,
  ``step``) trả về ``StepSnapshot`` bất biến phục vụ ``Step / Back / Reset``.
"""

from __future__ import annotations

from collections import deque

from pda.model import (
    EPSILON,
    PDA,
    VALID_ACCEPTANCE_MODES,
    AcceptanceMode,
    Config,
    Reason,
    RunResult,
    StepSnapshot,
    TraceStep,
    Transition,
    TreeNode,
)

DEFAULT_MAX_STEPS: int = 1000
DEFAULT_MAX_STACK: int = 200


class Simulator:
    """Bộ mô phỏng PDA sử dụng thuật toán BFS cho cả DPDA và NPDA."""

    def __init__(
        self,
        pda: PDA,
        mode: AcceptanceMode | None = None,
        max_steps: int = DEFAULT_MAX_STEPS,
        max_stack: int = DEFAULT_MAX_STACK,
    ) -> None:
        effective_mode: str = pda.acceptance_mode if mode is None else mode
        if effective_mode not in VALID_ACCEPTANCE_MODES:
            allowed = ", ".join(sorted(VALID_ACCEPTANCE_MODES))
            raise ValueError(
                f"Chế độ chấp nhận {effective_mode!r} không hợp lệ (chỉ chấp nhận: {allowed})."
            )
        if not isinstance(max_steps, int) or isinstance(max_steps, bool) or max_steps < 1:
            raise ValueError(f"max_steps phải là số nguyên dương (>= 1), nhận được: {max_steps!r}.")
        if not isinstance(max_stack, int) or isinstance(max_stack, bool) or max_stack < 1:
            raise ValueError(f"max_stack phải là số nguyên dương (>= 1), nhận được: {max_stack!r}.")

        self.pda: PDA = pda
        self.mode: AcceptanceMode = effective_mode  # type: ignore[assignment]
        self.max_steps: int = max_steps
        self.max_stack: int = max_stack

        self._input_alphabet: frozenset[str] = frozenset(pda.input_alphabet)
        self._accept_states: frozenset[str] = frozenset(pda.accept_states)

        # Lập chỉ mục transition theo trạng thái nguồn, giữ nguyên thứ tự khai báo
        by_state: dict[str, list[Transition]] = {st: [] for st in pda.states}
        for trans in pda.transitions:
            by_state.setdefault(trans.from_state, []).append(trans)
        self._transitions_by_state: dict[str, tuple[Transition, ...]] = {
            st: tuple(trans_list) for st, trans_list in by_state.items()
        }

    def _find_invalid_symbol(self, input_str: str) -> tuple[int, str] | None:
        """Tìm ký tự đầu tiên trong ``input_str`` không thuộc ``pda.input_alphabet``."""
        for idx, ch in enumerate(input_str):
            if ch not in self._input_alphabet:
                return idx, ch
        return None

    def _accept_reason(self) -> str:
        """Trả về mã ``Reason`` tương ứng với chế độ chấp nhận hiện tại."""
        if self.mode == "empty_stack":
            return Reason.ACCEPTED_EMPTY_STACK
        return Reason.ACCEPTED_FINAL_STATE

    def _format_accept_detail(self, node: TreeNode) -> str:
        """Tạo mô tả ngắn gọn khi chuỗi được chấp nhận."""
        if self.mode == "empty_stack":
            return (
                f"Chuỗi được chấp nhận với stack rỗng tại trạng thái "
                f"'{node.config.state}' sau {node.depth} bước."
            )
        return (
            f"Chuỗi được chấp nhận tại trạng thái kết thúc "
            f"'{node.config.state}' sau {node.depth} bước."
        )

    def is_accepting(self, config: Config, input_str: str) -> bool:
        """Kiểm tra ``config`` có thỏa điều kiện chấp nhận ở chế độ hiện tại không."""
        if config.input_index != len(input_str):
            return False
        if self.mode == "empty_stack":
            return len(config.stack) == 0
        return config.state in self._accept_states

    def next_configs(
        self,
        config: Config,
        input_str: str,
    ) -> list[tuple[Config, Transition]]:
        """Sinh toàn bộ cặp ``(next_config, transition)`` hợp lệ từ ``config``.

        Quy ước:
        - Duyệt theo đúng thứ tự khai báo của ``pda.transitions``.
        - Index ``0`` của ``stack`` và ``push_symbols`` là ĐỈNH STACK.
        - ``pop == ""`` không pop (khớp cả khi stack rỗng); ``pop != ""`` yêu cầu
          ``stack[0] == pop`` và loại bỏ đỉnh cũ trước khi ghép ``push_symbols``.
        """
        transitions = self._transitions_by_state.get(config.state, ())
        if not transitions:
            return []

        current_char: str | None = (
            input_str[config.input_index] if config.input_index < len(input_str) else None
        )
        stack_top: str | None = config.stack[0] if config.stack else None

        results: list[tuple[Config, Transition]] = []
        for trans in transitions:
            # 1. Khớp ký tự đầu vào
            if trans.input_symbol == EPSILON:
                next_index = config.input_index
            elif current_char is not None and current_char == trans.input_symbol:
                next_index = config.input_index + 1
            else:
                continue

            # 2. Khớp ký hiệu pop ở đỉnh stack
            if trans.pop_symbol == EPSILON:
                remaining_stack = config.stack
            elif stack_top is not None and stack_top == trans.pop_symbol:
                remaining_stack = config.stack[1:]
            else:
                continue

            # 3. Push chuỗi ký hiệu mới lên đỉnh stack (index 0 là đỉnh)
            next_stack = trans.push_symbols + remaining_stack
            next_cfg = Config(
                state=trans.to_state,
                input_index=next_index,
                stack=next_stack,
            )
            results.append((next_cfg, trans))

        return results

    @staticmethod
    def reconstruct_path(
        nodes: list[TreeNode] | tuple[TreeNode, ...],
        target_node_id: int,
        input_str: str,
    ) -> tuple[TraceStep, ...]:
        """Lần ngược từ ``target_node_id`` theo ``parent_id`` về gốc để dựng ``path``."""
        node_map = {node.id: node for node in nodes}
        chain: list[TreeNode] = []
        curr_id: int | None = target_node_id
        while curr_id is not None:
            node = node_map[curr_id]
            chain.append(node)
            curr_id = node.parent_id
        chain.reverse()
        return tuple(
            TraceStep(
                step=idx,
                config=node.config,
                remaining_input=node.config.remaining_input(input_str),
                transition=node.transition,
            )
            for idx, node in enumerate(chain)
        )

    @staticmethod
    def _pick_representative_node(nodes: list[TreeNode] | tuple[TreeNode, ...]) -> int:
        """Chọn nút tiêu biểu nhất để dựng ``path`` khi chuỗi bị từ chối.

        Ưu tiên nút đã đọc được nhiều ký tự nhất (``input_index`` lớn nhất),
        sau đó tới độ sâu lớn nhất (``depth``), và ưu tiên nút thực sự đạt tới
        thay vì nút bị cắt bỏ do trùng ``visited``.
        """
        best = max(
            nodes,
            key=lambda n: (
                n.status != "pruned_visited",
                n.config.input_index,
                n.depth,
                -n.id,
            ),
        )
        return best.id

    def init_step(self, input_str: str) -> StepSnapshot:
        """Khởi tạo ``StepSnapshot`` ở bước 0 (trước khi mở rộng tầng đầu tiên)."""
        if not isinstance(input_str, str):
            raise TypeError(f"input_str phải có kiểu str, nhận được {type(input_str).__name__}.")

        init_cfg = self.pda.initial_config()
        invalid = self._find_invalid_symbol(input_str)
        if invalid is not None:
            root = TreeNode(
                id=0,
                parent_id=None,
                depth=0,
                config=init_cfg,
                transition=None,
                status="dead",
            )
            return StepSnapshot(
                step_index=0,
                frontier_ids=(0,),
                nodes=(root,),
                visited=frozenset({init_cfg}),
                done=True,
                accepted=False,
                reason=Reason.REJECTED_INVALID_SYMBOL,
                accepted_node_id=None,
                steps_explored=0,
                max_stack_reached=len(init_cfg.stack),
            )

        if self.is_accepting(init_cfg, input_str):
            root = TreeNode(
                id=0,
                parent_id=None,
                depth=0,
                config=init_cfg,
                transition=None,
                status="accepted",
            )
            return StepSnapshot(
                step_index=0,
                frontier_ids=(0,),
                nodes=(root,),
                visited=frozenset({init_cfg}),
                done=True,
                accepted=True,
                reason=self._accept_reason(),
                accepted_node_id=0,
                steps_explored=1,
                max_stack_reached=len(init_cfg.stack),
            )

        root = TreeNode(
            id=0,
            parent_id=None,
            depth=0,
            config=init_cfg,
            transition=None,
            status="active",
        )
        return StepSnapshot(
            step_index=0,
            frontier_ids=(0,),
            nodes=(root,),
            visited=frozenset({init_cfg}),
            done=False,
            accepted=False,
            reason=None,
            accepted_node_id=None,
            steps_explored=0,
            max_stack_reached=len(init_cfg.stack),
        )

    def step(self, snapshot: StepSnapshot, input_str: str) -> StepSnapshot:
        """Tiến đúng 1 tầng BFS từ ``snapshot`` và trả về ``StepSnapshot`` bất biến mới.

        - Nếu ``snapshot.done`` đã là ``True``, trả lại nguyên ``snapshot`` (idempotent).
        - Dừng ngay khi gặp nhánh con đầu tiên thỏa ``is_accepting`` (đường đi ngắn nhất).
        - Không thay đổi ``snapshot`` đầu vào, đảm bảo cơ chế ``Step Back`` hoạt động ``O(1)``.
        """
        if snapshot.done:
            return snapshot

        nodes: list[TreeNode] = list(snapshot.nodes)
        visited: set[Config] = set(snapshot.visited)
        steps_explored: int = snapshot.steps_explored
        max_stack_reached: int = snapshot.max_stack_reached
        next_frontier: list[int] = []
        hit_step_limit = False

        for f_idx, parent_id in enumerate(snapshot.frontier_ids):
            if steps_explored >= self.max_steps:
                hit_step_limit = True
                for rem_id in snapshot.frontier_ids[f_idx:]:
                    rem_node = nodes[rem_id]
                    nodes[rem_id] = TreeNode(
                        id=rem_node.id,
                        parent_id=rem_node.parent_id,
                        depth=rem_node.depth,
                        config=rem_node.config,
                        transition=rem_node.transition,
                        status="pruned_step_limit",
                    )
                break

            parent = nodes[parent_id]
            steps_explored += 1
            candidates = self.next_configs(parent.config, input_str)

            if not candidates:
                nodes[parent_id] = TreeNode(
                    id=parent.id,
                    parent_id=parent.parent_id,
                    depth=parent.depth,
                    config=parent.config,
                    transition=parent.transition,
                    status="dead",
                )
                continue

            for child_cfg, trans in candidates:
                new_id = len(nodes)
                if len(child_cfg.stack) > self.max_stack:
                    nodes.append(
                        TreeNode(
                            id=new_id,
                            parent_id=parent.id,
                            depth=parent.depth + 1,
                            config=child_cfg,
                            transition=trans,
                            status="pruned_stack_limit",
                        )
                    )
                    continue

                if child_cfg in visited:
                    nodes.append(
                        TreeNode(
                            id=new_id,
                            parent_id=parent.id,
                            depth=parent.depth + 1,
                            config=child_cfg,
                            transition=trans,
                            status="pruned_visited",
                        )
                    )
                    continue

                visited.add(child_cfg)
                if len(child_cfg.stack) > max_stack_reached:
                    max_stack_reached = len(child_cfg.stack)

                if self.is_accepting(child_cfg, input_str):
                    nodes.append(
                        TreeNode(
                            id=new_id,
                            parent_id=parent.id,
                            depth=parent.depth + 1,
                            config=child_cfg,
                            transition=trans,
                            status="accepted",
                        )
                    )
                    return StepSnapshot(
                        step_index=snapshot.step_index + 1,
                        frontier_ids=(new_id,),
                        nodes=tuple(nodes),
                        visited=frozenset(visited),
                        done=True,
                        accepted=True,
                        reason=self._accept_reason(),
                        accepted_node_id=new_id,
                        steps_explored=steps_explored,
                        max_stack_reached=max_stack_reached,
                    )

                nodes.append(
                    TreeNode(
                        id=new_id,
                        parent_id=parent.id,
                        depth=parent.depth + 1,
                        config=child_cfg,
                        transition=trans,
                        status="active",
                    )
                )
                next_frontier.append(new_id)

        if hit_step_limit:
            return StepSnapshot(
                step_index=snapshot.step_index + 1,
                frontier_ids=tuple(next_frontier),
                nodes=tuple(nodes),
                visited=frozenset(visited),
                done=True,
                accepted=False,
                reason=Reason.REJECTED_MAX_STEPS,
                accepted_node_id=None,
                steps_explored=steps_explored,
                max_stack_reached=max_stack_reached,
            )

        if not next_frontier:
            hit_stack_limit = any(n.status == "pruned_stack_limit" for n in nodes)
            reason = (
                Reason.REJECTED_MAX_STACK
                if hit_stack_limit
                else Reason.REJECTED_NO_ACCEPTING_PATH
            )
            return StepSnapshot(
                step_index=snapshot.step_index + 1,
                frontier_ids=(),
                nodes=tuple(nodes),
                visited=frozenset(visited),
                done=True,
                accepted=False,
                reason=reason,
                accepted_node_id=None,
                steps_explored=steps_explored,
                max_stack_reached=max_stack_reached,
            )

        return StepSnapshot(
            step_index=snapshot.step_index + 1,
            frontier_ids=tuple(next_frontier),
            nodes=tuple(nodes),
            visited=frozenset(visited),
            done=False,
            accepted=False,
            reason=None,
            accepted_node_id=None,
            steps_explored=steps_explored,
            max_stack_reached=max_stack_reached,
        )

    def run(self, input_str: str) -> RunResult:
        """Chạy mô phỏng trọn chuỗi ``input_str`` bằng BFS và trả về ``RunResult``.

        Dùng hàng đợi ``collections.deque`` và tập ``visited: set[Config]`` cục bộ
        để đạt hiệu năng cao cho kiểm thử fuzzing (1000+ chuỗi ngẫu nhiên), đồng
        thời duy trì thứ tự duyệt giống hệt ``init_step`` + ``step``.
        """
        if not isinstance(input_str, str):
            raise TypeError(f"input_str phải có kiểu str, nhận được {type(input_str).__name__}.")

        init_cfg = self.pda.initial_config()

        # 1. Kiểm tra ký tự lạ trước khi chạy BFS
        invalid = self._find_invalid_symbol(input_str)
        if invalid is not None:
            bad_idx, bad_char = invalid
            root = TreeNode(
                id=0,
                parent_id=None,
                depth=0,
                config=init_cfg,
                transition=None,
                status="dead",
            )
            return RunResult(
                accepted=False,
                reason=Reason.REJECTED_INVALID_SYMBOL,
                reason_detail=(
                    f"Ký tự {bad_char!r} tại vị trí {bad_idx} không thuộc bảng chữ cái "
                    f"đầu vào {list(self.pda.input_alphabet)}."
                ),
                acceptance_mode=self.mode,
                input_str=input_str,
                path=(TraceStep(0, init_cfg, input_str, None),),
                tree=(root,),
                steps_explored=0,
                max_stack_reached=len(init_cfg.stack),
            )

        # 2. Kiểm tra chấp nhận ngay ở bước 0 (VD: chuỗi rỗng "" tại trạng thái bắt đầu)
        if self.is_accepting(init_cfg, input_str):
            root = TreeNode(
                id=0,
                parent_id=None,
                depth=0,
                config=init_cfg,
                transition=None,
                status="accepted",
            )
            return RunResult(
                accepted=True,
                reason=self._accept_reason(),
                reason_detail=self._format_accept_detail(root),
                acceptance_mode=self.mode,
                input_str=input_str,
                path=(TraceStep(0, init_cfg, input_str, None),),
                tree=(root,),
                steps_explored=1,
                max_stack_reached=len(init_cfg.stack),
            )

        # 3. Khởi tạo BFS
        root = TreeNode(
            id=0,
            parent_id=None,
            depth=0,
            config=init_cfg,
            transition=None,
            status="active",
        )
        nodes: list[TreeNode] = [root]
        queue: deque[int] = deque([0])
        visited: set[Config] = {init_cfg}
        steps_explored = 0
        max_stack_reached = len(init_cfg.stack)
        hit_step_limit = False
        hit_stack_limit = False

        while queue:
            if steps_explored >= self.max_steps:
                hit_step_limit = True
                while queue:
                    rem_id = queue.popleft()
                    rem_node = nodes[rem_id]
                    nodes[rem_id] = TreeNode(
                        id=rem_node.id,
                        parent_id=rem_node.parent_id,
                        depth=rem_node.depth,
                        config=rem_node.config,
                        transition=rem_node.transition,
                        status="pruned_step_limit",
                    )
                break

            parent_id = queue.popleft()
            parent = nodes[parent_id]
            steps_explored += 1

            candidates = self.next_configs(parent.config, input_str)
            if not candidates:
                nodes[parent_id] = TreeNode(
                    id=parent.id,
                    parent_id=parent.parent_id,
                    depth=parent.depth,
                    config=parent.config,
                    transition=parent.transition,
                    status="dead",
                )
                continue

            for child_cfg, trans in candidates:
                new_id = len(nodes)

                if len(child_cfg.stack) > self.max_stack:
                    hit_stack_limit = True
                    nodes.append(
                        TreeNode(
                            id=new_id,
                            parent_id=parent.id,
                            depth=parent.depth + 1,
                            config=child_cfg,
                            transition=trans,
                            status="pruned_stack_limit",
                        )
                    )
                    continue

                if child_cfg in visited:
                    nodes.append(
                        TreeNode(
                            id=new_id,
                            parent_id=parent.id,
                            depth=parent.depth + 1,
                            config=child_cfg,
                            transition=trans,
                            status="pruned_visited",
                        )
                    )
                    continue

                visited.add(child_cfg)
                if len(child_cfg.stack) > max_stack_reached:
                    max_stack_reached = len(child_cfg.stack)

                if self.is_accepting(child_cfg, input_str):
                    acc_node = TreeNode(
                        id=new_id,
                        parent_id=parent.id,
                        depth=parent.depth + 1,
                        config=child_cfg,
                        transition=trans,
                        status="accepted",
                    )
                    nodes.append(acc_node)
                    path = self.reconstruct_path(nodes, new_id, input_str)
                    return RunResult(
                        accepted=True,
                        reason=self._accept_reason(),
                        reason_detail=self._format_accept_detail(acc_node),
                        acceptance_mode=self.mode,
                        input_str=input_str,
                        path=path,
                        tree=tuple(nodes),
                        steps_explored=steps_explored,
                        max_stack_reached=max_stack_reached,
                    )

                nodes.append(
                    TreeNode(
                        id=new_id,
                        parent_id=parent.id,
                        depth=parent.depth + 1,
                        config=child_cfg,
                        transition=trans,
                        status="active",
                    )
                )
                queue.append(new_id)

        # 4. Không có nhánh chấp nhận -> xác định lý do theo thứ tự ưu tiên chuẩn
        if hit_step_limit:
            reason = Reason.REJECTED_MAX_STEPS
            reason_detail = (
                f"Đạt giới hạn tối đa max_steps={self.max_steps} cấu hình "
                f"mà chưa tìm thấy nhánh chấp nhận."
            )
        elif hit_stack_limit:
            reason = Reason.REJECTED_MAX_STACK
            reason_detail = (
                f"Một số nhánh vượt giới hạn chiều cao stack max_stack={self.max_stack} "
                f"và không tồn tại nhánh chấp nhận."
            )
        else:
            reason = Reason.REJECTED_NO_ACCEPTING_PATH
            reason_detail = (
                f"Đã duyệt toàn bộ {steps_explored} cấu hình khả dĩ nhưng "
                f"không tồn tại nhánh chấp nhận chuỗi."
            )

        rep_id = self._pick_representative_node(nodes)
        path = self.reconstruct_path(nodes, rep_id, input_str)
        return RunResult(
            accepted=False,
            reason=reason,
            reason_detail=reason_detail,
            acceptance_mode=self.mode,
            input_str=input_str,
            path=path,
            tree=tuple(nodes),
            steps_explored=steps_explored,
            max_stack_reached=max_stack_reached,
        )


def next_configs(
    pda: PDA,
    config: Config,
    input_str: str,
) -> list[tuple[Config, Transition]]:
    """Hàm tiện ích mức module gọi ``Simulator(pda).next_configs(config, input_str)``."""
    return Simulator(pda).next_configs(config, input_str)


def step(
    pda: PDA,
    snapshot: StepSnapshot,
    input_str: str,
    mode: AcceptanceMode | None = None,
    max_steps: int = DEFAULT_MAX_STEPS,
    max_stack: int = DEFAULT_MAX_STACK,
) -> StepSnapshot:
    """Hàm tiện ích mức module chạy tiến 1 tầng BFS từ ``snapshot``."""
    return Simulator(
        pda,
        mode=mode,
        max_steps=max_steps,
        max_stack=max_stack,
    ).step(snapshot, input_str)


def run(
    pda: PDA,
    input_str: str,
    mode: AcceptanceMode | None = None,
    max_steps: int = DEFAULT_MAX_STEPS,
    max_stack: int = DEFAULT_MAX_STACK,
) -> RunResult:
    """Hàm tiện ích mức module chạy mô phỏng trọn chuỗi ``input_str`` trên ``pda``."""
    return Simulator(
        pda,
        mode=mode,
        max_steps=max_steps,
        max_stack=max_stack,
    ).run(input_str)
