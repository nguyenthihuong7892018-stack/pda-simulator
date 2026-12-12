// Web UI – PDA Simulator (TV5)
// UI chỉ hiển thị RunResult do engine (TV1) trả về, không tự mô phỏng PDA.
// Luồng: sự kiện → đổi state S → render() vẽ lại toàn bộ từ S.
// Step/Back chỉ dời S.idx trên result.path, không gọi lại engine.
// Định dạng dữ liệu (đã đổi từ RunResult của engine bởi ui/server.py): docs/data-contract.md
"use strict";

const $ = (id) => document.getElementById(id);
const EPS = "ε";

const S = {
  api: false,        // có engine thật (/api/health trả engine=true)
  server: false,     // đang chạy qua ui/server.py
  examples: {},      // key -> PDA JSON
  exampleKey: null,  // null nếu PDA dán tay
  pda: null,
  result: null,      // RunResult
  idx: 0,            // bước đang xem trong result.path
  timer: null,       // interval của nút Run
  viz: null,         // instance viz.js
};

// ---------- Backend ----------
async function api(path, body) {
  const res = await fetch(path, body ? { method: "POST",
    headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) } : undefined);
  const data = await res.json();
  if (!res.ok) throw new Error(data.error || res.statusText);
  return data;
}

// Không có server (mở file trực tiếp) → dùng mock.js
async function detectBackend() {
  try {
    const h = await api("/api/health");
    S.server = true;
    S.api = !!h.engine;
    S.examples = await api("/api/examples");
    if (!Object.keys(S.examples).length) S.examples = window.MOCK.examples;   // chưa có examples/ của TV3
  } catch {
    S.server = false; S.api = false;
    S.examples = window.MOCK.examples;
  }
  const b = $("engineBadge");
  // chỉ hiện badge khi đang dùng dữ liệu giả; có engine thì ẩn
  b.textContent = "MOCK (dữ liệu giả)";
  b.className = "badge mock" + (S.api ? " hidden" : "");
}

async function getResult(input, mode) {
  if (S.api) return api("/api/run", { pda: S.pda, input, mode });
  const r = window.MOCK.runs[`${S.exampleKey}|${input}`];
  if (!r) {
    const have = Object.keys(window.MOCK.runs).map(k => k.replace("|", ": ")).join(", ");
    throw new Error(`Chế độ mock chỉ có sẵn: ${have}`);
  }
  return r;
}

