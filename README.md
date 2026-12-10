# PDA Simulator — Bộ mô phỏng Pushdown Automaton

> **Tiểu luận cuối kỳ môn Ngôn ngữ hình thức** — **Đề tài T4: Pushdown Automaton (PDA)**  
> Thực hiện: **Nhóm 5**

**PDA Simulator** là công cụ mô phỏng, phân tích và trực quan hóa **Automaton đẩy xuống (Pushdown Automaton — DPDA & NPDA)** được nhóm tự cài đặt hoàn toàn bằng **Python thuần (Standard Library)**, kèm giao diện dòng lệnh (**CLI**), giao diện web chạy hoàn toàn **offline (Web UI)**, bộ ví dụ đối chiếu với **JFLAP** và hệ thống kiểm thử tự động.

---

## 1. Tính năng chính

- **Mô phỏng cả DPDA và NPDA bằng thuật toán BFS** (`pda/simulator.py`):
  - Tự động phát hiện và cắt nhánh lặp $\varepsilon$-move (bằng tập `visited`).
  - Bảo vệ chống phình vô hạn bằng giới hạn `max_steps` (mặc định `1000`) và `max_stack` (mặc định `200`).
  - Hỗ trợ đầy đủ cả **2 chế độ chấp nhận**: theo trạng thái kết thúc (`final_state`) và theo ngăn xếp rỗng (`empty_stack`), có thể ghi đè chế độ khi chạy.
  - Hỗ trợ **chạy từng bước (step-by-step)** và chạy toàn bộ có ghi lại đường đi (`path`) lẫn cây cấu hình (`tree`).
- **Kiểm tra & nạp mô hình PDA từ JSON** (`pda/loader.py`, `pda/model.py`):
  - Biểu diễn chuẩn bộ 7 hình thức $M = (Q, \Sigma, \Gamma, \delta, q_0, Z_0, F)$ với các đối tượng bất biến (`frozen dataclass`).
  - Kiểm tra đầy đủ lỗi cú pháp và ràng buộc logic của file JSON, trả về danh sách lỗi chi tiết.
- **Phân tích cấu trúc PDA** (`pda/analysis.py`):
  - Tự động phân loại **DPDA** hay **NPDA**, chỉ rõ từng cặp luật chuyển gây xung đột (xung đột ký hiệu hoặc xung đột $\varepsilon$-move).
  - Phát hiện các trạng thái không thể tới được (*unreachable states*) từ $q_0$.
- **Chuyển đổi Văn phạm phi ngữ cảnh CFG sang PDA** (`pda/cfg_to_pda.py`):
  - Đọc file văn phạm `.cfg`, chuyển đổi theo thuật toán chuẩn sang PDA 1 trạng thái chấp nhận theo ngăn xếp rỗng, phát hiện và cảnh báo đệ quy trái (*left recursion*).
- **Bảng vết (Trace), cây cấu hình & xuất báo cáo** (`pda/trace.py`, `pda/viz.py`):
  - Hiển thị bảng trace từng bước (`step | state | remaining input | stack | transition`) và cây cấu hình dạng văn bản.
  - Xuất trace ra file `.md` (Markdown) hoặc `.csv`; xuất sơ đồ trạng thái dạng Graphviz `.dot` / `.svg`.
- **Giao diện Web trực quan (chạy 100% offline)** (`ui/`):
  - Hiển thị đồng thời băng đầu vào (input tape), ngăn xếp (stack), sơ đồ trạng thái highlight động, cây cấu hình NPDA và bảng trace.
  - Cho phép chọn các PDA mẫu trong `examples/`, mở/kéo–thả file `.json` từ máy hoặc dán trực tiếp JSON để kiểm tra và chạy.

---

## 2. Yêu cầu môi trường & Cài đặt

### Yêu cầu
- **Python 3.10 trở lên** (đã kiểm thử ổn định trên Python 3.11 và 3.14).
- **Không cần cài thư viện ngoài** để chạy Core Engine, CLI và Web UI (100% sử dụng thư viện chuẩn của Python; tài nguyên Web UI như `viz-standalone.js` và font chữ đã đóng gói sẵn trong `ui/static/vendor/`).

### Cài đặt thư viện kiểm thử (tùy chọn, dùng để chạy `pytest`)

```bash
pip install -r requirements.txt
```

