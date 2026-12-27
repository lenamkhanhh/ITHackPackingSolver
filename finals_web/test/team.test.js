import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { check, fromResult, readProblem } from "../js/plan.js";
import { reportHtml, teamHtml } from "../js/report.js";
import { TEAM, fillFooter, memberLines } from "../js/team.js";

const sample = { name: "Đội <A>", members: [{ name: "Người & Một", id: "001" }, { name: "Người Hai", id: "" }, { name: " ", id: "3" }] };

/** Chân trang giả, đủ cho fillFooter. */
function fakeFooter() {
  const name = {}, list = { items: [], hidden: true, replaceChildren(...items) { this.items = items; } };
  return { name, list, ownerDocument: { createElement: () => ({}) }, querySelector: (query) => (query === "[data-team-name]" ? name : list) };
}

test("mỗi thành viên đã điền trong team.js có đủ họ tên và MSSV", () => {
  assert.equal(TEAM.name, "Khô Gà Xé Sợi");
  for (const { name, id } of TEAM.members) {
    assert.ok(name?.trim(), "thiếu họ tên");
    assert.ok(typeof id === "string" && id.trim(), `thiếu MSSV của ${name}, hoặc MSSV chưa đặt trong dấu nháy`);
  }
});

test("bỏ mục chưa có tên, không in MSSV trống", () => {
  assert.deepEqual(memberLines(sample), ["Người & Một, MSSV 001", "Người Hai"]);
});

test("chân trang ẩn danh sách khi trống, hiện khi có thành viên", () => {
  const footer = fakeFooter();
  fillFooter(footer, { name: "X", members: [] });
  assert.equal(footer.list.hidden, true);
  fillFooter(footer, sample);
  assert.equal(footer.list.hidden, false);
  assert.equal(footer.name.textContent, "Đội <A>");
  assert.equal(footer.list.items[0].textContent, "Người & Một, MSSV 001");
});

test("khối đội trong báo cáo: danh sách trống không để lại thẻ rỗng, chữ được thoát", () => {
  assert.equal(teamHtml({ name: "X", members: [] }), "<p>Đội thi: <b>X</b></p>");
  const html = teamHtml(sample);
  assert.ok(html.includes("Đội &#60;A&#62;") && html.includes("<li>Người &#38; Một, MSSV 001</li>"));
});

test("báo cáo đầy đủ có khối đội thi", () => {
  const settings = { mode: "free", maxLayers: null, maxSets: null, tableLength: null, angles: {} };
  const problem = readProblem({ W: 1500, order: { S: 2 }, pieces: [{ id: "R1", size: "S", quantity: 1, vertices: [[0, 0], [60, 0], [60, 80], [0, 80]] }] });
  const { markers } = fromResult(problem, { markers: [{ marker_id: 1, spreads: [2] }], placements: [
    { marker_id: 1, set_id: 1, size: "S", piece_id: "R1", vertices: [[0, 0], [60, 0], [60, 80], [0, 80]] }] });
  const plan = { name: "A", markers, report: check(problem, markers, settings) };
  const html = reportHtml({ name: "thử", problem, plan, settings, seconds: 1, proposed: { maxLayers: 2, maxSets: 1, tableLength: 60 }, plans: [plan], wholeOrder: true });
  assert.ok(html.includes(teamHtml()));
});

test("hai trang có chân trang và nạp team.js", () => {
  for (const page of ["index.html", "ban-cat.html"]) {
    const html = readFileSync(new URL(`../${page}`, import.meta.url), "utf8");
    for (const part of ['id="teamFooter"', "data-team-name", "data-team-members", 'src="js/team.js"']) assert.ok(html.includes(part), `${page}: ${part}`);
  }
});
