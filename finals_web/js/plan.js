// Luật của đề chung kết: đọc đầu vào, đổi qua lại JSON kết quả, kiểm tra hợp lệ và tính chỉ tiêu.
// Tệp này không đụng tới giao diện, nên chạy được trong trang, trong worker và trong Node.
//
// Chi tiết đã đặt có dạng { type, set, turned, x, y, locked }:
// Cả kết quả dùng chung một góc gốc θ. turnProblem() xoay sẵn mọi rập theo θ, nên phần còn lại chỉ còn hai trường hợp:
//   turned = false (góc θ): đỉnh vải = (x + px, y + py);  turned = true (góc θ + 180°): đỉnh vải = (x − px, y − py).
// Chi tiết đọc từ tệp kết quả có thêm `raw`: đúng các đỉnh ghi trong tệp, lệch rập gốc tối đa 0,01 mm. Mọi phép chấm dùng
// `raw` khi có; sửa vị trí thì phải bỏ nó đi.

export const SIZES = ["S", "M", "L", "XL"];
export const SIZE_COLORS = { S: "#F08A7B", M: "#8FB3E8", L: "#7CC6B5", XL: "#B7A2E3" };
export const MODES = { one: "Tất cả 1 chiều", set: "Mỗi bộ 1 chiều", free: "Tự do (xoay 180°)" };
export const TOLERANCE = 0.01;  // mm, mục 6 của đề

/** Đưa góc (độ) về [0, 360). */
export const wrap = (angle) => ((angle % 360) + 360) % 360;

const sum = (values) => values.reduce((total, value) => total + value, 0);
const isPoint = (point) => Array.isArray(point) && point.length === 2 && point.every(Number.isFinite);

export function bounds(points) {
  let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
  for (const [x, y] of points) {
    if (x < x0) x0 = x;
    if (x > x1) x1 = x;
    if (y < y0) y0 = y;
    if (y > y1) y1 = y;
  }
  return { x0, y0, x1, y1, w: x1 - x0, h: y1 - y0, cx: (x0 + x1) / 2, cy: (y0 + y1) / 2 };
}

function polygonArea(points) {
  return Math.abs(sum(points.map(([x, y], i) => {
    const [u, v] = points[(i + 1) % points.length];
    return x * v - u * y;
  }))) / 2;
}

/* ------------------------------------------------------------------ đầu vào */

/** Kiểm tra JSON đề và trả { W, order, sizes, types }. Báo lỗi bằng câu người dùng đọc được. */
export function readProblem(data) {
  const fail = (message) => { throw new Error(message); };
  if (!data || typeof data !== "object" || Array.isArray(data)) fail("Đầu vào phải là một đối tượng JSON.");
  if (!(Number.isFinite(data.W) && data.W > 0)) fail("Thiếu khổ vải W, hoặc W không phải số dương.");
  if (!data.order || typeof data.order !== "object") fail("Thiếu đơn hàng `order`.");
  if (!Array.isArray(data.pieces) || !data.pieces.length) fail("Thiếu danh sách chi tiết `pieces`.");
  for (const [size, count] of Object.entries(data.order)) {
    if (!SIZES.includes(size)) fail(`Đơn hàng có cỡ lạ: ${size}. Đề chỉ dùng S, M, L, XL.`);
    if (!Number.isInteger(count) || count < 0) fail(`Số lượng cỡ ${size} phải là số nguyên không âm.`);
  }
  const seen = new Set();
  const kinds = data.pieces.map((piece, index) => {
    const name = `Chi tiết ${piece?.id ?? `thứ ${index + 1}`} cỡ ${piece?.size ?? "?"}`;
    if (!(typeof piece?.id === "string" && piece.id) && !Number.isFinite(piece?.id)) fail(`${name}: thiếu id.`);
    if (!SIZES.includes(piece.size)) fail(`${name}: cỡ phải là S, M, L hoặc XL.`);
    if (!Number.isInteger(piece.quantity) || piece.quantity < 0) fail(`${name}: quantity phải là số nguyên không âm.`);
    if (!Array.isArray(piece.vertices) || piece.vertices.length < 3 || !piece.vertices.every(isPoint)) fail(`${name}: vertices phải có ít nhất 3 đỉnh [x, y].`);
    const key = keyOf(piece.size, piece.id);
    if (seen.has(key)) fail(`${name}: bị khai báo hai lần.`);
    seen.add(key);
    const points = piece.vertices, area = polygonArea(points);
    if (!(area > 0)) fail(`${name}: diện tích bằng 0.`);
    return { id: piece.id, size: piece.size, quantity: piece.quantity, area, color: SIZE_COLORS[piece.size], ...shapeOf(points) };
  });
  // Chi tiết có quantity = 0 không thuộc bộ nào nên bỏ qua.
  const types = kinds.filter((type) => type.quantity).map((type, index) => ({ index, ...type }));
  const sizes = SIZES.filter((size) => data.order[size] > 0);
  if (!sizes.length) fail("Đơn hàng không có sản phẩm nào.");
  for (const size of sizes) if (!types.some((type) => type.size === size)) fail(`Đơn hàng có cỡ ${size} nhưng không có chi tiết cỡ ${size}.`);
  return { W: data.W, order: data.order, sizes, types, theta: 0 };
}

