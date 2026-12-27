import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { check, fromResult, markerLength, measureGap, overlaps, readProblem, toInput, toResult } from "../js/plan.js";
import { nest, setsFrom, solve, suggestCounts } from "../js/solver.js";

const FREE = { mode: "free", maxLayers: null, maxSets: null, tableLength: null, angles: {} };
const rectangle = (w, h) => [[0, 0], [w, 0], [w, h], [0, h]];
const piece = (type, x, y, turned = false, set = 1) => ({ type, set, turned, x, y, locked: false });

// Ví dụ 1 ở mục 3.3 của đề.
const example = { W: 1500, order: { S: 60, M: 30 }, pieces: [
  { id: "R1", size: "S", quantity: 1, vertices: rectangle(60, 80) },
  { id: "R1", size: "M", quantity: 1, vertices: rectangle(64, 84) }] };
const answer = () => ({ markers: [{ marker_id: 1, spreads: [30] }], placements: [
  { marker_id: 1, set_id: 1, size: "S", piece_id: "R1", vertices: [[0, 0], [60, 0], [60, 80], [0, 80]] },
  { marker_id: 1, set_id: 2, size: "S", piece_id: "R1", vertices: [[120, 80], [60, 80], [60, 0], [120, 0]] },
  { marker_id: 1, set_id: 3, size: "M", piece_id: "R1", vertices: [[120, 0], [184, 0], [184, 84], [120, 84]] }] });
const judge = (result, settings = FREE, input = example) => {
  const { problem, markers, errors } = fromResult(readProblem(input), result, settings);
  return check(problem, markers, settings, { errors });
};

test("ví dụ 1 của đề hợp lệ, dài 184 mm, đủ 90 sản phẩm", () => {
  const report = judge(answer());
  assert.deepEqual(report.errors, []);
  assert.equal(report.rows[0].length, 184);
  assert.equal(report.products, 90);
  assert.equal(report.fabric, 184 * 30);
  // Định mức từng cỡ nhân số lượng phải cộng lại đúng tổng vải.
  assert.ok(Math.abs(report.bySize.S * 60 + report.bySize.M * 30 - report.fabric) < 1e-6);
  assert.deepEqual(toResult(readProblem(example), fromResult(readProblem(example), answer()).markers), answer());
});

test("chế độ chiều: 1 chiều loại góc 180°, mỗi bộ 1 chiều thì được", () => {
  assert.match(judge(answer(), { ...FREE, mode: "one" }).errors[0], /xoay 180°/);
  assert.ok(judge(answer(), { ...FREE, mode: "set" }).valid);
});

test("loại thiếu chi tiết, sai đơn hàng, vượt giới hạn, lật và sai hình", () => {
  const missing = answer();
  missing.placements.pop();
  assert.ok(judge(missing).errors.some((text) => text.startsWith("Cỡ M")));
  const layers = answer();
  layers.markers[0].spreads = [31];
  assert.equal(judge(layers).errors.length, 2);
  for (const limit of [{ maxLayers: 29 }, { maxSets: 2 }, { tableLength: 183 }]) assert.equal(judge(answer(), { ...FREE, ...limit }).errors.length, 1);
  const flipped = answer();
  flipped.placements[0].vertices = [[60, 0], [0, 0], [0, 80], [60, 80]];
  assert.ok(judge(flipped).errors.some((text) => text.includes("lật")));
  const twoPieces = { ...example, pieces: [{ ...example.pieces[0], quantity: 2 }, example.pieces[1]] };
  assert.ok(judge(answer(), FREE, twoPieces).errors.some((text) => text.includes("thiếu 1 R1")));
});

test("chồng nhau: chạm được, lệch 0,009 mm được, 0,02 mm thì không", () => {
  const problem = readProblem(example), first = piece(0, 0, 0);
  assert.equal(overlaps(problem, first, piece(0, 60, 0)), false);
  assert.equal(overlaps(problem, first, piece(0, 59.991, 0)), false);
  assert.equal(overlaps(problem, first, piece(0, 59.96, 0)), true);
  assert.equal(overlaps(problem, first, piece(0, 0, 0)), true);
});

test("chồng nhau: hình chữ thập không có đỉnh nào nằm trong nhau, và chi tiết nằm gọn trong hõm", () => {
  const problem = readProblem({ W: 1500, order: { S: 1 }, pieces: [
    { id: "NGANG", size: "S", quantity: 1, vertices: rectangle(300, 20) }, { id: "DOC", size: "S", quantity: 1, vertices: rectangle(20, 300) },
    { id: "U", size: "S", quantity: 1, vertices: [[0, 0], [100, 0], [100, 100], [80, 100], [80, 20], [20, 20], [20, 100], [0, 100]] },
    { id: "VUONG", size: "S", quantity: 1, vertices: rectangle(60, 80) }] });
  assert.equal(overlaps(problem, piece(0, 0, 100), piece(1, 100, 0)), true);
  assert.equal(overlaps(problem, piece(2, 0, 0), piece(3, 20, 20)), false);
  assert.equal(overlaps(problem, piece(2, 0, 0), piece(3, 20, 19)), true);
});

