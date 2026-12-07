# Web UI – PDA Simulator (TV5)

```
python ui/server.py        # http://localhost:8000
```
Mở thẳng `ui/static/index.html` cũng chạy được (chế độ mock). Không cần mạng: font và viz.js nằm trong `ui/static/vendor/`.

## Cấu trúc
| File | Nội dung |
|---|---|
| `ui/server.py` | API: `/api/health`, `/api/examples`, `/api/validate`, `/api/diagram`, `/api/run` |
| `ui/static/index.html` | Khung trang |
| `ui/static/style.css` | Toàn bộ giao diện (biến màu ở `:root`) |
| `ui/static/app.js` | State + render: băng input, stack, sơ đồ, cây cấu hình, trace |
| `ui/static/mock.js` | Dữ liệu giả + PDA mẫu dự phòng |
| `pda/viz.py` | Sinh DOT cho sơ đồ trạng thái (dùng chung với báo cáo) |
| `docs/data-contract.md` | Định dạng PDA JSON, cách đổi RunResult sang dạng UI |
| `tests_ui/` | Test giao diện (Playwright) |

## Trạng thái
- Chạy qua server → dùng engine thật của TV1 (badge **engine thật**), nhập chuỗi bất kỳ.
- Mở thẳng `index.html` → badge **MOCK**, chỉ chạy được anbn `aabb`, `aab`; wwr `abba`.
- Chưa có `examples/` của TV3 → UI dùng tạm 2 PDA mẫu trong `mock.js`.
- Kết quả engine được đổi sang dạng hiển thị ở `ui/server.py:to_view()`, xem `docs/data-contract.md`.

## Ghi chú
- Sơ đồ trạng thái sinh ở 2 nơi: `pda/viz.py` (qua server) và `app.js:toDotLocal()` (mở file trực tiếp). Sửa thì sửa cả hai; sửa `.py` phải chạy lại server.
- Xuất hình cho báo cáo: `python -m pda.viz examples/anbn.json -o anbn.dot`
- Phím ← / → để Back / Step; bấm dòng trong bảng trace để nhảy bước.