/** Khóa tra chi tiết. Đề có thể ghi id bằng số, còn tệp kết quả ghi cùng tên đó bằng chuỗi. */
const keyOf = (size, id) => JSON.stringify([size, String(id)]);

/** JSON đầu vào gửi máy chủ: đúng các chi tiết và thứ tự của `problem` (θ = 0), vì máy chủ trả chi tiết theo số thứ tự. */
export const toInput = ({ W, order, types }) => ({ W, order, pieces: types.map(({ id, size, quantity, points }) => ({ id, size, quantity, vertices: points })) });

const shapeOf = (points) => {
  const box = bounds(points);
  return { points, box, core: interiorPoint(points, box) };
};

/** Bản của `problem` (đọc từ readProblem, tức θ = 0) với mọi rập đã xoay ngược kim đồng hồ `theta` độ. */
export function turnProblem(problem, theta) {
  const angle = wrap(theta);
  if (!angle) return problem;
  // Góc vuông tính bằng số nguyên để không thêm sai số làm tròn.
  const [c, s] = angle % 90 ? [Math.cos((angle * Math.PI) / 180), Math.sin((angle * Math.PI) / 180)] : [[1, 0], [0, 1], [-1, 0], [0, -1]][angle / 90];
  return { ...problem, theta: angle, types: problem.types.map((type) => ({ ...type, ...shapeOf(type.points.map(([x, y]) => [c * x - s * y, s * x + c * y])) })) };
}

/** Góc thật của một chi tiết đã đặt, so với file rập. */
export const angleOf = (problem, piece) => wrap(problem.theta + (piece.turned ? 180 : 0));

/** Một điểm chắc chắn nằm trong đa giác: giữa đoạn trong dài nhất của vài đường ngang. */
function interiorPoint(points, box) {
  let best = { width: -1, point: points[0] };
  for (const part of [0.5, 0.31, 0.69, 0.13, 0.87]) {
    const y = box.y0 + box.h * part;
    const cuts = points.flatMap(([x0, y0], i) => {
      const [x1, y1] = points[(i + 1) % points.length];
      return y0 > y !== y1 > y ? [x0 + ((x1 - x0) * (y - y0)) / (y1 - y0)] : [];
    }).sort((a, b) => a - b);
    for (let i = 0; i + 1 < cuts.length; i += 2) {
      const width = cuts[i + 1] - cuts[i];
      if (width > best.width) best = { width, point: [(cuts[i] + cuts[i + 1]) / 2, y] };
    }
  }
  return best.point;
}