> **Ghi chú tùy chọn:**
> - Nếu muốn xuất trực tiếp sơ đồ sang `.svg` bằng `python3 -m pda.viz ... -o out.svg`, cài thêm `pip install graphviz` và phần mềm Graphviz hệ thống (`brew install graphviz` trên macOS / `apt install graphviz` trên Linux).
> - Nếu muốn chạy kiểm thử giao diện tự động (`tests_ui/test_ui.py`), cài thêm `pip install playwright && playwright install chromium`.

---

## 3. Hướng dẫn chạy chương trình

Di chuyển vào thư mục gốc của dự án trước khi chạy các lệnh bên dưới:

```bash
cd pda-simulator-main
```

### 3.1. Chạy giao diện Web UI (khuyến nghị khi demo)

```bash
python3 ui/server.py
```

Sau đó mở trình duyệt tại địa chỉ: **http://localhost:8000** (có thể đổi cổng bằng `python3 ui/server.py 8080`).

- Chọn ngôn ngữ mẫu trong mục **Ngôn ngữ**, nhập chuỗi đầu vào (để trống nếu muốn thử chuỗi rỗng $\varepsilon$), chọn chế độ `final_state` hoặc `empty_stack`.
- Dùng nút **Step / Back / Run / Reset** hoặc phím mũi tên **`←` / `→`** trên bàn phím để duyệt từng bước; bấm vào bất kỳ dòng nào trong bảng trace để nhảy tới bước đó.
- Có thể bấm **Mở file .json**, **kéo–thả file `.json`** trực tiếp vào trang, hoặc bấm **Dán PDA JSON** để thử PDA tự định nghĩa.
- Xem thêm chi tiết kỹ thuật giao diện tại [README_UI.md](README_UI.md) và [docs/data-contract.md](docs/data-contract.md).

### 3.2. Chạy trên dòng lệnh (CLI)

**Mô phỏng chuỗi và in bảng trace:**
```bash
python3 cli.py examples/anbn.json aabb --trace
```

**Chạy từng bước tương tác (`Enter`: bước tiếp, `a`: chạy hết, `q`: thoát):**
```bash
python3 cli.py examples/anbn.json aabb --step
```

**Mô phỏng NPDA và in cây cấu hình không tất định:**
```bash
python3 cli.py examples/wwr.json abba --tree
```

**Thử chuỗi rỗng $\varepsilon$, ghi đè chế độ chấp nhận và giới hạn tìm kiếm:**
```bash
python3 cli.py examples/anbn.json "" --mode final_state
python3 cli.py examples/anbn_empty_stack.json aabb --mode empty_stack --maxsteps 500 --max-stack 100
```

**Xuất bảng trace ra Markdown hoặc CSV:**
```bash
python3 cli.py examples/balanced.json "({[]})" --export trace_balanced.md
python3 cli.py examples/anbn.json aabb --export trace_anbn.csv
```

**Kiểm tra PDA có phải DPDA hay NPDA & tìm trạng thái không tới được:**
```bash
python3 cli.py --check-dpda examples/anbn.json
python3 cli.py --check-dpda examples/wwr.json
```

**Chuyển đổi văn phạm CFG sang PDA (có thể xuất JSON và chạy thử ngay):**
```bash
python3 cli.py --from-cfg examples/grammars/anbn.cfg --run aabb --trace
python3 cli.py --from-cfg examples/grammars/wwr.cfg --out wwr_from_cfg.json --run abba
```

**Xuất sơ đồ trạng thái PDA ra Graphviz DOT (hoặc SVG):**
```bash
python3 -m pda.viz examples/anbn.json -o anbn.dot
```

Xem đầy đủ các cờ dòng lệnh bằng:
```bash
python3 cli.py --help
```

---

## 4. Bộ ngôn ngữ mẫu, văn phạm CFG & đối chứng JFLAP

Dự án cung cấp **5 ngôn ngữ phi ngữ cảnh kinh điển** (gồm 9 file PDA JSON cho cả chế độ `final_state` và `empty_stack`), **4 văn phạm CFG** và **5 file JFLAP (`.jff`)** để đối chứng kết quả:

| Ngôn ngữ | Mô tả hình thức | Loại PDA | File JSON mẫu (`examples/`) | CFG (`examples/grammars/`) | JFLAP (`jflap/`) |
|---|---|---|---|---|---|
| `anbn` | $\{a^n b^n \mid n \ge 0\}$ | DPDA | `anbn.json`, `anbn_empty_stack.json` | `anbn.cfg` | `anbn.jff` |
| `anb2n` | $\{a^n b^{2n} \mid n \ge 0\}$ | DPDA | `anb2n.json`, `anb2n_empty_stack.json` | `anb2n.cfg` | `anb2n.jff` |
| `wwr` | $\{w w^R \mid w \in \{a, b\}^*\}$ | NPDA | `wwr.json`, `wwr_empty_stack.json` | `wwr.cfg` | `wwr.jff` |
| `balanced` | Chuỗi ngoặc cân bằng `()`, `[]`, `{}` | DPDA | `balanced.json`, `balanced_empty_stack.json` | `balanced.cfg` | `balanced.jff` |
| `equal_ab` | $\{w \in \{a, b\}^* \mid \#_a(w) = \#_b(w)\}$ | DPDA | `equal_ab.json` | — | `equal_ab.jff` |

---

## 5. Định dạng file PDA JSON

Mỗi PDA được khai báo bằng một file JSON theo chuẩn trong [docs/data-contract.md](docs/data-contract.md):

```json
{
  "name": "a^n b^n",
  "description": "DPDA chấp nhận ngôn ngữ { a^n b^n | n >= 0 }",
  "states": ["q0", "q1", "q2", "q3"],
  "input_alphabet": ["a", "b"],
  "stack_alphabet": ["Z", "A"],
  "start_state": "q0",
  "start_stack": "Z",
  "accept_states": ["q0", "q3"],
  "acceptance_mode": "final_state",
  "transitions": [
    { "from": "q0", "input": "a", "pop": "Z", "to": "q1", "push": ["A", "Z"] },
    { "from": "q1", "input": "a", "pop": "A", "to": "q1", "push": ["A", "A"] },
    { "from": "q1", "input": "b", "pop": "A", "to": "q2", "push": [] },
    { "from": "q2", "input": "b", "pop": "A", "to": "q2", "push": [] },
    { "from": "q2", "input": "",  "pop": "Z", "to": "q3", "push": ["Z"] }
  ]
}
```

**Quy ước quan trọng:**
- Ký hiệu rỗng $\varepsilon$ ở `input` và `pop` được biểu diễn bằng chuỗi rỗng `""`.
- Trường `push` là mảng các ký hiệu ngăn xếp; **phần tử đầu tiên `push[0]` nằm ở đỉnh ngăn xếp mới**; đẩy $\varepsilon$ (chỉ pop) biểu diễn bằng mảng rỗng `[]`.

---

## 6. Kiểm thử (Testing)

### Chạy kiểm tra kết nối nhanh (không cần cài `pytest`)
```bash
python3 test_quick.py
```

### Chạy toàn bộ bộ kiểm thử tự động (Unit, Language Cases, Edge Cases, Fuzzing 5.000 chuỗi)
```bash
python3 -m pytest tests -v
```

### Chạy từng nhóm kiểm thử riêng lẻ
```bash
python3 -m pytest tests/test_model_loader.py -v   # Kiểm tra model & validate JSON
python3 -m pytest tests/test_simulator.py -v      # Kiểm tra động cơ mô phỏng BFS
python3 -m pytest tests/test_languages.py -v      # Đối chiếu 75 test case JSON với 5 oracle độc lập
python3 -m pytest tests/test_edge_cases.py -v     # Kiểm tra các trường hợp biên (ε, underflow, max_steps...)
python3 -m pytest tests/test_fuzz.py -v           # Fuzz testing 5.000 chuỗi ngẫu nhiên (Hypothesis)
python3 -m pytest tests/test_analysis.py -v       # Kiểm tra phân tích DPDA/NPDA & unreachable states
python3 -m pytest tests/test_cfg_to_pda.py -v     # Kiểm tra chuyển đổi CFG -> PDA & đệ quy trái
python3 -m pytest tests/test_trace.py -v          # Kiểm tra bảng trace, cây cấu hình & xuất MD/CSV
python3 -m pytest tests/test_viz.py -v            # Kiểm tra xuất sơ đồ Graphviz DOT/SVG
python3 -m pytest tests/test_cli.py -v            # Kiểm tra các cờ và luồng xử lý của CLI
```

### In bảng thống kê 75 test case tĩnh
```bash
python3 tests/report_table.py
```

### Chạy kiểm thử Web UI bằng Playwright (tùy chọn)
```bash
# Terminal 1: khởi chạy server
python3 ui/server.py

# Terminal 2: chạy test giao diện
python3 -m pytest tests_ui/test_ui.py -v
```

---

## 7. Cấu trúc thư mục

```text
pda-simulator-main/
├── cli.py                        # Giao diện dòng lệnh (CLI)
├── requirements.txt              # Danh sách thư viện Python cho kiểm thử & tùy chọn
├── test_quick.py                 # Smoke test kiểm tra nhanh toàn bộ hệ thống
├── README.md                     # Tài liệu hướng dẫn cài đặt và sử dụng
├── README_UI.md                  # Tài liệu kỹ thuật riêng cho phần Web UI
├── docs/
│   └── data-contract.md          # Hợp đồng dữ liệu JSON giữa Core Engine và Web UI
├── pda/                          # Package chính (100% Python Standard Library)
│   ├── __init__.py               # Public API của thư viện pda
│   ├── model.py                  # Cấu trúc dữ liệu PDA, Config, Transition, RunResult...
│   ├── loader.py                 # Đọc và kiểm tra hợp lệ file PDA JSON
│   ├── simulator.py              # Động cơ mô phỏng DPDA/NPDA bằng BFS & step-by-step
│   ├── trace.py                  # Định dạng bảng trace, cây cấu hình, xuất MD/CSV
│   ├── analysis.py               # Kiểm tra tính tất định (DPDA/NPDA) & trạng thái không tới được
│   ├── cfg_to_pda.py             # Chuyển đổi CFG -> PDA và phát hiện đệ quy trái
│   └── viz.py                    # Sinh mã Graphviz DOT / SVG cho sơ đồ trạng thái
├── examples/                     # 9 file PDA mẫu cho 5 ngôn ngữ + văn phạm CFG
│   ├── *.json                    # Các PDA mẫu (final_state & empty_stack)
│   └── grammars/*.cfg            # 4 file văn phạm phi ngữ cảnh mẫu
├── jflap/                        # 5 file .jff đối chứng trên JFLAP
├── ui/                           # Giao diện Web UI chạy offline
│   ├── server.py                 # HTTP server & REST API (/api/health, /api/examples, /api/run...)
│   └── static/                   # HTML, CSS, JS, mock.js và thư viện offline (vendor/)
├── tests/                        # Bộ kiểm thử tự động (pytest + Hypothesis)
│   ├── cases/*.json              # 75 test case phân loại ACCEPT / REJECT cho 5 ngôn ngữ
│   ├── oracles.py                # 5 hàm đối chiếu độc lập (oracle)
│   ├── conftest.py               # Fixtures dùng chung cho pytest
│   ├── report_table.py           # Script xuất bảng thống kê test case
│   └── test_*.py                 # 10 file kiểm thử unit, integration, edge case và fuzzing
└── tests_ui/
    └── test_ui.py                # Kiểm thử giao diện tự động (Playwright)
```

---

## 8. Phân tách phần tự cài đặt & thư viện sử dụng

- **Nhóm tự cài đặt 100% (chỉ dùng Python Standard Library):** toàn bộ lõi mô phỏng PDA (`pda/model.py`, `pda/loader.py`, `pda/simulator.py`), phân tích DPDA/NPDA (`pda/analysis.py`), chuyển đổi CFG → PDA (`pda/cfg_to_pda.py`), định dạng/xuất trace (`pda/trace.py`), sinh mã Graphviz DOT (`pda/viz.py`), giao diện dòng lệnh (`cli.py`) và HTTP server (`ui/server.py`).
- **Thư viện / công cụ hỗ trợ:**
  - `viz-standalone.js` (đóng gói offline trong `ui/static/vendor/`): chỉ dùng để vẽ đồ thị SVG từ chuỗi DOT do `pda/viz.py` sinh ra trên trình duyệt.
  - `pytest` & `hypothesis`: dùng cho khung chạy kiểm thử tự động và sinh chuỗi kiểm thử ngẫu nhiên (fuzzing).
  - `JFLAP`: chỉ dùng làm công cụ đối chứng độc lập cho 5 mô hình PDA trong `jflap/`.
  - `graphviz` (tùy chọn) & `playwright` (tùy chọn): xuất file ảnh SVG tĩnh cho báo cáo và kiểm thử giao diện tự động.