test("đầu vào hỏng bị từ chối", () => {
  for (const bad of [null, [], {}, { W: 1500, order: { S: 1 }, pieces: [] }, { ...example, order: { S: 1.5 } }, { ...example, order: { XL: 3 } }]) {
    assert.throws(() => readProblem(bad), Error);
  }
});

const folder = new URL("../data/", import.meta.url);

test("bàn cắt ngắn được tuân theo; bàn quá ngắn thì báo lỗi", () => {
  const problem = readProblem(JSON.parse(readFileSync(new URL("228.json", folder), "utf8")));
  for (const plan of solve(problem, { ...FREE, tableLength: 3500 })) assert.ok(plan.markers.every((marker) => markerLength(problem, marker.placed) <= 3500));
  assert.throws(() => solve(problem, { ...FREE, tableLength: 300 }), /bàn cắt/);
});

test("giác lại giữ nguyên chi tiết đã khóa và đủ bộ, kể cả chế độ mỗi bộ 1 chiều", () => {
  const problem = readProblem(JSON.parse(readFileSync(new URL("228.json", folder), "utf8")));
  const sets = setsFrom({ S: 1, M: 1 }), settings = { ...FREE, mode: "set" };
  const locked = nest(problem, sets, settings, []).slice(0, 2).map((item) => ({ ...item, x: item.x + 700.123, locked: true }));
  const placed = nest(problem, sets, settings, locked);
  for (const item of locked) assert.ok(placed.some((other) => other.locked && other.x === item.x && other.y === item.y && other.type === item.type));
  assert.deepEqual(check(problem, [{ id: 1, spreads: [1], sets, placed }], settings, { wholeOrder: false }).errors, []);
});

test("chấm đúng tọa độ trong tệp: đỉnh lệch dưới 0,01 mm so với rập nhưng đè lên chi tiết bên cạnh", () => {
  const shifted = answer();
  shifted.placements[0].vertices[1][0] += 0.013;  // Khớp rập trong dung sai nhờ trung bình bốn đỉnh, nhưng góc lấn sang bộ 2.
  shifted.placements[0].vertices[2][0] += 0.013;
  assert.ok(judge(shifted).errors.some((text) => text.includes("chồng nhau")));
});

test("góc đặt riêng và khóa thừa trong tệp đều bị báo", () => {
  assert.ok(judge(answer(), { ...FREE, angles: { R1: 180 } }).errors.some((text) => text.includes("góc đã đặt riêng")));
  assert.ok(judge({ ...answer(), note: 1 }).errors.some((text) => text.includes("note")));
});

/** Xoay cả tệp kết quả quanh gốc rồi dời lại vào khổ vải; vẫn cùng một cách xếp nhưng góc gốc khác. */
const spin = (result, degrees) => {
  const c = Math.cos((degrees * Math.PI) / 180), s = Math.sin((degrees * Math.PI) / 180);
  const placements = result.placements.map((item) => ({ ...item, vertices: item.vertices.map(([x, y]) => [c * x - s * y, s * x + c * y]) }));
  const all = placements.flatMap((item) => item.vertices), x0 = Math.min(...all.map(([x]) => x)), y0 = Math.min(...all.map(([, y]) => y));
  return { ...result, placements: placements.map((item) => ({ ...item, vertices: item.vertices.map(([x, y]) => [Number((x - x0).toFixed(6)), Number((y - y0).toFixed(6))]) })) };
};

test("góc gốc bất kỳ: đo được từ tệp, chi tiết lệch 180° so với góc gốc vẫn hợp lệ", () => {
  for (const degrees of [0.02, 17.3, 30, 90, 163.25]) {
    const turned = spin(answer(), degrees), { problem } = fromResult(readProblem(example), turned, FREE);
    assert.ok(Math.abs(problem.theta - degrees) < 1e-3, `${problem.theta} khác ${degrees}`);
    assert.deepEqual(judge(turned).errors, []);
    assert.ok(judge(turned, { ...FREE, mode: "set" }).valid);
    assert.ok(!judge(turned, { ...FREE, mode: "one" }).valid);
  }
});