/* ------------------------------------------------------------------ hình học */

export const at = (piece, [x, y]) => (piece.turned ? [piece.x - x, piece.y - y] : [piece.x + x, piece.y + y]);
export const outline = (problem, piece) => piece.raw ?? problem.types[piece.type].points.map((point) => at(piece, point));

export function placedBox(problem, piece) {
  if (piece.raw) return bounds(piece.raw);
  const { x0, y0, x1, y1 } = problem.types[piece.type].box;
  return piece.turned
    ? { x0: piece.x - x1, y0: piece.y - y1, x1: piece.x - x0, y1: piece.y - y0 }
    : { x0: piece.x + x0, y0: piece.y + y0, x1: piece.x + x1, y1: piece.y + y1 };
}

/** Dài sơ đồ: từ x = 0 tới điểm xa nhất của các chi tiết. */
export const markerLength = (problem, placed) => Math.max(0, ...placed.map((piece) => placedBox(problem, piece).x1));

/** Điểm nằm trong đa giác và cách đường viền hơn dung sai. */
function deepInside([x, y], polygon) {
  let hit = false;
  for (let i = 0, j = polygon.length - 1; i < polygon.length; j = i++) {
    const [x0, y0] = polygon[j], [x1, y1] = polygon[i];
    if (y0 > y !== y1 > y && x < ((x1 - x0) * (y - y0)) / (y1 - y0) + x0) hit = !hit;
  }
  if (!hit) return false;
  for (let i = 0, j = polygon.length - 1; i < polygon.length; j = i++) {
    const [x0, y0] = polygon[j], dx = polygon[i][0] - x0, dy = polygon[i][1] - y0;
    const t = Math.max(0, Math.min(1, ((x - x0) * dx + (y - y0) * dy) / (dx * dx + dy * dy || 1)));
    if (Math.hypot(x - x0 - t * dx, y - y0 - t * dy) <= TOLERANCE) return false;
  }
  return true;
}

/** Có đoạn nào của `a` đi sâu vào trong `b` không. Mỗi cạnh được chia tại các giao điểm rồi thử giữa từng đoạn. */
function enters(a, b, window) {
  for (let i = 0; i < a.length; i++) {
    const p = a[i], q = a[(i + 1) % a.length];
    if (Math.max(p[0], q[0]) < window.x0 || Math.min(p[0], q[0]) > window.x1 ||
      Math.max(p[1], q[1]) < window.y0 || Math.min(p[1], q[1]) > window.y1) continue;
    if (deepInside(p, b)) return true;
    const rx = q[0] - p[0], ry = q[1] - p[1], cuts = [0, 1];
    for (let j = 0; j < b.length; j++) {
      const u = b[j], v = b[(j + 1) % b.length], sx = v[0] - u[0], sy = v[1] - u[1];
      const cross = rx * sy - ry * sx;
      if (Math.abs(cross) < 1e-12) continue;
      const t = ((u[0] - p[0]) * sy - (u[1] - p[1]) * sx) / cross;
      const s = ((u[0] - p[0]) * ry - (u[1] - p[1]) * rx) / cross;
      if (t > 0 && t < 1 && s >= 0 && s <= 1) cuts.push(t);
    }
    cuts.sort((x, y) => x - y);
    for (let k = 1; k < cuts.length; k++) {
      const t = (cuts[k - 1] + cuts[k]) / 2;
      if (deepInside([p[0] + t * rx, p[1] + t * ry], b)) return true;
    }
  }
  return false;
}

