from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

from pda.analysis import analyze_pda, format_analysis_report
from pda.cfg_to_pda import CFGError, cfg_to_pda, find_left_recursive, load_cfg
from pda.loader import PDAValidationError, load_pda
from pda.model import PDA, StepSnapshot
from pda.simulator import DEFAULT_MAX_STACK, DEFAULT_MAX_STEPS, Simulator
from pda.trace import (
    export_trace_csv,
    export_trace_markdown,
    format_config,
    format_config_tree,
    format_trace_table,
)

EXIT_OK = 0
EXIT_ERROR = 2


class CLIError(Exception):
    """Lỗi người dùng (đường dẫn, tham số, file sai); main() chuyển thành exit code 2."""


# --------------------------------------------------------------------------- #
# Tiện ích hiển thị
# --------------------------------------------------------------------------- #
def _use_color() -> bool:
    return sys.stdout.isatty() and not os.environ.get("NO_COLOR")


def _paint(text: str, code: str) -> str:
    return f"\033[{code}m{text}\033[0m" if _use_color() else text


def _verdict_line(accepted: bool, reason: str) -> str:
    if accepted:
        return _paint(f"✔ ACCEPT ({reason})", "1;32")
    return _paint(f"✘ REJECT ({reason})", "1;31")


def _quote(input_str: str) -> str:
    return f'"{input_str}"' if input_str else '"" (ε)'


def _print_header(pda: PDA, input_str: str, mode: str) -> None:
    print(f"PDA      : {pda.name}")
    print(f"Chuỗi    : {_quote(input_str)}")
    print(f"Chế độ   : {mode}")


