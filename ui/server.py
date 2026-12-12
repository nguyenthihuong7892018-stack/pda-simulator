"""API cho Web UI (TV5). Chỉ dùng thư viện chuẩn, không cần pip.

    python ui/server.py [port]      # mặc định http://localhost:8000

Server không chứa logic PDA: gọi engine của TV1 (pda.load_pda_from_dict, pda.run)
rồi đổi RunResult.to_dict() sang dạng hiển thị của UI (to_view). Không sửa file của TV1.
Engine không import được → /api/health trả engine=false, frontend dùng ui/static/mock.js.

Endpoint:
    GET  /api/health    -> {"engine": bool}
    GET  /api/examples  -> {tên_file: PDA JSON} từ examples/*.json (TV3)
    POST /api/validate  {pda}              -> {"ok": true} | {"ok": false, "errors": [...]}
    POST /api/diagram   {pda}              -> {"dot": "..."}
    POST /api/run       {pda, input, mode} -> dạng hiển thị, xem docs/data-contract.md
    POST /api/export_csv {pda, input, mode} -> file CSV của bảng trace (pda.trace.export_trace_csv, TV2)
"""
from __future__ import annotations

import json
import sys
import tempfile
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STATIC = Path(__file__).resolve().parent / "static"
EXAMPLES = ROOT / "examples"
sys.path.insert(0, str(ROOT))

from pda import viz  # noqa: E402

try:
    from pda.loader import PDAValidationError, load_pda_from_dict
    from pda.simulator import run as engine_run
    from pda.trace import export_trace_csv
    ENGINE = True
except ImportError:
    ENGINE = False

# NodeStatus của engine -> class CSS của cây cấu hình trên UI
_STATUS = {"accepted": "accept", "active": "open"}   # còn lại (dead, pruned_*) -> "dead"


def _push_list(push) -> list[str]:
    """push trong PDA JSON là list[str]; chấp nhận thêm chuỗi "AZ" cho file cũ."""
    return list(push) if isinstance(push, (list, tuple)) else list(push or "")


def _same_transition(raw: dict, t: dict) -> bool:
    return (raw["from"] == t["from"] and raw["to"] == t["to"] and raw["input"] == t["input"]
            and raw["pop"] == t["pop"] and _push_list(raw["push"]) == list(t["push"]))


def to_view(result: dict, pda_json: dict) -> dict:
    """Đổi RunResult.to_dict() của TV1 sang dạng UI dùng.

    - via: chỉ số transition trong pda_json["transitions"] (UI dùng để highlight cạnh).
    - node: id nút trên cây ứng với từng bước của path (UI dùng để highlight node).
    - stack giữ nguyên thứ tự của engine: index 0 là đỉnh.
    """
    raw_ts = pda_json["transitions"]

    def via(t):
        if t is None:
            return None
        return next((i for i, raw in enumerate(raw_ts) if _same_transition(raw, t)), None)

    nodes = [{
        "id": f"n{n['id']}",
        "parent": None if n["parent_id"] is None else f"n{n['parent_id']}",
        "via": via(n["transition"]),
        "state": n["state"],
        "remaining": n["remaining_input"],
        "stack": n["stack"],
        "status": _STATUS.get(n["status"], "dead"),
    } for n in result["tree"]]

    # path không ghi id nút → dò theo cây: bước i là con của nút bước i-1 có cùng cấu hình
    children: dict = {}
    for n in result["tree"]:
        children.setdefault(n["parent_id"], []).append(n)
    path, parent = [], None
    for p in result["path"]:
        key = (p["state"], p["input_index"], tuple(p["stack"]))
        match = next((c for c in children.get(parent, [])
                      if (c["state"], c["input_index"], tuple(c["stack"])) == key), None)
        parent = match["id"] if match else None
        path.append({
            "step": p["step"],
            "node": f"n{match['id']}" if match else None,
            "state": p["state"],
            "remaining": p["remaining_input"],
            "stack": p["stack"],
            "via": via(p["transition"]),
        })

    return {
        "accepted": result["accepted"],
        "reason": result["reason_detail"],
        "reason_code": result["reason"],
        "path": path,
        "tree": {"nodes": nodes},
    }


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *a, **kw):
        super().__init__(*a, directory=str(STATIC), **kw)

    def _json(self, data, code=200):
        body = json.dumps(data, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _body(self):
        n = int(self.headers.get("Content-Length", 0))
        return json.loads(self.rfile.read(n) or b"{}")

    def do_GET(self):
        if self.path == "/api/health":
            return self._json({"engine": ENGINE})
        if self.path == "/api/examples":
            out = {p.stem: json.loads(p.read_text(encoding="utf-8"))
                   for p in sorted(EXAMPLES.glob("*.json"))}
            return self._json(out)
        return super().do_GET()

    def do_POST(self):
        try:
            data = self._body()
            if self.path == "/api/diagram":
                return self._json({"dot": viz.to_dot(data["pda"])})
            if not ENGINE and self.path in ("/api/run", "/api/validate", "/api/export_csv"):
                return self._json({"error": "Engine chưa sẵn sàng"}, 503)
            if self.path == "/api/validate":
                try:
                    load_pda_from_dict(data["pda"])
                    return self._json({"ok": True})
                except PDAValidationError as e:
                    return self._json({"ok": False, "errors": list(e.errors)})
            if self.path == "/api/export_csv":
                # dùng nguyên hàm của TV2 → CSV giống hệt `cli.py --export file.csv`
                pda = load_pda_from_dict(data["pda"])
                result = engine_run(pda, data.get("input", ""), mode=data.get("mode") or None)
                with tempfile.TemporaryDirectory() as tmp:
                    out = Path(tmp) / "trace.csv"
                    export_trace_csv(result, out)
                    body = "\ufeff".encode() + out.read_bytes()   # BOM: Excel đọc đúng UTF-8 (ε, tiếng Việt)
                self.send_response(200)
                self.send_header("Content-Type", "text/csv; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return
            if self.path == "/api/run":
                pda = load_pda_from_dict(data["pda"])
                result = engine_run(pda, data.get("input", ""), mode=data.get("mode") or None)
                return self._json(to_view(result.to_dict(), data["pda"]))
            return self._json({"error": "Không có endpoint"}, 404)
        except Exception as e:  # lỗi validation → UI hiện lên thanh trạng thái
            return self._json({"error": str(e)}, 400)


if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8000
    print(f"PDA UI: http://localhost:{port}  (engine={'có' if ENGINE else 'mock'})")
    ThreadingHTTPServer(("127.0.0.1", port), Handler).serve_forever()