/** Hai chi tiết đã đặt có chồng nhau quá 0,01 mm không. Chạm nhau thì được. */
export function overlaps(problem, first, second) {
  const a = placedBox(problem, first), b = placedBox(problem, second);
  const window = { x0: Math.max(a.x0, b.x0), y0: Math.max(a.y0, b.y0), x1: Math.min(a.x1, b.x1), y1: Math.min(a.y1, b.y1) };
  if (window.x1 - window.x0 <= TOLERANCE || window.y1 - window.y0 <= TOLERANCE) return false;
  const p = outline(problem, first), q = outline(problem, second);
  return deepInside(at(first, problem.types[first.type].core), q) || deepInside(at(second, problem.types[second.type].core), p) ||
    enters(p, q, window) || enters(q, p, window);
}

/** Khe nhỏ nhất giữa hai chi tiết (mm) và hai điểm gần nhau nhất; chồng nhau thì khe bằng 0 và `overlap` là true. */
export function measureGap(problem, first, second) {
  const a = outline(problem, first), b = outline(problem, second);
  const best = { distance: Infinity, from: a[0], to: b[0], overlap: overlaps(problem, first, second) };
  const scan = (points, polygon, flip) => {
    for (const point of points) {
      polygon.forEach(([x0, y0], i) => {
        const [x1, y1] = polygon[(i + 1) % polygon.length], dx = x1 - x0, dy = y1 - y0;
        const t = Math.max(0, Math.min(1, ((point[0] - x0) * dx + (point[1] - y0) * dy) / (dx * dx + dy * dy || 1)));
        const near = [x0 + t * dx, y0 + t * dy], distance = Math.hypot(point[0] - near[0], point[1] - near[1]);
        if (distance < best.distance) Object.assign(best, { distance, from: flip ? near : point, to: flip ? point : near });
      });
    }
  };
  scan(a, b, false);
  scan(b, a, true);
  return best.overlap ? { ...best, distance: 0 } : best;
}

/** Mọi cặp chồng nhau trong một sơ đồ, dạng cặp chỉ số. */
export function overlappingPairs(problem, placed) {
  const order = placed.map((piece, i) => ({ i, box: placedBox(problem, piece) })).sort((a, b) => a.box.x0 - b.box.x0);
  const pairs = [];
  order.forEach(({ i, box }, k) => {
    for (let next = k + 1; next < order.length && order[next].box.x0 < box.x1 - TOLERANCE; next++) {
      if (overlaps(problem, placed[i], placed[order[next].i])) pairs.push([i, order[next].i]);
    }
  });
  return pairs;
}

/* ------------------------------------------------------------------ đủ bộ */

/** Chi tiết còn thiếu của từng bộ: [{ set, size, type, count }]. `count` âm là thừa. */
export function missingPieces(problem, marker) {
  const have = new Map();
  for (const piece of marker.placed) {
    const key = `${piece.set}/${piece.type}`;
    have.set(key, (have.get(key) ?? 0) + 1);
  }
  return marker.sets.flatMap(({ id, size }) => problem.types.filter((type) => type.size === size)
    .map((type) => ({ set: id, size, type: type.index, count: type.quantity - (have.get(`${id}/${type.index}`) ?? 0) }))
    .filter(({ count }) => count));
}

export const countSizes = (sets) => Object.fromEntries(SIZES.map((size) => [size, sets.filter((set) => set.size === size).length]));

/* ------------------------------------------------------------------ JSON kết quả */

const round = (value) => Number(value.toFixed(6));

/** Đổi các sơ đồ sang đúng định dạng mục 3.2 của đề. */
export function toResult(problem, markers) {
  return {
    markers: markers.map(({ id, spreads }) => ({ marker_id: id, spreads })),
    placements: markers.flatMap((marker) => marker.placed.map((piece) => ({
      marker_id: marker.id, set_id: piece.set, size: problem.types[piece.type].size, piece_id: problem.types[piece.type].id,
      vertices: outline(problem, piece).map((point) => point.map(round)),
    }))),
  };
}

