// THUẬT TOÁN TẠM, để giao diện có số liệu thật. Thay tệp này bằng thuật toán của đội.
//
// Trang chỉ dùng bốn hàm dưới đây (solve, nest, chooseTheta chạy trong worker.js):
//   solve(problem, settings, progress) → [{ name, theta, markers }], ít nhất 3 phương án
//   nest(problem, sets, settings, locked) → placed, các chi tiết của một sơ đồ; problem đã xoay theo góc gốc
//   chooseTheta(problem, settings) → góc gốc (độ) dùng cho nest khi giác theo tỷ lệ cỡ
//   suggestCounts(problem, settings) → { S, M, L, XL }, số bộ gợi ý cho một sơ đồ
// marker = { id, spreads: [số lớp], sets: [{ id, size }], placed: [{ type, set, turned, x, y, locked }] }
// problem do readProblem() trong plan.js trả về. settings = { mode, theta, maxLayers, maxSets, tableLength, angles }:
//   theta là góc gốc (độ), giới hạn hay góc không nhập là null; angles = { "id chi tiết": 0 | 180 } so với góc gốc, chỉ dùng ở chế độ tự do.
// Mọi chi tiết ở θ hoặc θ + 180°. Muốn thử góc gốc khác thì gọi turnProblem(problem, θ) rồi giác như thường, và ghi θ vào phương án.
// Trang tự kiểm tra mọi phương án bằng check() rồi chọn phương án hợp lệ có hiệu suất cao nhất.

import { SIZES, countSizes, markerLength, outline, turnProblem } from "./plan.js";

const ROW = 5;  // mm, bề cao một hàng quét
const DEFAULT_LAYERS = 80;
const DEFAULT_SETS = 8;
const PLANS = 3;
const ORDERS = [
  (type) => type.area,
  (type) => type.box.h * 1e4 + type.box.w,
  (type) => type.box.w * 1e4 + type.box.h,
];

/* ------------------------------------------------------------------ giác một sơ đồ */

/** Đoạn [trái, phải] mà đa giác chiếm trong từng hàng ngang cao `step`, tính từ `base`. */
function profile(points, step, base) {
  const rows = new Map();
  points.forEach((p, i) => {
    const q = points[(i + 1) % points.length], [low, high] = p[1] <= q[1] ? [p, q] : [q, p];
    const first = Math.floor((low[1] - base) / step + 1e-7), last = Math.max(first, Math.ceil((high[1] - base) / step - 1e-7) - 1);
    const x = (y) => (high[1] === low[1] ? low[0] : low[0] + ((high[0] - low[0]) * (Math.min(high[1], Math.max(low[1], y)) - low[1])) / (high[1] - low[1]));
    for (let row = first; row <= last; row++) {
      const ends = high[1] === low[1] ? [low[0], high[0]] : [x(base + row * step), x(base + (row + 1) * step)];
      const old = rows.get(row) ?? [Infinity, -Infinity];
      rows.set(row, [Math.min(old[0], ...ends), Math.max(old[1], ...ends)]);
    }
  });
  return [...rows].sort((a, b) => a[0] - b[0]);
}

