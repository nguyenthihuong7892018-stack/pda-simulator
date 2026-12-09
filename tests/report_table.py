"""Sinh bảng thống kê test case tĩnh từ tests/cases/*.json."""
from __future__ import annotations
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CASES_DIR = ROOT / "cases"

def build_rows() -> list[dict[str, int | str]]:
    rows = []
    for path in sorted(CASES_DIR.glob("*.json")):
        data = json.loads(path.read_text(encoding="utf-8"))
        cases = data.get("cases", [])
        rows.append({
            "language": data.get("language", path.stem),
            "total": len(cases),
            "expected_accept": sum(bool(c["expected"]) for c in cases),
            "expected_reject": sum(not bool(c["expected"]) for c in cases),
        })
    return rows

def main() -> None:
    rows = build_rows()
    print("| Ngôn ngữ | Tổng | ACCEPT | REJECT |")
    print("|---|---:|---:|---:|")
    for row in rows:
        print(f"| {row['language']} | {row['total']} | {row['expected_accept']} | {row['expected_reject']} |")
    print(f"| **Tổng** | **{sum(r['total'] for r in rows)}** | **{sum(r['expected_accept'] for r in rows)}** | **{sum(r['expected_reject'] for r in rows)}** |")

if __name__ == "__main__":
    main()