/** Khớp các đỉnh kết quả với rập (đã xoay θ) ở θ hoặc θ + 180°; null khi sai hình, sai góc hoặc bị lật. */
function fit(type, vertices) {
  const n = type.points.length;
  if (vertices.length !== n) return null;
  const mean = (points, axis) => sum(points.map((point) => point[axis])) / n;
  for (const turned of [false, true]) {
    const sign = turned ? -1 : 1;
    const x = mean(vertices, 0) - sign * mean(type.points, 0), y = mean(vertices, 1) - sign * mean(type.points, 1);
    if (type.points.every(([px, py], i) => Math.hypot(x + sign * px - vertices[i][0], y + sign * py - vertices[i][1]) <= TOLERANCE)) return { turned, x, y };
  }
  return null;
}

/** Đo góc gốc θ từ các đỉnh trong tệp, trong [0, 180). `items` là [{ type, vertices }]. */
function measureTheta(items) {
  const centred = (points) => {
    const x = sum(points.map((point) => point[0])) / points.length, y = sum(points.map((point) => point[1])) / points.length;
    return points.map((point) => [point[0] - x, point[1] - y]);
  };
  const turns = items.map(({ type, vertices }) => {
    const p = centred(type.points), q = centred(vertices);
    return { size: type.area, dot: sum(p.map(([x, y], i) => x * q[i][0] + y * q[i][1])), cross: sum(p.map(([x, y], i) => x * q[i][1] - y * q[i][0])) };
  }).sort((a, b) => b.size - a.size);
  if (!turns.length) return 0;
  // Chi tiết lớn nhất cho hướng gần đúng; mọi chi tiết cùng trục với nó góp vào số đo cuối.
  const lead = turns[0], axis = Math.atan2(lead.cross, lead.dot);
  let dot = 0, cross = 0;
  for (const turn of turns) {
    const gap = Math.sin(Math.atan2(turn.cross, turn.dot) - axis), sign = Math.cos(Math.atan2(turn.cross, turn.dot) - axis) < 0 ? -1 : 1;
    if (Math.abs(gap) < 1e-3) { dot += sign * turn.dot; cross += sign * turn.cross; }
  }
  return wrap((Math.atan2(cross, dot) * 180) / Math.PI) % 180;
}

/**
 * Đọc JSON kết quả thành các sơ đồ. Mục không đọc được nằm trong `errors`.
 * Tệp không ghi góc, nên θ đo từ đỉnh, trừ khi người dùng đã nhập `settings.theta`. Trả kèm `problem` đã xoay theo θ.
 */
