// Sinh ca đối chiếu cho một mã hàng và ghi lời phán của web. tools/parity.py gọi tệp này rồi chấm lại bằng finals_core.
import { readFileSync } from "node:fs";
import { bounds, check, fromResult, overlaps, readProblem, toResult } from "../js/plan.js";
import { nest, setsFrom } from "../js/solver.js";

const input = JSON.parse(readFileSync(process.argv[2], "utf8")), problem = readProblem(input);
const NONE = { maxLayers: null, maxSets: null, tableLength: null, angles: {} };
let seed = 20261226;
const random = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
const pick = (list) => list[Math.floor(random() * list.length)];
const emit = (row) => process.stdout.write(`${JSON.stringify(row)}\n`);

function judge(name, result, settings) {
  let web;
  try {
    const { problem: view, markers, errors } = fromResult(problem, result, settings), report = check(view, markers, settings, { errors });
    web = { ok: report.valid, errors: report.errors.slice(0, 4), kpi: report.valid ? { fabric: report.fabric / 1000, efficiency: report.efficiency * 100, waste: report.waste / 1000, average: report.average / 1000,
      sizes: Object.fromEntries(Object.entries(report.bySize).map(([size, value]) => [size, value / 1000])), lengths: report.rows.map((row) => row.length / 1000), effs: report.rows.map((row) => row.efficiency * 100), spreads: report.spreads } : null };
  } catch (error) {
    web = { ok: false, errors: [error.message] };
  }
  emit({ kind: "result", name, result, settings, web });
}