// ---------- Tiện ích DOT (ngôn ngữ mô tả đồ thị của Graphviz) ----------
const sym = (s) => (s ? s : EPS);
const pushStr = (p) => (Array.isArray(p) ? p.join("") : p);   // push: list[str] theo loader TV1
const tLabel = (t) => `${sym(t.input)}, ${sym(t.pop)} / ${sym(pushStr(t.push))}`;
const q = (s) => '"' + String(s).replace(/\\/g, "\\\\").replace(/"/g, '\\"') + '"';

// ---------- Sơ đồ trạng thái ----------
// Bản sao của pda/viz.py:to_dot(), chỉ dùng khi không có server. Sửa thì sửa cả 2 nơi.
// Màu sắc do style.css quyết định; id "s_<state>", "e_<from>__<to>" dùng để highlight.
function toDotLocal(pda) {
  const acc = new Set(pda.accept_states || []);
  const L = ["digraph PDA {", '  rankdir=LR; bgcolor="transparent";',
    '  node [shape=circle, fontname="Helvetica", fontsize=13, width=0.6];',
    '  edge [fontname="Helvetica", fontsize=10, arrowsize=0.8];',
    '  __start [id="start", shape=point, width=0.1, label=""];'];
  for (const s of pda.states)
    L.push(`  ${q(s)} [id=${q("s_" + s)}${acc.has(s) ? ", shape=doublecircle" : ""}];`);
  L.push(`  __start -> ${q(pda.start_state)};`);
  // gộp các transition cùng cặp (from, to) thành 1 cạnh nhiều dòng nhãn
  const groups = new Map();
  for (const t of pda.transitions) {
    const k = t.from + "\u0000" + t.to;
    if (!groups.has(k)) groups.set(k, []);
    groups.get(k).push(tLabel(t));
  }
  for (const [k, labels] of groups) {
    const [a, b] = k.split("\u0000");
    // dòng trống cuối nhãn: đẩy chữ lên khỏi đường nối
    L.push(`  ${q(a)} -> ${q(b)} [id=${q(`e_${a}__${b}`)}, label=${q(labels.join("\n") + "\n ")}];`);
  }
  L.push("}");
  return L.join("\n");
}

async function renderDiagram() {
  const box = $("diagram");
  if (!S.viz) { box.textContent = "Không tải được vendor/viz-standalone.js"; return; }
  const dot = S.server ? (await api("/api/diagram", { pda: S.pda })).dot : toDotLocal(S.pda);
  box.replaceChildren(S.viz.renderSVGElement(dot));
}

function highlightDiagram(stateName, trans) {
  const box = $("diagram");
  box.querySelectorAll(".active").forEach(e => e.classList.remove("active"));
  if (stateName) box.querySelector(`[id="s_${CSS.escape(stateName)}"]`)?.classList.add("active");
  if (trans) box.querySelector(`[id="e_${CSS.escape(trans.from)}__${CSS.escape(trans.to)}"]`)?.classList.add("active");
}

// ---------- Cây cấu hình ----------
// Chỉ hiện node có độ sâu <= idx → cây mọc dần theo từng tầng BFS.
// Class gắn cho CSS: accept / dead (đã tới), win (nhánh chấp nhận, khi chạy xong), active (node đang xét).
function renderTree() {
  const box = $("tree");
  const r = S.result;
  if (!r || !r.tree || !S.viz) { box.replaceChildren(); return; }
  const nodes = r.tree.nodes, byId = Object.fromEntries(nodes.map(n => [n.id, n]));
  const depth = {};
  const d = (n) => depth[n.id] ??= (n.parent == null ? 0 : d(byId[n.parent]) + 1);
  nodes.forEach(d);
  const onPath = new Set(r.path.map(p => p.node));
  const cur = r.path[S.idx]?.node;
  const show = nodes.filter(n => depth[n.id] <= S.idx);
  const done = S.idx === r.path.length - 1;
  const win = (id) => done && r.accepted && onPath.has(id);

  // fontname="Courier": Graphviz đo node theo phông mono, khớp JetBrains Mono trong CSS
  const L = ["digraph T {", '  bgcolor="transparent"; nodesep=0.9; ranksep=0.65;',
    '  node [shape=box, style="rounded,filled", fontname="Courier", fontsize=10, margin="0.12,0.06"];',
    '  edge [fontname="Helvetica", fontsize=9, arrowsize=0.7];'];
  for (const n of show) {
    const reached = depth[n.id] < S.idx || n.id === cur;
    const cls = [reached && n.status !== "open" ? n.status : "", win(n.id) ? "win" : ""].join(" ").trim();
    const label = `${n.state}\n${n.remaining || EPS}\n${n.stack.join("") || EPS}`;
    L.push(`  ${q(n.id)} [id=${q("t_" + n.id)}, class=${q(cls)}, label=${q(label)}];`);
  }
  for (const n of show) if (n.parent != null) {
    const t = S.pda.transitions[n.via];
    L.push(`  ${q(n.parent)} -> ${q(n.id)} [class=${q(win(n.id) ? "win" : "")}, label=${q(t ? tLabel(t) : "")}];`);
  }
  L.push("}");
  box.replaceChildren(S.viz.renderSVGElement(L.join("\n")));
  centerEdgeLabels(box.querySelector("svg"));   // phải gọi sau khi SVG đã gắn vào trang

  // cuộn trong khung cây tới node đang xét (không cuộn cả trang)
  const a = cur && box.querySelector(`[id="t_${cur}"]`);
  if (a) {
    a.classList.add("active");
    const br = box.getBoundingClientRect(), ar = a.getBoundingClientRect();
    box.scrollTop += ar.top - br.top - box.clientHeight / 2 + ar.height / 2;
    box.scrollLeft += ar.left - br.left - box.clientWidth / 2 + ar.width / 2;
  }
}

// Graphviz đặt nhãn cạnh bên cạnh đường → dời về điểm giữa đường + chèn ô nền (.label-bg) phía sau chữ
function centerEdgeLabels(svg) {
  for (const g of svg.querySelectorAll("g.edge")) {
    const path = g.querySelector("path"), text = g.querySelector("text");
    if (!path || !text) continue;
    const mid = path.getPointAtLength(path.getTotalLength() / 2);
    text.setAttribute("x", mid.x);
    text.setAttribute("y", mid.y);
    text.setAttribute("text-anchor", "middle");
    text.setAttribute("dominant-baseline", "central");
    const b = text.getBBox();
    const bg = document.createElementNS("http://www.w3.org/2000/svg", "rect");
    bg.setAttribute("x", b.x - 5); bg.setAttribute("y", b.y - 2);
    bg.setAttribute("width", b.width + 10); bg.setAttribute("height", b.height + 4);
    bg.setAttribute("rx", 4);
    bg.setAttribute("class", "label-bg");
    g.insertBefore(bg, text);   // SVG: phần tử chèn trước nằm dưới
  }
}

// ---------- Băng input ----------
function renderTape(input, remaining) {
  const tape = $("tape");
  tape.replaceChildren();
  if (!input.length) { tape.innerHTML = `<div class="cell eps">${EPS} (chuỗi rỗng)</div>`; return; }
  const readCount = input.length - remaining.length;
  [...input].forEach((ch, i) => {
    const c = document.createElement("div");
    c.className = "cell " + (i < readCount ? "read" : i === readCount ? "cur" : "rest");
    c.innerHTML = `<b></b><i>${i}</i>`;
    c.firstChild.textContent = ch;
    tape.appendChild(c);
  });
}

// ---------- Stack ----------
// stack là mảng [đỉnh, ..., đáy]. So với bước trước: phần đáy chung giữ nguyên,
// phần khác ở bước trước = bị pop (hiệu ứng .popped), phần mới = được push (.pushed).
function renderStack(prev, cur, animate) {
  const box = $("stack");
  box.replaceChildren();
  let common = 0;
  while (prev && common < prev.length && common < cur.length &&
         prev[prev.length - 1 - common] === cur[cur.length - 1 - common]) common++;
  const popped = animate && prev ? prev.slice(0, prev.length - common) : [];
  const pushedCount = animate && prev ? cur.length - common : 0;
  for (const s of popped) box.appendChild(mk(s, "item popped"));
  cur.forEach((s, i) => box.appendChild(mk(s, "item" + (i === 0 ? " top" : "") + (i < pushedCount ? " pushed" : ""))));
  if (!cur.length) box.appendChild(mk("(rỗng)", "item")).style.opacity = .5;
  function mk(t, cls) { const e = document.createElement("div"); e.className = cls; e.textContent = t; return e; }
}

// ---------- Bảng trace (bấm dòng để nhảy tới bước đó) ----------
function renderTrace() {
  const tb = document.querySelector("#trace tbody");
  tb.replaceChildren();
  S.result.path.forEach((p, i) => {
    const t = p.via == null ? null : S.pda.transitions[p.via];
    const tr = document.createElement("tr");
    tr.className = i === S.idx ? "active" : i > S.idx ? "future" : "";
    tr.innerHTML = `<td>${p.step}</td><td>${p.state}</td><td>${p.remaining || EPS}</td>` +
      `<td>${p.stack.join("") || EPS}</td><td>${t ? `${t.from} → ${t.to}: ${tLabel(t)}` : "—"}</td>`;
    tr.onclick = () => go(i);
    tb.appendChild(tr);
  });
}

// ---------- Ô thống kê ----------
function setStat(id, val) {
  const e = $(id); val = String(val);
  if (e.textContent !== val) { e.textContent = val; e.classList.remove("bump"); void e.offsetWidth; e.classList.add("bump"); }
}

function renderStats(p) {
  const r = S.result;
  if (!p) { setStat("statState", S.pda.start_state); setStat("statStep", "0"); setStat("statStack", "1"); setStat("statNodes", "–"); return; }
  setStat("statState", p.state);
  setStat("statStep", `${S.idx}/${r.path.length - 1}`);
  setStat("statStack", p.stack.length);
  if (r.tree) {
    const nodes = r.tree.nodes, byId = Object.fromEntries(nodes.map(n => [n.id, n]));
    const dep = (n) => (n.parent == null ? 0 : 1 + dep(byId[n.parent]));
    setStat("statNodes", nodes.filter(n => dep(n) <= S.idx).length);
  }
}

// ---------- Thanh trạng thái ----------
const ICON = { idle: "ℹ", running: "⏵", accept: "✔", reject: "✖", error: "⚠" };

function setStatus(cls, text) {
  const s = $("status"); s.className = "status " + cls;
  s.innerHTML = `<span class="ico">${ICON[cls] || ""}</span><span></span>`;
  s.lastChild.textContent = text;
  const r = S.result, n = r ? r.path.length - 1 : 0;
  $("progressBar").style.width = r && n ? `${(S.idx / n) * 100}%` : (r ? "100%" : "0%");
  $("progressBar").className = cls;
}

// ---------- Render tổng ----------
function render(animate) {
  const r = S.result;
  const input = $("inputStr").value.trim();
  if (!r) {   // chưa chạy: chỉ hiện cấu hình khởi đầu
    renderTape(input, input); renderStack(null, [S.pda.start_stack], false);
    highlightDiagram(S.pda.start_state, null); $("curTrans").textContent = "";
    renderStats(null);
    $("tree").replaceChildren(); document.querySelector("#trace tbody").replaceChildren();
    updateButtons(); return;
  }
  const p = r.path[S.idx], prev = S.idx > 0 ? r.path[S.idx - 1] : null;
  const t = p.via == null ? null : S.pda.transitions[p.via];
  renderTape(input, p.remaining);
  renderStack(prev?.stack, p.stack, animate);
  highlightDiagram(p.state, t);
  $("curTrans").textContent = t ? `${t.from} → ${t.to}: ${tLabel(t)}` : "";
  renderTree(); renderTrace(); renderStats(p);
  if (S.idx < r.path.length - 1) setStatus("running", `Bước ${S.idx}/${r.path.length - 1}`);
  else setStatus(r.accepted ? "accept" : "reject", `${r.accepted ? "ACCEPT" : "REJECT"} — ${r.reason}`);
  updateButtons();
}

function updateButtons() {
  const r = S.result, n = r ? r.path.length - 1 : 0;
  $("btnBack").disabled = !r || S.idx === 0;
  $("btnStep").disabled = r && S.idx >= n;
  $("btnRun").textContent = S.timer ? "Pause" : "Run";
  $("btnRun").classList.toggle("playing", !!S.timer);
  $("btnCsv").disabled = !r || !S.api;   // CSV do engine + pda/trace.py (TV2) tạo → cần server
}

// ---------- Điều khiển ----------
// Engine chỉ được gọi 1 lần cho mỗi (PDA, chuỗi, mode); đổi một trong ba → reset()
async function ensureResult() {
  if (S.result) return true;
  try {
    S.result = await getResult($("inputStr").value.trim(), $("modeSelect").value);
    S.idx = 0;
    return true;
  } catch (e) { setStatus("error", e.message); return false; }
}

function go(i) { const fwd = i === S.idx + 1; S.idx = i; render(fwd); }   // chỉ animate khi tiến 1 bước

async function step() {
  if (!(await ensureResult())) return;
  if (S.idx === 0 && !$("trace").querySelector("tbody tr")) return render(false);   // lần bấm đầu: hiện bước 0
  if (S.idx < S.result.path.length - 1) go(S.idx + 1);
}

function back() { if (S.result && S.idx > 0) go(S.idx - 1); }

function stopTimer() { clearInterval(S.timer); S.timer = null; updateButtons(); }

async function runAll() {
  if (S.timer) return stopTimer();   // đang chạy → Pause
  if (!(await ensureResult())) return;
  if (S.idx >= S.result.path.length - 1) S.idx = 0;
  render(false);
  S.timer = setInterval(() => {
    if (S.idx >= S.result.path.length - 1) return stopTimer();
    go(S.idx + 1);
  }, 700);
  updateButtons();
}

function reset() {
  stopTimer(); S.result = null; S.idx = 0;
  setStatus("idle", "Nhập chuỗi rồi bấm Step hoặc Run");
  render(false);
}

async function loadPda(pda, key) {
  S.pda = pda; S.exampleKey = key;
  $("modeSelect").value = pda.acceptance_mode === "empty_stack" ? "empty_stack" : "final_state";   // mặc định theo file, vẫn đổi tay được
  try { await renderDiagram(); } catch (e) { setStatus("error", "Lỗi vẽ sơ đồ: " + e.message); }
  reset();
}

// ---------- Nạp PDA từ file / ô dán ----------
// PDA nạp vào được thêm vào danh sách "Ngôn ngữ" (key "file:<tên>") để chọn lại sau.
// Có engine → kiểm tra bằng loader của TV1 (/api/validate); không có → chỉ kiểm tra khung tối thiểu.
async function validatePda(pda) {
  if (S.api) {
    const v = await api("/api/validate", { pda });
    return v.ok ? null : v.errors.join("; ");
  }
  if (!pda || typeof pda !== "object" || !Array.isArray(pda.states) || !Array.isArray(pda.transitions) || !pda.start_state)
    return "cần có states, start_state, transitions";
  return null;
}

async function addPda(pda, name) {
  let err;
  try { err = await validatePda(pda); } catch (e) { err = e.message; }
  if (err) { setStatus("error", `PDA "${name}" không hợp lệ: ${err}`); return false; }
  const key = "file:" + name;
  S.examples[key] = pda;
  const sel = $("exampleSelect");
  if (![...sel.options].some(o => o.value === key)) sel.add(new Option("📄 " + name, key));
  sel.value = key;
  await loadPda(pda, key);
  if (!S.api) setStatus("idle", `Đã nạp "${name}". Chế độ MOCK chưa chạy được PDA mới, hãy chạy qua ui/server.py`);
  return true;
}

async function loadFiles(files) {
  for (const f of files) {
    if (!/\.json$/i.test(f.name)) { setStatus("error", `"${f.name}" không phải file .json`); continue; }
    if (f.size > 1_000_000) { setStatus("error", `"${f.name}" quá lớn (> 1 MB)`); continue; }
    let pda;
    try { pda = JSON.parse(await f.text()); }
    catch (e) { setStatus("error", `"${f.name}": JSON không hợp lệ – ${e.message}`); continue; }
    await addPda(pda, pda.name || f.name.replace(/\.json$/i, ""));
  }
}

async function loadPastedJson() {
  let pda;
  try { pda = JSON.parse($("jsonInput").value); }
  catch (e) { return setStatus("error", "JSON không hợp lệ: " + e.message); }
  if (await addPda(pda, pda.name || "PDA dán tay")) $("jsonPanel").classList.add("hidden");
}

// Kéo–thả file vào bất kỳ đâu trên trang (đếm dragenter/dragleave để lớp phủ không nhấp nháy)
function initDragDrop() {
  const zone = $("dropZone");
  let depth = 0;
  const hasFiles = (e) => [...(e.dataTransfer?.types || [])].includes("Files");
  document.addEventListener("dragenter", (e) => { if (hasFiles(e)) { depth++; zone.classList.remove("hidden"); } });
  document.addEventListener("dragleave", (e) => { if (hasFiles(e) && --depth <= 0) { depth = 0; zone.classList.add("hidden"); } });
  document.addEventListener("dragover", (e) => { if (hasFiles(e)) e.preventDefault(); });
  document.addEventListener("drop", (e) => {
    if (!hasFiles(e)) return;
    e.preventDefault(); depth = 0; zone.classList.add("hidden");
    loadFiles(e.dataTransfer.files);
  });
}

// ---------- Xuất CSV (bảng trace, định dạng của pda/trace.py:export_trace_csv – TV2) ----------
async function exportCsv() {
  const input = $("inputStr").value.trim();
  try {
    const res = await fetch("/api/export_csv", { method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ pda: S.pda, input, mode: $("modeSelect").value }) });
    if (!res.ok) throw new Error((await res.json()).error || res.statusText);
    const name = (S.exampleKey || "pda").replace(/^file:/, "").replace(/[^\p{L}\p{N}_-]+/gu, "_");
    const a = document.createElement("a");
    a.href = URL.createObjectURL(await res.blob());
    a.download = `${name}_${input || "eps"}_trace.csv`;
    a.click();
    URL.revokeObjectURL(a.href);
  } catch (e) { setStatus("error", "Xuất CSV lỗi: " + e.message); }
}