export function fromResult(source, result, settings = {}) {
  if (!Array.isArray(result?.markers) || !Array.isArray(result?.placements)) throw new Error("Kết quả phải có hai danh sách `markers` và `placements`.");
  const shapes = new Map(source.types.map((type) => [keyOf(type.size, type.id), type]));
  const items = result.placements.map((item) => ({ type: shapes.get(keyOf(item?.size, item?.piece_id)), vertices: item?.vertices }))
    .filter(({ type, vertices }) => type && Array.isArray(vertices) && vertices.length === type.points.length && vertices.every(isPoint));
  const fitting = (problem) => items.filter(({ type, vertices }) => fit(problem.types[type.index], vertices)).length;
  let problem = turnProblem(source, settings.theta ?? 0);
  if (settings.theta == null && fitting(problem) < items.length) {
    const measured = turnProblem(source, measureTheta(items));
    if (fitting(measured) > fitting(problem)) problem = measured;
  }
  // Mọi chi tiết đều ở θ + 180° thì đó chính là góc gốc: chế độ tất cả 1 chiều chỉ cần chung một góc.
  if (settings.theta == null && settings.mode === "one" && items.length) {
    const opposite = turnProblem(source, problem.theta + 180);
    if (items.every(({ type, vertices }) => fit(problem.types[type.index], vertices)?.turned)) problem = opposite;
  }
  const errors = [], markers = new Map();
  const extra = Object.keys(result).filter((key) => key !== "markers" && key !== "placements");
  if (extra.length) errors.push(`Tệp chỉ được có hai danh sách markers và placements, đang thừa: ${extra.join(", ")}.`);
  for (const item of result.markers) {
    const id = item?.marker_id;
    if (!Number.isInteger(id)) { errors.push("Có sơ đồ thiếu marker_id nguyên."); continue; }
    if (markers.has(id)) { errors.push(`Sơ đồ ${id} bị khai báo hai lần.`); continue; }
    const spreads = Array.isArray(item.spreads) ? item.spreads : [];
    if (!spreads.length || !spreads.every((layers) => Number.isInteger(layers) && layers > 0)) errors.push(`Sơ đồ ${id}: spreads phải gồm các số lớp nguyên dương.`);
    markers.set(id, { id, spreads: spreads.filter((layers) => Number.isInteger(layers) && layers > 0), sets: [], placed: [] });
  }
  const types = new Map(problem.types.map((type) => [keyOf(type.size, type.id), type]));
  result.placements.forEach((item, index) => {
    const label = `Mục placements thứ ${index + 1} (${item?.piece_id} cỡ ${item?.size})`;
    const marker = markers.get(item?.marker_id), type = types.get(keyOf(item?.size, item?.piece_id));
    if (!marker) return errors.push(`${label}: không có sơ đồ ${item?.marker_id}.`);
    if (!type) return errors.push(`${label}: không có chi tiết này trong rập.`);
    if (!Number.isInteger(item.set_id)) return errors.push(`${label}: set_id phải là số nguyên.`);
    const set = marker.sets.find(({ id }) => id === item.set_id);
    if (!set) marker.sets.push({ id: item.set_id, size: type.size });
    else if (set.size !== type.size) return errors.push(`Sơ đồ ${marker.id}, bộ ${item.set_id}: lẫn cỡ ${set.size} và ${type.size}.`);
    const pose = Array.isArray(item.vertices) && item.vertices.every(isPoint) ? fit(type, item.vertices) : null;
    if (!pose) return errors.push(`${label}: sai hình, bị lật, hoặc góc lệch khỏi góc gốc ${Number(problem.theta.toFixed(3))}° mà không phải 180°.`);
    marker.placed.push({ type: type.index, set: item.set_id, locked: false, ...pose, raw: item.vertices });
  });
  return { problem, markers: [...markers.values()], errors };
}

/* ------------------------------------------------------------------ kiểm tra và chỉ tiêu */

/**
 * Kiểm tra các điều kiện ở mục 6 và tính các chỉ tiêu ở mục 3.2.
 * settings: { mode, theta, maxLayers, maxSets, tableLength, angles } (null là không nhập).
 * `problem` phải đã xoay theo góc gốc của kết quả; `angles` tính so với góc gốc và chỉ xét ở chế độ tự do.
 * `wholeOrder = false` khi chỉ giác một sơ đồ theo tỷ lệ cỡ, lúc đó không so với đơn hàng.
 * Độ dài trong báo cáo tính bằng mm, tỷ lệ từ 0 đến 1.
 */