test("tất cả 1 chiều: chung một góc nào cũng được, kể cả 180°; một chi tiết ở θ + 90° thì không", () => {
  const same = answer();
  same.placements[1].vertices = [[60, 0], [120, 0], [120, 80], [60, 80]];
  for (const degrees of [0, 30, 180, 210]) assert.deepEqual(judge(spin(same, degrees), { ...FREE, mode: "one" }).errors, []);
  same.placements[0].vertices = [[400, 0], [400, 60], [320, 60], [320, 0]];
  for (const mode of ["one", "set", "free"]) assert.ok(!judge(same, { ...FREE, mode }).valid);
});

test("góc gốc người dùng nhập phải được tuân theo", () => {
  assert.ok(judge(spin(answer(), 30), { ...FREE, theta: 30 }).valid);
  assert.ok(!judge(spin(answer(), 30), { ...FREE, theta: 31 }).valid);
  const problem = readProblem(JSON.parse(readFileSync(new URL("PPJ-QJM-002-100CT.json", folder), "utf8")));
  for (const plan of solve(problem, { ...FREE, mode: "one", theta: 90, maxSets: 2 })) assert.equal(plan.theta, 90);
});

test("đo khe: cách 1 mm, chạm nhau, chồng nhau và cách chéo góc", () => {
  const problem = readProblem(example), at = (x, y) => measureGap(problem, piece(0, 0, 0), piece(0, x, y));
  assert.ok(Math.abs(at(61, 0).distance - 1) < 1e-9);
  assert.ok(Math.abs(at(63, 84).distance - 5) < 1e-9);
  assert.deepEqual([at(60, 0).distance, at(60, 0).overlap], [0, false]);
  assert.deepEqual([at(50, 0).distance, at(50, 0).overlap], [0, true]);
});

test("đầu vào lạ mà hợp lệ: id là số, quantity 0, đa giác khép kín, đỉnh theo chiều kim đồng hồ", () => {
  const input = { W: 1500, order: { S: 2 }, pieces: [
    { id: 9, size: "S", quantity: 0, vertices: rectangle(10, 10) },
    { id: 1, size: "S", quantity: 1, vertices: [...rectangle(60, 80), [0, 0]] },
    { id: 2, size: "S", quantity: 1, vertices: rectangle(30, 80).reverse() }] };
  const problem = readProblem(input);
  assert.deepEqual(problem.types.map(({ index, id }) => [index, id]), [[0, 1], [1, 2]]);
  // Máy chủ trả chi tiết theo số thứ tự, nên đầu vào gửi đi phải cùng thứ tự với `types`.
  assert.deepEqual(toInput(problem), { ...input, pieces: input.pieces.slice(1) });
  const markers = [{ id: 1, spreads: [2], sets: [{ id: 1, size: "S" }], placed: [piece(0, 0, 0), piece(1, 90, 80, true)] }];
  assert.deepEqual(check(problem, markers, FREE).errors, []);
  const result = JSON.parse(JSON.stringify(toResult(problem, markers)));
  assert.equal(result.placements[0].piece_id, 1);
  assert.equal(result.placements[0].vertices.length, 5);
  assert.deepEqual(judge(result, FREE, input).errors, []);
  result.placements[0].piece_id = "1";
  assert.deepEqual(judge(result, FREE, input).errors, []);
  assert.throws(() => readProblem({ ...input, pieces: [...input.pieces, { ...input.pieces[1], id: "1" }] }), /hai lần/);
  assert.throws(() => readProblem({ ...input, pieces: input.pieces.slice(0, 1) }), /không có chi tiết cỡ S/);
});

test("sơ đồ không có bàn trải nào bị báo đúng một lần", () => {
  const extra = answer();
  extra.markers.push({ marker_id: 2, spreads: [] });
  extra.placements.push({ ...extra.placements[0], marker_id: 2 });
  assert.equal(judge(extra).errors.length, 1);
  const { problem, markers } = fromResult(readProblem(example), extra);
  assert.match(check(problem, markers, FREE).errors.join(), /Sơ đồ 2: chưa có bàn trải/);
});

test("gợi ý số bộ theo chiều dài bàn cắt, kể cả khi để trống ô số bộ", () => {
  const problem = readProblem(JSON.parse(readFileSync(new URL("228.json", folder), "utf8")));
  const sets = (settings) => Object.values(suggestCounts(problem, { ...FREE, ...settings })).reduce((a, b) => a + b, 0);
  assert.equal(sets({}), 6);
  assert.ok(sets({ tableLength: 4000 }) < sets({ tableLength: 8000 }) || sets({ tableLength: 8000 }) < 8);
  assert.ok(sets({ tableLength: 4000 }) >= 1 && sets({ tableLength: 4000 }) <= 4);
  assert.ok(sets({ tableLength: 8000, maxSets: 2 }) <= 2);
  assert.equal(sets({ tableLength: 100 }), 1);
});
