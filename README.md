# PDA Simulator (Đề T4)

Trình mô phỏng **Pushdown Automaton (PDA)** — hỗ trợ cả DPDA và NPDA (duyệt BFS), hai chế độ chấp nhận
(`final_state`, `empty_stack`), bảng trace, cây cấu hình không tất định, kiểm tra DPDA và chuyển văn phạm
CFG → PDA. Mọi lệnh chạy từ **thư mục gốc** `pda-simulator/`.

## 1. Yêu cầu & cài đặt

- Python **3.11+**, mã hóa UTF-8.
- Lõi mô phỏng, CLI, trace, phân tích, CFG→PDA chỉ dùng **thư viện chuẩn Python** (không cần cài thêm).
- Thư viện chỉ dành cho kiểm thử / giao diện (xem `requirements.txt`): `pytest`, `pytest-cov`, `hypothesis`,
  `graphviz`, `fastapi`/`uvicorn` hoặc `flask`.

```bash
git clone <repo-url> pda-simulator && cd pda-simulator
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python cli.py --help               # kiểm tra cài đặt
```

## 2. Chạy nhanh (30 giây)

```bash
python cli.py examples/anbn.json aabb --trace      # ACCEPT + bảng trace
python cli.py examples/anbn.json aab               # REJECT + lý do
python cli.py examples/wwr.json abba --tree        # cây nhánh không tất định
python cli.py --check-dpda examples/wwr.json       # wwR là NPDA, chỉ rõ transition xung đột
python cli.py --from-cfg examples/grammars/anbn.cfg --run aabb --trace   # CFG → PDA rồi chạy
```

## 3. Cú pháp CLI

```text
python cli.py <pda.json> <input> [--step] [--trace] [--tree]
              [--mode final_state|empty_stack] [--maxsteps N] [--max-stack N]
              [--export out.md|out.csv]
python cli.py --check-dpda <pda.json>
python cli.py --from-cfg <file.cfg> [--out pda.json] [--run <input>]
```

| Tham số | Ý nghĩa |
|---|---|
| `<pda.json>` | File PDA theo hợp đồng dữ liệu v1.0 (`examples/*.json`). |
| `<input>` | Chuỗi đầu vào. **Chuỗi rỗng ε truyền bằng `""`.** |
| `--step` | Chạy từng bước: `Enter` = bước tiếp, `a` = chạy hết, `q` = thoát. Nếu stdin không phải terminal (pipe/CI) thì tự chạy hết. |
| `--trace` | In bảng 5 cột `step \| state \| remaining input \| stack \| transition`. Nếu REJECT, in đường đi sâu nhất. |
| `--tree` | In cây cấu hình BFS, gắn nhãn `[ACCEPTED] [DEAD] [VISITED] [STACK_LIMIT] [STEP_LIMIT]`. Cây lớn được rút gọn còn 500 nút khi in ra màn hình (file `--export` luôn đầy đủ). |
| `--mode` | Ghi đè `acceptance_mode` trong file PDA. |
| `--maxsteps N` (hoặc `--max-steps`) | Giới hạn số cấu hình mở rộng, mặc định 1000. |
| `--max-stack N` | Giới hạn chiều cao stack, mặc định 200. |
| `--export FILE` | Xuất trace ra Markdown (`.md`: tóm tắt + bảng + cây) hoặc CSV (`.csv`). Tự tạo thư mục cha nếu chưa có. |
| `--check-dpda FILE` | Kiểm tra PDA có tất định không; liệt kê cặp transition xung đột và trạng thái không tới được. |
| `--from-cfg FILE` | Chuyển văn phạm `.cfg` sang PDA (chấp nhận bằng stack rỗng). `--out` ghi PDA ra JSON; `--run` chạy thử ngay (dùng được kèm `--trace/--tree/--export/--mode`). |

**Mã thoát:** `0` khi chạy hợp lệ (kể cả kết quả REJECT) · `2` khi lỗi file / validation / tham số.

### Ví dụ đầu ra

```text
$ python cli.py examples/anbn.json aabb --trace
PDA      : a^n b^n
Chuỗi    : "aabb"
Chế độ   : final_state
Kết quả  : ✔ ACCEPT (ACCEPTED_FINAL_STATE)
...
── Bảng trace ──
step | state | remaining input | stack | transition
-----+-------+-----------------+-------+-----------
0    | q0    | aabb            | Z     | —
1    | q1    | abb             | A Z   | a, Z → AZ
2    | q1    | bb              | A A Z | a, A → AA
3    | q2    | b               | A Z   | b, A → ε
4    | q2    | ε               | Z     | b, A → ε
5    | q3    | ε               | Z     | ε, Z → Z
```

Stack in từ **đỉnh xuống đáy** (`A A Z` nghĩa là `A` ở đỉnh); ε xuất hiện khi chuỗi còn lại hoặc stack rỗng.