/** Đặt lần lượt từng chi tiết vào chỗ trống xa về bên trái nhất. Chi tiết trong `locked` đứng yên. */
function nestInOrder(problem, sets, settings, locked, weight) {
  const lanes = Math.ceil(problem.W / ROW - 1e-9), step = problem.W / lanes;
  const taken = Array.from({ length: lanes }, () => []);
  const occupy = (rows, dx, dy) => { for (const [row, [a, b]] of rows) taken[row + dy]?.push([a + dx, b + dx]); };
  for (const piece of locked) occupy(profile(outline(problem, piece), step, 0), 0, 0);

  const shapes = new Map();
  const shape = (type, turned) => {
    const key = `${type.index}/${turned}`;
    if (!shapes.has(key)) {
      const { x0, y0, x1, y1 } = type.box;
      const left = turned ? -x1 : x0, bottom = turned ? -y1 : y0;
      const rows = profile(type.points.map(([x, y]) => (turned ? [-x - left, -y - bottom] : [x - left, y - bottom])), step, 0);
      // `reached[dy]`: x nhỏ nhất còn có thể trống ở hàng dy. Vải chỉ đầy thêm nên lần sau tìm tiếp từ đó.
      shapes.set(key, { rows, left, bottom, reached: new Float64Array(lanes) });
    }
    return shapes.get(key);
  };

  const jobs = sets.flatMap(({ id, size }, index) => {
    const mates = locked.filter((piece) => piece.set === id);
    const setTurned = mates.length ? mates[0].turned : index % 2 === 1;
    return problem.types.filter((type) => type.size === size).flatMap((type) => {
      const angle = settings.angles?.[type.id];
      const turns = settings.mode === "one" ? [false] : settings.mode === "set" ? [setTurned] : angle === undefined ? [false, true] : [angle === 180];
      const left = type.quantity - mates.filter((piece) => piece.type === type.index).length;
      return Array.from({ length: Math.max(0, left) }, () => ({ type, set: id, turns }));
    });
  }).sort((a, b) => weight(b.type) - weight(a.type));

  const placed = locked.map((piece) => ({ ...piece }));
  for (const { type, set, turns } of jobs) {
    let best = { x: Infinity };
    for (const turned of turns) {
      const { rows, reached } = shape(type, turned), height = rows.at(-1)[0] + 1;
      if (height > lanes) throw new Error(`Chi tiết ${type.id} cỡ ${type.size} cao ${type.box.h.toFixed(1)} mm ở góc gốc ${problem.theta}°, lớn hơn khổ vải.`);
      for (let dy = 0; dy + height <= lanes; dy++) {
        let x = reached[dy];
        for (let moved = true; moved && x < best.x;) {
          moved = false;
          for (const [row, [a, b]] of rows) {
            for (const [from, to] of taken[row + dy]) {
              if (x + a < to - 1e-9 && x + b > from + 1e-9) { x = to - a; moved = true; }
            }
          }
        }
        reached[dy] = x;
        if (x < best.x - 1e-9) best = { x, dy, turned };
      }
    }
    const { rows, left, bottom } = shape(type, best.turned);
    occupy(rows, best.x, best.dy);
    placed.push({ type: type.index, set, turned: best.turned, x: best.x - left, y: best.dy * step - bottom, locked: false });
  }
  return placed;
}

/** Giác một sơ đồ theo ba thứ tự đặt, trả các cách xếp từ ngắn tới dài. */
const nestAll = (problem, sets, settings, locked = []) => ORDERS
  .map((weight) => nestInOrder(problem, sets, settings, locked, weight))
  .map((placed) => ({ placed, length: markerLength(problem, placed) }))
  .sort((a, b) => a.length - b.length);

/** Bộ xếp tạm không dò góc: dùng số người dùng nhập, không nhập thì giữ chiều của file rập. */
export const chooseTheta = (problem, settings) => settings.theta ?? 0;

export const nest = (problem, sets, settings, locked) => nestAll(problem, sets, settings, locked)[0].placed;

/** { S: 2, M: 1 } → [{ id: 1, size: "S" }, { id: 2, size: "S" }, { id: 3, size: "M" }] */
export const setsFrom = (counts) => SIZES.flatMap((size) => Array(counts[size] ?? 0).fill(size)).map((size, i) => ({ id: i + 1, size }));

/* ------------------------------------------------------------------ phối cỡ */

/** Chia đơn hàng thành các { counts, layers }, mỗi sơ đồ tối đa `most` bộ. Mỗi bước chọn sơ đồ cắt được nhiều sản phẩm nhất. */
function splitOrder(problem, most) {
  const rest = Object.fromEntries(problem.sizes.map((size) => [size, problem.order[size]]));
  const parts = [];
  while (problem.sizes.some((size) => rest[size])) {
    let best = { made: 0 };
    for (const layers of new Set(problem.sizes.flatMap((size) => Array.from({ length: most }, (_, k) => Math.floor(rest[size] / (k + 1)))))) {
      if (!layers) continue;
      const counts = {};
      let room = most;
      for (const size of [...problem.sizes].sort((a, b) => rest[b] - rest[a])) {
        counts[size] = Math.min(room, Math.floor(rest[size] / layers));
        room -= counts[size];
      }
      const made = layers * (most - room);
      if (made > best.made) best = { made, counts, layers };
    }
    for (const size of problem.sizes) rest[size] -= best.counts[size] * best.layers;
    parts.push({ counts: best.counts, layers: best.layers });
  }
  return parts;
}