export function check(problem, markers, settings, { wholeOrder = true, errors: known = [] } = {}) {
  const errors = [...known];
  if (settings.theta != null && Math.abs(Math.sin(((problem.theta - settings.theta) * Math.PI) / 360)) > 1e-9) errors.push(`Góc gốc là ${problem.theta}°, khác ${settings.theta}° đã nhập.`);
  const rows = markers.map((marker) => {
    const { id, placed, sets, spreads } = marker, name = `Sơ đồ ${id}`;
    const length = markerLength(problem, placed);
    const areas = Object.fromEntries(SIZES.map((size) => [size, 0]));
    let outside = 0, turned = 0;
    for (const piece of placed) {
      const type = problem.types[piece.type], box = placedBox(problem, piece);
      areas[type.size] += type.area;
      if (box.x0 < -TOLERANCE || box.y0 < -TOLERANCE || box.y1 > problem.W + TOLERANCE) outside++;
      if (piece.turned) turned++;
    }
    const pairs = overlappingPairs(problem, placed), missing = missingPieces(problem, marker);
    if (!placed.length) errors.push(`${name}: chưa có chi tiết nào.`);
    if (!spreads.length && !known.some((text) => text.startsWith(`${name}: spreads`))) errors.push(`${name}: chưa có bàn trải nào.`);
    if (outside) errors.push(`${name}: ${outside} chi tiết nằm ngoài khổ vải.`);
    if (pairs.length) errors.push(`${name}: ${pairs.length} cặp chi tiết chồng nhau.`);
    for (const set of sets) {
      const lack = missing.filter((item) => item.set === set.id);
      if (lack.length) {
        const list = (sign) => lack.filter((item) => item.count * sign > 0).map((item) => `${Math.abs(item.count)} ${problem.types[item.type].id}`).join(", ");
        errors.push(`${name}, bộ ${set.id} cỡ ${set.size}: ${[list(1) && `thiếu ${list(1)}`, list(-1) && `thừa ${list(-1)}`].filter(Boolean).join("; ")}.`);
      }
      if (settings.mode === "set" && new Set(placed.filter((piece) => piece.set === set.id).map((piece) => piece.turned)).size > 1) {
        errors.push(`${name}, bộ ${set.id}: các chi tiết khác chiều nhau.`);
      }
    }
    if (settings.mode === "free" && settings.angles) {
      const wrong = placed.filter((piece) => (settings.angles[problem.types[piece.type].id] ?? (piece.turned ? 180 : 0)) !== (piece.turned ? 180 : 0));
      const ids = [...new Set(wrong.map((piece) => problem.types[piece.type].id))];
      if (ids.length) errors.push(`${name}: ${wrong.length} chi tiết khác góc đã đặt riêng (${ids.join(", ")}).`);
    }
    if (settings.mode === "one" && turned) errors.push(`${name}: ${turned} chi tiết bị xoay 180° so với góc gốc trong chế độ tất cả 1 chiều.`);
    if (settings.maxSets && sets.length > settings.maxSets) errors.push(`${name}: ${sets.length} bộ, quá giới hạn ${settings.maxSets}.`);
    if (settings.tableLength && length > settings.tableLength + TOLERANCE) errors.push(`${name}: dài ${length.toFixed(1)} mm, quá bàn cắt ${settings.tableLength} mm.`);
    if (settings.maxLayers && spreads.some((layers) => layers > settings.maxLayers)) errors.push(`${name}: có bàn trải quá ${settings.maxLayers} lớp.`);
    const area = sum(Object.values(areas)), layers = sum(spreads);
    return { id, length, area, areas, layers, spreads, counts: countSizes(sets), sets: sets.length, efficiency: length ? area / (length * problem.W) : 0, pairs, missing };
  });

  const made = Object.fromEntries(SIZES.map((size) => [size, sum(rows.map((row) => row.counts[size] * row.layers))]));
  if (wholeOrder) {
    for (const size of SIZES) {
      const want = problem.order[size] ?? 0;
      if (made[size] !== want) errors.push(`Cỡ ${size}: cắt được ${made[size]}, đơn hàng cần ${want}.`);
    }
  }
  const fabric = sum(rows.map((row) => row.length * row.layers)), used = sum(rows.map((row) => row.area * row.layers));
  const products = sum(Object.values(made));
  const bySize = Object.fromEntries(SIZES.filter((size) => made[size]).map((size) =>
    [size, sum(rows.map((row) => (row.area ? (row.length * row.layers * row.areas[size]) / row.area : 0))) / made[size]]));
  return {
    valid: !errors.length, errors, rows, made, products, fabric, bySize,
    spreads: sum(rows.map((row) => row.spreads.length)),
    efficiency: fabric ? used / (fabric * problem.W) : 0,
    average: products ? fabric / products : 0,
    waste: fabric - used / problem.W,
  };
}