// ---------- Khởi động ----------
async function init() {
  try { S.viz = await Viz.instance(); } catch { S.viz = null; }
  await detectBackend();
  const sel = $("exampleSelect");
  for (const [k, p] of Object.entries(S.examples))
    sel.add(new Option(p.name || k, k));
  if (!sel.options.length) { setStatus("error", "Không có PDA mẫu nào trong examples/"); return; }
  sel.onchange = () => loadPda(S.examples[sel.value], sel.value);
  $("toggleJson").onclick = () => $("jsonPanel").classList.toggle("hidden");
  $("btnLoadJson").onclick = loadPastedJson;
  $("btnOpenFile").onclick = () => $("fileInput").click();
  $("fileInput").onchange = async (e) => { await loadFiles(e.target.files); e.target.value = ""; };   // reset để chọn lại cùng file
  initDragDrop();
  $("btnStep").onclick = step; $("btnBack").onclick = back;
  $("btnRun").onclick = runAll; $("btnReset").onclick = reset;
  $("btnCsv").onclick = exportCsv;
  $("inputStr").oninput = reset; $("modeSelect").onchange = reset;
  document.addEventListener("keydown", (e) => {   // ← → khi không gõ trong ô nhập
    if (e.target.tagName === "INPUT" || e.target.tagName === "TEXTAREA") return;
    if (e.key === "ArrowRight") step();
    if (e.key === "ArrowLeft") back();
  });
  await loadPda(S.examples[sel.value], sel.value);
}

init();