/** Hiệu suất dè dặt để đoán chiều dài khi chưa giác: thuật toán thường đạt hơn mức này, nên sơ đồ gợi ý nằm lọt bàn. */
const SAFE_USE = 0.65;

/** Số bộ gợi ý cho một sơ đồ. Có chiều dài bàn cắt thì bớt bộ tới khi ước lượng vừa bàn; ít nhất vẫn là một bộ. */
export function suggestCounts(problem, settings) {
  const kit = (size) => problem.types.reduce((total, type) => total + (type.size === size ? type.area * type.quantity : 0), 0);
  for (let most = settings.maxSets ?? DEFAULT_SETS; ; most--) {
    const { counts } = splitOrder(problem, most)[0];
    const length = Object.entries(counts).reduce((total, [size, count]) => total + count * kit(size), 0) / (problem.W * SAFE_USE);
    if (most <= 1 || !settings.tableLength || length <= settings.tableLength) return counts;
  }
}

function spreadsFor(layers, most) {
  const full = Array(Math.floor(layers / most)).fill(most);
  return layers % most ? [...full, layers % most] : full;
}

/** Thử số bộ mỗi sơ đồ từ nhiều xuống ít, bỏ phương án dài quá bàn cắt, tới khi đủ số phương án. */
export function solve(source, settings, progress = () => {}) {
  const theta = chooseTheta(source, settings), problem = turnProblem(source, theta);
  const most = Math.min(settings.maxSets ?? DEFAULT_SETS, problem.sizes.reduce((total, size) => total + problem.order[size], 0));
  const cache = new Map(), plans = [], seen = new Set();
  const nested = (counts) => {
    const key = JSON.stringify(counts);
    if (!cache.has(key)) cache.set(key, nestAll(problem, setsFrom(counts), settings));
    return cache.get(key);
  };
  const add = (parts, rank, name) => {
    const markers = parts.map(({ counts, layers }, i) => ({
      id: i + 1, spreads: spreadsFor(layers, settings.maxLayers ?? DEFAULT_LAYERS), sets: setsFrom(counts),
      placed: nested(counts)[rank].placed.map((piece) => ({ ...piece })),
    }));
    plans.push({ name, theta, markers });
  };
  const fits = (counts, rank) => !settings.tableLength || nested(counts)[rank].length <= settings.tableLength;

  const feasible = [];
  // Có giới hạn bàn cắt thì phải thử từng mức; không thì cách nhau 2 bộ cho các phương án khác hẳn nhau.
  const stride = settings.tableLength || most <= PLANS ? 1 : 2;
  for (let sets = most; sets >= 1 && plans.length < PLANS; sets -= stride) {
    const parts = splitOrder(problem, sets), key = JSON.stringify(parts);
    if (seen.has(key)) continue;
    seen.add(key);
    const ok = parts.every(({ counts }, i) => {
      progress(`Phương án tối đa ${sets} bộ: đang giác sơ đồ ${i + 1}/${parts.length}`);
      return fits(counts, 0);
    });
    if (!ok) continue;
    feasible.push({ parts, sets });
    add(parts, 0, `Tối đa ${sets} bộ mỗi sơ đồ`);
  }
  if (!plans.length) throw new Error(`Không giác được sơ đồ nào ngắn hơn bàn cắt ${settings.tableLength} mm, kể cả sơ đồ 1 bộ. Hãy tăng chiều dài bàn cắt.`);
  // Giới hạn quá chặt thì ít cách phối cỡ: bù bằng cách giác khác của cùng kế hoạch.
  for (let rank = 1; rank < ORDERS.length; rank++) {
    for (const { parts, sets } of feasible) {
      if (plans.length < PLANS && parts.every(({ counts }) => fits(counts, rank))) add(parts, rank, `Tối đa ${sets} bộ, cách giác ${rank + 1}`);
    }
  }
  return plans;
}

/** Ba giá trị phần mềm đề xuất, lấy từ chính phương án: đủ dùng và không dư. */
export const proposedLimits = (problem, markers) => ({
  maxLayers: Math.max(...markers.flatMap((marker) => marker.spreads)),
  maxSets: Math.max(...markers.map((marker) => Object.values(countSizes(marker.sets)).reduce((a, b) => a + b, 0))),
  tableLength: Math.ceil(Math.max(...markers.map((marker) => markerLength(problem, marker.placed))) / 10) * 10,
});