# --------------------------------------------------------------------------- #
# Xây parser
# --------------------------------------------------------------------------- #
def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="cli.py",
        description="PDA Simulator — mô phỏng Pushdown Automaton (DPDA/NPDA) trên dòng lệnh.",
        epilog=(
            "Ví dụ:\n"
            "  python cli.py examples/anbn.json aabb --trace\n"
            "  python cli.py examples/wwr.json abba --tree\n"
            '  python cli.py examples/anbn.json "" --mode final_state   # chuỗi rỗng\n'
            "  python cli.py --check-dpda examples/wwr.json\n"
            "  python cli.py --from-cfg examples/grammars/anbn.cfg --run aabb --trace"
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    p.add_argument("pda", nargs="?", metavar="pda.json", help="file PDA (JSON) theo hợp đồng dữ liệu")
    p.add_argument("input", nargs="?", metavar="input", help='chuỗi đầu vào (dùng "" cho chuỗi rỗng)')
    p.add_argument("--step", action="store_true", help="chạy từng bước (Enter = tiếp, a = chạy hết, q = thoát)")
    p.add_argument("--trace", action="store_true", help="in bảng trace: step | state | remaining input | stack | transition")
    p.add_argument("--tree", action="store_true", help="in cây cấu hình không tất định")
    p.add_argument("--mode", choices=("final_state", "empty_stack"), default=None,
                   help="ghi đè chế độ chấp nhận của file PDA")
    p.add_argument("--maxsteps", "--max-steps", dest="max_steps", type=int, default=DEFAULT_MAX_STEPS, metavar="N",
                   help="giới hạn số bước mở rộng BFS (mặc định 1000)")
    p.add_argument("--max-stack", dest="max_stack", type=int, default=DEFAULT_MAX_STACK, metavar="N",
                   help="giới hạn chiều cao stack (mặc định 200)")
    p.add_argument("--export", metavar="FILE", help="xuất trace ra .md hoặc .csv")
    p.add_argument("--check-dpda", metavar="pda.json", help="kiểm tra PDA có tất định (DPDA) không")
    p.add_argument("--from-cfg", metavar="file.cfg", help="chuyển văn phạm CFG sang PDA")
    p.add_argument("--out", metavar="pda.json", help="(với --from-cfg) ghi PDA sinh ra ra file JSON")
    p.add_argument("--run", metavar="input", default=None,
                   help="(với --from-cfg) chạy PDA vừa sinh trên chuỗi này")
    return p


# --------------------------------------------------------------------------- #
# Các chức năng
# --------------------------------------------------------------------------- #
def _validate_args(args: argparse.Namespace, parser: argparse.ArgumentParser) -> None:
    if args.max_steps <= 0 or args.max_stack <= 0:
        parser.error("--maxsteps và --max-stack phải là số nguyên dương")
    if args.check_dpda is not None and args.from_cfg is not None:
        parser.error("--check-dpda và --from-cfg không dùng chung được")
    if args.export is not None and Path(args.export).suffix.lower() not in (".md", ".markdown", ".csv"):
        parser.error("--export chỉ hỗ trợ đuôi .md hoặc .csv")
    utility = args.check_dpda is not None or args.from_cfg is not None
    if utility:
        if args.pda is not None or args.input is not None:
            parser.error("chế độ --check-dpda / --from-cfg không nhận <pda.json> <input>")
        if args.step:
            parser.error("--step chỉ dùng khi chạy <pda.json> <input>")
    else:
        if args.out is not None or args.run is not None:
            parser.error("--out và --run chỉ dùng cùng --from-cfg")
        if args.pda is None:
            parser.error("thiếu <pda.json>. Xem: python cli.py --help")
        if args.input is None:
            parser.error('thiếu <input>. Chuỗi rỗng truyền bằng "" ')
    if args.check_dpda is not None:
        if args.out is not None or args.run is not None:
            parser.error("--out và --run chỉ dùng cùng --from-cfg")
        if args.trace or args.tree or args.export or args.mode:
            parser.error("--check-dpda không dùng kèm --trace/--tree/--export/--mode")
    if args.from_cfg is not None and args.run is None and (
        args.trace or args.tree or args.export or args.mode
    ):
        parser.error("--trace/--tree/--export/--mode với --from-cfg cần kèm --run <input>")

def _load(path: str) -> PDA:
    return load_pda(path)


def _emit_extras(result, args: argparse.Namespace) -> None:
    """In bảng trace / cây / xuất file theo cờ."""
    if args.trace:
        title = "Bảng trace" if result.accepted else "Bảng trace (đường đi sâu nhất)"
        print(f"\n── {title} ──")
        print(format_trace_table(result))
    if args.tree:
        print("\n── Cây cấu hình ──")
        print(format_config_tree(result))
        print("Chú thích: [ACCEPTED] nhận · [DEAD] hết đường đi · [VISITED] trùng cấu hình đã gặp · "
              "[STACK_LIMIT]/[STEP_LIMIT] bị cắt do giới hạn")
    if args.export:
        out = Path(args.export)
        if out.suffix.lower() == ".csv":
            export_trace_csv(result, out)
        else:
            export_trace_markdown(result, out)
        print(f"\nĐã xuất trace → {out}")


def _print_summary(pda: PDA, result) -> None:
    _print_header(pda, result.input_str, result.acceptance_mode)
    print(f"Kết quả  : {_verdict_line(result.accepted, result.reason)}")
    print(f"Chi tiết : {result.reason_detail}")
    print(f"Thống kê : {result.steps_explored} cấu hình đã mở rộng, stack cao nhất {result.max_stack_reached}")


def _run_plain(pda: PDA, input_str: str, args: argparse.Namespace) -> int:
    sim = Simulator(pda, mode=args.mode, max_steps=args.max_steps, max_stack=args.max_stack)
    result = sim.run(input_str)
    _print_summary(pda, result)
    _emit_extras(result, args)
    return EXIT_OK


def _show_frontier(snapshot: StepSnapshot, input_str: str) -> None:
    by_id = {n.id: n for n in snapshot.nodes}
    if not snapshot.frontier_ids:
        print("  (không còn cấu hình nào để mở rộng)")
        return
    for nid in snapshot.frontier_ids:
        node = by_id[nid]
        cfg = format_config(node.config.state, node.config.remaining_input(input_str), node.config.stack)
        via = f"   ← {node.transition.format_label()}" if node.transition is not None else ""
        mark = "   ✔ chấp nhận" if node.status == "accepted" else ""
        print(f"  #{node.id:<3} {cfg}{via}{mark}")


def _run_step_mode(pda: PDA, input_str: str, args: argparse.Namespace) -> int:
    sim = Simulator(pda, mode=args.mode, max_steps=args.max_steps, max_stack=args.max_stack)
    interactive = sys.stdin.isatty()
    _print_header(pda, input_str, args.mode or pda.acceptance_mode)
    if interactive:
        print("Điều khiển: [Enter] bước tiếp · [a] chạy hết · [q] thoát\n")
    else:
        print("(stdin không phải terminal: tự động chạy hết các bước)\n")

    snapshot = sim.init_step(input_str)
    auto = not interactive
    while True:
        n = len(snapshot.frontier_ids)
        print(f"── Bước {snapshot.step_index} ── ({n} cấu hình đang xét)")
        _show_frontier(snapshot, input_str)
        if snapshot.done:
            break
        if not auto:
            try:
                choice = input("> ").strip().lower()
            except EOFError:
                choice = "a"
            if choice == "q":
                print("Đã dừng theo yêu cầu.")
                return EXIT_OK
            if choice == "a":
                auto = True
        snapshot = sim.step(snapshot, input_str)

    print()
    if (
        snapshot.accepted
        and snapshot.accepted_node_id is not None
        and snapshot.accepted_node_id not in snapshot.frontier_ids  # tránh in trùng dòng vừa hiển thị
    ):
        node = {n.id: n for n in snapshot.nodes}[snapshot.accepted_node_id]
        cfg = format_config(node.config.state, node.config.remaining_input(input_str), node.config.stack)
        print(f"Cấu hình chấp nhận: #{node.id} {cfg}")
    print(f"Kết quả  : {_verdict_line(snapshot.accepted, snapshot.reason or '')}")
    print(f"Thống kê : {snapshot.steps_explored} cấu hình đã mở rộng, stack cao nhất {snapshot.max_stack_reached}")
    if args.trace or args.tree or args.export:
        _emit_extras(sim.run(input_str), args)
    return EXIT_OK


def _cmd_check_dpda(path: str) -> int:
    pda = _load(path)
    print(format_analysis_report(analyze_pda(pda), pda))
    return EXIT_OK


def _cmd_from_cfg(args: argparse.Namespace) -> int:
    cfg = load_cfg(args.from_cfg)
    pda = cfg_to_pda(cfg)

    print(f"Văn phạm : {len(cfg.productions)} luật, ký hiệu bắt đầu {cfg.start}")
    print(f"Non-terminal: {' '.join(cfg.nonterminals)}")
    print(f"Terminal    : {' '.join(cfg.terminals) if cfg.terminals else '(không có)'}")
    print(f"PDA sinh ra : 1 trạng thái '{pda.states[0]}', {len(pda.transitions)} transition, chấp nhận bằng {pda.acceptance_mode}")
    for t in pda.transitions:
        print(f"  {t.from_state} --{t.format_label()}--> {t.to_state}")

    left = find_left_recursive(cfg)
    if left:
        print(f"\n⚠ Cảnh báo: văn phạm đệ quy trái tại {', '.join(left)}. Mô phỏng top-down có thể chạm "
              f"max_steps/max_stack dù chuỗi thuộc ngôn ngữ; hãy khử đệ quy trái hoặc tăng giới hạn.")

    if args.out:
        out = Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(pda.to_dict(), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"\nĐã ghi PDA → {out}")

    if args.run is not None:
        print()
        return _run_plain(pda, args.run, args)
    return EXIT_OK


def main(argv: list[str] | None = None) -> int:
    # Windows: đảm bảo in được ε, →, ✔ ...
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")
        except (AttributeError, ValueError):
            pass

    parser = build_parser()
    args = parser.parse_args(argv)  # lỗi tham số -> argparse tự thoát với mã 2
    _validate_args(args, parser)

    try:
        if args.check_dpda is not None:
            return _cmd_check_dpda(args.check_dpda)
        if args.from_cfg is not None:
            return _cmd_from_cfg(args)
        pda = _load(args.pda)
        if args.step:
            return _run_step_mode(pda, args.input, args)
        return _run_plain(pda, args.input, args)
    except PDAValidationError as exc:
        print("Lỗi: file PDA không hợp lệ:", file=sys.stderr)
        for err in exc.errors:
            print(f"  - {err}", file=sys.stderr)
        return EXIT_ERROR
    except CFGError as exc:
        print("Lỗi: văn phạm không hợp lệ:", file=sys.stderr)
        for err in exc.errors:
            print(f"  - {err}", file=sys.stderr)
        return EXIT_ERROR
    except FileNotFoundError as exc:
        print(f"Lỗi: không tìm thấy file: {exc.filename}", file=sys.stderr)
        return EXIT_ERROR
    except UnicodeDecodeError:
        print("Lỗi: file không phải văn bản UTF-8 hợp lệ (hãy lưu lại file với mã hóa UTF-8).", file=sys.stderr)
        return EXIT_ERROR
    except BrokenPipeError:
        # Người dùng đóng ống (vd `| head`): thoát êm, tránh traceback khi flush lúc kết thúc.
        try:
            os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())
        except (OSError, ValueError, AttributeError):
            pass
        return EXIT_OK
    except OSError as exc:
        print(f"Lỗi: không thao tác được với file: {exc}", file=sys.stderr)
        return EXIT_ERROR


if __name__ == "__main__":
    sys.exit(main())