// Đơn hàng thật, mỗi cỡ một sơ đồ 1 bộ và một sơ đồ chung: đủ mọi chi tiết mà chạy nhanh.
const least = Math.min(...problem.sizes.map((size) => problem.order[size]));
for (const mode of ["one", "set", "free"]) {
  const settings = { ...NONE, mode }, parts = [[Object.fromEntries(problem.sizes.map((size) => [size, 1])), least]];
  for (const size of problem.sizes) if (problem.order[size] > least) parts.push([{ [size]: 1 }, problem.order[size] - least]);
  const markers = parts.map(([counts, layers], i) => ({ id: i + 1, spreads: layers > 80 ? [80, layers - 80] : [layers], sets: setsFrom(counts), placed: nest(problem, setsFrom(counts), settings, []) }));
  const good = toResult(problem, markers), W = problem.W;
  const change = (name, edit, limits = {}) => { const copy = structuredClone(good); edit(copy); judge(`${mode}: ${name}`, copy, { ...settings, ...limits }); };
  const move = (piece, dx, dy) => { piece.vertices = piece.vertices.map(([x, y]) => [x + dx, y + dy]); };
  const spin = (piece) => { const { x0, y0, x1, y1 } = bounds(piece.vertices); piece.vertices = piece.vertices.map(([x, y]) => [x0 + x1 - x, y0 + y1 - y]); };
  const length = Math.max(...good.placements.filter((piece) => piece.marker_id === 1).flatMap((piece) => piece.vertices.map(([x]) => x)));

  change("hợp lệ", () => {});
  change("thiếu một chi tiết", (r) => r.placements.pop());
  change("thừa một chi tiết", (r) => { const extra = structuredClone(r.placements[0]); move(extra, 20000, 0); r.placements.push(extra); });
  change("thiếu cả bộ", (r) => { const { marker_id: m, set_id: s } = r.placements[0]; r.placements = r.placements.filter((p) => p.marker_id !== m || p.set_id !== s); });
  change("lẫn cỡ trong bộ", (r) => { const a = r.placements.find((p) => p.set_id === 1), b = r.placements.find((p) => p.marker_id === a.marker_id && p.set_id === 2); if (b) b.set_id = 1; });
  change("sơ đồ không có chi tiết", (r) => r.markers.push({ marker_id: 99, spreads: [1] }));
  change("chi tiết trỏ tới sơ đồ lạ", (r) => { r.placements[0].marker_id = 77; });
  change("trùng marker_id", (r) => r.markers.push({ ...r.markers[0] }));
  change("tên chi tiết lạ", (r) => { r.placements[0].piece_id = "KHONG-CO"; });
  change("thừa một lớp", (r) => { r.markers[0].spreads[0] += 1; });
  change("spreads rỗng", (r) => { r.markers[0].spreads = []; });
  change("spreads âm", (r) => { r.markers[0].spreads.push(-1); });
  change("số lớp lẻ 0,5", (r) => { r.markers[0].spreads[0] += 0.5; });
  change("số lớp là chuỗi", (r) => { r.markers[0].spreads = r.markers[0].spreads.map(String); });
  change("lật gương", (r) => { const p = r.placements[0], { y0, y1 } = bounds(p.vertices); p.vertices = p.vertices.map(([x, y]) => [x, y0 + y1 - y]); });
  change("đảo thứ tự đỉnh", (r) => r.placements[0].vertices.reverse());
  change("dịch vòng đỉnh", (r) => { const p = r.placements[0]; p.vertices.push(p.vertices.shift()); });
  change("thiếu đỉnh", (r) => r.placements[0].vertices.pop());
  change("phóng to 0,1%", (r) => { const p = r.placements[0]; p.vertices = p.vertices.map(([x, y]) => [x * 1.001, y * 1.001]); });
  change("xoay 180° một chi tiết", (r) => { spin(r.placements.at(-1)); move(r.placements.at(-1), 30000, 0); });
  change("thừa khóa ở gốc", (r) => { r.note = "x"; });
  for (const d of [0.005, 0.008, 0.012, 0.02]) {
    change(`một đỉnh lệch ${d}`, (r) => { r.placements[0].vertices[0][0] += d; });
    change(`ra ngoài x=0 ${d}`, (r) => { for (const p of r.placements) if (p.marker_id === 1) move(p, -d, 0); });
    change(`ra ngoài khổ ${d}`, (r) => { const p = r.placements.at(-1), { y1 } = bounds(p.vertices); move(p, 30000, W - y1 + d); });
    change(`bàn cắt ngắn hơn ${d}`, () => {}, { tableLength: length - d });
  }
  change("quá số lớp", () => {}, { maxLayers: 79 });
  change("vừa đủ số lớp", () => {}, { maxLayers: Math.max(...good.markers.flatMap((m) => m.spreads)) });
  change("quá số bộ", () => {}, { maxSets: problem.sizes.length - 1 });
  change("vừa đủ số bộ", () => {}, { maxSets: problem.sizes.length });
  if (mode === "free") {
    const target = good.placements[0], angle = markers[0].placed[0].turned ? 180 : 0;
    change("góc đặt riêng đúng", (r) => { const redo = toResult(problem, markers.map((m) => ({ ...m, placed: nest(problem, m.sets, { ...settings, angles: { [target.piece_id]: 180 } }, []) }))); r.placements = redo.placements; }, { angles: { [target.piece_id]: 180 } });
    change("góc đặt riêng sai", () => {}, { angles: { [target.piece_id]: 180 - angle } });
  }
}

// Từng cặp chi tiết: vị trí ngẫu nhiên, rồi quanh đúng chỗ web đổi từ "chồng" sang "không chồng".
for (let n = 0; n < 260; n++) {
  const a = { type: pick(problem.types).index, turned: random() > 0.5, x: 0, y: 0 }, b = { type: pick(problem.types).index, turned: random() > 0.5, x: 0, y: 0 };
  const angle = random() * 2 * Math.PI, start = [(random() - 0.5) * 200, (random() - 0.5) * 200];
  const [p, q] = [a, b].map((piece) => problem.types[piece.type].box);
  const at = (d) => ({ ...b, x: (a.turned ? -p.cx : p.cx) - (b.turned ? -q.cx : q.cx) + start[0] + Math.cos(angle) * d, y: (a.turned ? -p.cy : p.cy) - (b.turned ? -q.cy : q.cy) + start[1] + Math.sin(angle) * d });
  const send = (d, near) => emit({ kind: "pair", near, a, b: at(d), ids: [a, b].map((piece) => problem.types[piece.type].index), web: overlaps(problem, a, at(d)) });
  send(random() * 900, null);
  let low = 0, high = 4000;
  if (!overlaps(problem, a, at(low))) continue;
  while (high - low > 1e-5) { const middle = (low + high) / 2; if (overlaps(problem, a, at(middle))) low = middle; else high = middle; }
  for (const d of [-0.5, -0.05, -0.01, -0.002, 0.002, 0.01, 0.05]) send(high + d, d);
}