```text
$ python cli.py examples/anbn.json aab --tree
#0 (q0, aab, Z)
└── #1 (q1, ab, A Z)  via a, Z → AZ
    └── #2 (q1, b, A A Z)  via a, A → AA
        └── #3 (q2, ε, A Z)  via b, A → ε  [DEAD]
```

```text
$ python cli.py --check-dpda examples/wwr.json
PDA: w w^R
Kết luận: KHÔNG TẤT ĐỊNH (NPDA) — phát hiện 2 cặp xung đột:
  1. [epsilon_conflict] xung đột ε
       t1: q0 --a, ε → A--> q0
       t2: q0 --ε, ε → ε--> q1
       ...
```

## 4. Kiểm tra DPDA (`pda/analysis.py`)

Hai transition khác nhau **cùng trạng thái nguồn** và có ký hiệu pop *chồng lấn* (bằng nhau, hoặc một bên là `""` —
không pop nên khớp mọi đỉnh stack) bị coi là xung đột:

| Loại | Điều kiện | Ý nghĩa |
|---|---|---|
| `symbol_conflict` | Cùng ký hiệu input (kể cả cùng là ε) | Cùng `(state, input, đỉnh stack)` có ≥ 2 lựa chọn. |
| `epsilon_conflict` | Một bên đọc ký tự, bên kia là ε | Máy có thể "đọc" hoặc "không đọc". |

Không có xung đột nào ⇒ **DPDA**. Transition trùng y hệt không bị tính là xung đột. Trạng thái "không tới được" tính
bằng BFS trên đồ thị transition từ `start_state`. API cho Web UI: `analyze_pda(pda).to_dict()`.

## 5. Chuyển CFG → PDA (`pda/cfg_to_pda.py`)

Cú pháp `.cfg`:

```text
# Dòng bắt đầu bằng # là chú thích
S -> a S b | eps          # eps hoặc ε là ký hiệu rỗng; "→" cũng dùng được thay "->"
```

- Các ký hiệu ở vế phải **cách nhau bằng khoảng trắng**; các vế phải ngăn cách bằng `|`.
- Ký hiệu bắt đầu là vế trái của dòng luật **đầu tiên**.
- Ký hiệu nào xuất hiện ở vế trái là non-terminal, còn lại là terminal. Terminal phải là **1 ký tự** (do bảng chữ cái
  đầu vào của PDA là ký tự đơn).

Thuật toán (PDA một trạng thái `q`, `acceptance_mode = "empty_stack"`, stack ban đầu chứa ký hiệu bắt đầu):

- Mỗi luật `A -> X1 … Xk` ⇒ transition `(q, ε, A) → (q, X1 … Xk)` (`X1` ở đỉnh stack; `A -> ε` đẩy mảng rỗng).
- Mỗi terminal `a` ⇒ transition `(q, a, a) → (q, ε)`.

> ⚠ **Đệ quy trái** (vd `E -> E + T`): mô phỏng top-down làm stack phình mãi nên có thể chạm `max_steps/max_stack` dù
> chuỗi thuộc ngôn ngữ. CLI sẽ cảnh báo; hãy khử đệ quy trái (vd `E -> T R`, `R -> + T R | eps`) hoặc tăng giới hạn.

## 6. Cấu trúc phần TV2 trong dự án

```text
cli.py                  # giao diện dòng lệnh (hàm main(argv) có thể gọi từ test)
pda/trace.py            # bảng trace, cây cấu hình, xuất Markdown/CSV
pda/analysis.py         # kiểm tra DPDA, trạng thái không tới được
pda/cfg_to_pda.py       # parser .cfg, CFG → PDA, phát hiện đệ quy trái
tests/test_trace.py  tests/test_analysis.py  tests/test_cfg_to_pda.py  tests/test_cli.py
```

## 7. Chạy kiểm thử

```bash
pytest -q                                              # toàn bộ test
pytest --cov=pda --cov-report=term-missing --cov-fail-under=90
```

## 8. Xử lý sự cố

| Triệu chứng | Cách xử lý |
|---|---|
| Ký tự `ε`, `→`, `✔` bị lỗi trên Windows | CLI đã tự đặt UTF-8; nếu vẫn lỗi, chạy `chcp 65001` hoặc dùng Windows Terminal. |
| Truyền chuỗi rỗng bị báo "thiếu `<input>`" | Dùng `""` (cmd, bash, PowerShell 7). Với **PowerShell 5.1** dùng `'""'`. |
| `Lỗi: file PDA không hợp lệ` | Đọc danh sách lỗi liệt kê bên dưới; đối chiếu với schema ở hợp đồng dữ liệu (mục 3). |
| REJECT với lý do `REJECTED_MAX_STEPS`/`MAX_STACK` | PDA có vòng ε hoặc văn phạm đệ quy trái; tăng `--maxsteps`/`--max-stack` hoặc sửa PDA. |
| Chuỗi có ký tự bắt đầu bằng `-` bị hiểu là cờ | Thêm `--` trước tham số vị trí: `python cli.py -- pda.json -ab`. |
