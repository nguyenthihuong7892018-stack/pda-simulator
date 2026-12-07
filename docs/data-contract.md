# Dữ liệu giữa Web UI (TV5) và engine (TV1)

Nguồn chuẩn là engine của TV1 (`pda/model.py`, `pda/loader.py`). UI không sửa engine;
`ui/server.py:to_view()` đổi kết quả của engine sang dạng hiển thị.

## PDA JSON (đầu vào, theo `pda/loader.py`)
```json
{ "name": "a^n b^n", "states": ["q0","q1","q2"],
  "input_alphabet": ["a","b"], "stack_alphabet": ["A","Z"],
  "start_state": "q0", "start_stack": "Z", "accept_states": ["q2"],
  "transitions": [ {"from":"q0","input":"a","pop":"Z","to":"q0","push":["A","Z"]} ] }
```
- `""` là ε ở `input` / `pop`; push ε là mảng rỗng `[]`.
- `push[0]` là đỉnh stack mới.

## Luồng `POST /api/run {pda, input, mode}`
1. `load_pda_from_dict(pda)` → `run(pda, input, mode)` → `RunResult.to_dict()` (TV1).
2. `to_view()` (TV5) đổi sang dạng UI:

```json
{ "accepted": true, "reason": "<reason_detail của engine>", "reason_code": "ACCEPTED_FINAL_STATE",
  "path": [ {"step":0,"node":"n0","state":"q0","remaining":"aabb","stack":["Z"],"via":null} ],
  "tree": { "nodes": [ {"id":"n0","parent":null,"via":null,"state":"q0",
                        "remaining":"aabb","stack":["Z"],"status":"open"} ] } }
```

| UI | Lấy từ engine |
|---|---|
| `remaining` | `remaining_input` |
| `stack` | `stack` (index 0 là đỉnh) |
| `via` | chỉ số của `transition` trong `pda.transitions` |
| `node` (trong path) | id nút trên cây có cùng cấu hình, dò theo `parent_id` |
| `parent` | `parent_id` |
| `status` | `accepted`→`accept`, `active`→`open`, còn lại (`dead`, `pruned_*`)→`dead` |
| `reason` | `reason_detail` |

UI gọi engine 1 lần cho mỗi (PDA, chuỗi, mode); Step/Back chỉ dời con trỏ trên `path`.

## Endpoint khác
- `POST /api/validate {pda}` → `{"ok": true}` hoặc `{"ok": false, "errors": [...]}` (từ `PDAValidationError`).
- `POST /api/diagram {pda}` → `{"dot": "..."}` (`pda/viz.py`).

## Mock
`ui/static/mock.js`: dữ liệu giả dạng UI, dùng khi mở `index.html` trực tiếp (không có server).
Có sẵn: anbn `aabb`, `aab`; wwr `abba`.
