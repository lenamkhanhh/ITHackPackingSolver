import { MODES, SIZES, SIZE_COLORS, angleOf, check, fromResult, missingPieces, overlappingPairs, placedBox, readProblem, toInput, toResult, turnProblem, wrap } from "./plan.js";
import { startJob } from "./api-client.js";
import { Workshop } from "./factory.js";
import { Timeline } from "./live.js";
import { cutRows, degrees, indicatorRows, markerSvg, metres, percent, pieceSvg, ratioText, reportHtml, spreadText, vi } from "./report.js";
import { proposedLimits, setsFrom, suggestCounts } from "./solver.js";
import { Table } from "./table.js";

const SAMPLES = ["228", "232161", "282626", "44720", "54304", "9968", "IN51", "PPJ-QJM-002-100CT", "V3207-BLUE", "Z80252"];
const LIMITS = { maxLayers: "Số lớp tối đa", maxSets: "Số bộ mỗi sơ đồ", tableLength: "Chiều dài bàn cắt" };

const $ = (id) => document.getElementById(id);
const sum = (values) => values.reduce((total, value) => total + value, 0);

// problem là rập đúng như tệp; view là rập đã xoay theo góc gốc của phương án đang mở.
// run.problem là rập với khổ vải đã dùng khi tính: sửa ô khổ vải sau đó không làm sai phương án đang mở.
// run = { problem, settings, plans: [{ name, theta, markers, report }], plan, seconds, wholeOrder, frames }; frames là các mốc của lượt tính. marker.history giữ các bước để hoàn tác.
const state = { name: "", input: null, problem: null, view: null, angles: {}, size: "S", run: null, marker: null, editing: false, measuring: false, job: null, runs: [], shop: null };
const KEEP_RUNS = 12;
let table = null;
try {
  table = new Table($("canvas"));
} catch (error) {
  console.warn(error);
  $("canvas").hidden = true;
  $("flat").hidden = false;
}

function element(tag, text, attributes = {}) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  for (const [name, value] of Object.entries(attributes)) node.setAttribute(name, value);
  return node;
}

function showError(id, message = "") {
  $(id).textContent = message;
  $(id).hidden = !message;
}

async function guarded(errorId, action) {
  showError(errorId);
  try {
    await action();
  } catch (error) {
    showError(errorId, error.message);
  }
}

const setStatus = (text) => { $("status").textContent = text; };
const typeOf = (piece) => state.view.types[piece.type];

/* ------------------------------------------------------------------ đầu vào */

function parseJson(text) {
  try {
    return JSON.parse(text.replace(/^\uFEFF/, ""));
  } catch {
    throw new Error("Tệp này không phải JSON hợp lệ.");
  }
}

function useInput(input, name) {
  const problem = readProblem(input);
  opening++;
  stopJob();
  leaveShop();
  setEditing(false);
  setMeasuring(false);
  timeline.clear();
  Object.assign(state, { input, problem, view: problem, name, angles: {}, size: problem.sizes[0], run: null, marker: null });
  $("sample").value = SAMPLES.includes(name) ? name : "";
  const { types, order, sizes } = problem;
  const ids = new Set(types.map((type) => type.id));
  $("facts").replaceChildren(...[["Khổ vải theo tệp", `${vi(problem.W)} mm`], ["Chi tiết mỗi bộ", `${sum(types.filter((type) => type.size === sizes[0]).map((type) => type.quantity))} (${ids.size} loại)`]]
    .flatMap(([term, value]) => [element("dt", term), element("dd", value)]));
  lockWidth(true);
  $("order").innerHTML = `<tr><th>Cỡ</th>${sizes.map((size) => `<th>${dot(size)}${size}</th>`).join("")}<th>Tổng</th></tr>` +
    `<tr><th>Số lượng</th>${sizes.map((size) => `<td>${vi(order[size])}</td>`).join("")}<td>${vi(sum(sizes.map((size) => order[size])))}</td></tr>`;
  $("legend").innerHTML = sizes.map((size) => `<li>${dot(size)}${size}</li>`).join("");
  $("ratio").replaceChildren(...SIZES.map((size) => {
    const label = element("label", size), field = element("input", undefined, { type: "number", min: 0, step: 1, value: sizes.includes(size) ? 1 : 0, id: `ratio${size}` });
    field.disabled = !types.some((type) => type.size === size);
    label.append(field);
    return label;
  }));
  $("pieceSizes").replaceChildren(...sizes.map((size) => {
    const label = element("label", size), radio = element("input", undefined, { type: "radio", name: "pieceSize", value: size });
    radio.checked = size === state.size;
    label.prepend(radio);
    return label;
  }));
  for (const id of ["solveError", "ratioError", "resultError"]) showError(id);
  renderTypes();
  table?.setProblem(problem, types.map((type) => type.quantity * 2));
  $("flat").replaceChildren();
  setStatus(`${name}: chưa có sơ đồ`);
  render();
}

const dot = (size) => `<i class="dot" style="background:${SIZE_COLORS[size]}"></i>`;
const currentMode = () => document.querySelector("[name=mode]:checked").value;

/** Danh sách chi tiết của cỡ đang xem; ở chế độ tự do có nút đặt góc, áp cho chi tiết đó ở mọi cỡ. */
function renderTypes() {
  const free = currentMode() === "free";
  $("angleNote").hidden = !free;
  $("types").replaceChildren(...state.problem.types.filter((type) => type.size === state.size).sort((a, b) => b.area - a.area).map((type) => {
    const item = element("li");
    item.innerHTML = pieceSvg(type);
    item.append(element("strong", type.id, { title: type.id }), element("span", `× ${type.quantity}`));
    if (free) {
      const angle = state.angles[type.id];
      const button = element("button", angle === undefined ? "Tự chọn" : `${angle}°`, { type: "button", "data-angle": angle ?? "", "aria-label": `Góc của ${type.id}: ${angle === undefined ? "phần mềm tự chọn" : `${angle} độ`}` });
      button.addEventListener("click", () => {
        if (angle === undefined) state.angles[type.id] = 0;
        else if (angle === 0) state.angles[type.id] = 180;
        else delete state.angles[type.id];
        const { scrollTop } = $("types");
        renderTypes();
        $("types").scrollTop = scrollTop;
        [...$("types").querySelectorAll("li")].find((node) => node.querySelector("strong").textContent === type.id)?.querySelector("button").focus();
      });
      item.append(button);
    }
    return item;
  }));
}

function readSettings() {
  const limits = Object.entries(LIMITS).map(([id, label]) => {
    const field = $(id);
    if (field.validity.badInput) throw new Error(`${label} phải là một số.`);
    if (!field.value) return [id, null];
    const value = Number(field.value);
    if (!(value > 0) || (id !== "tableLength" && !Number.isInteger(value))) throw new Error(`${label} phải là số ${id === "tableLength" ? "dương" : "nguyên dương"}.`);
    return [id, value];
  });
  return { ...Object.fromEntries(limits), theta: null, mode: currentMode(), angles: { ...state.angles } };
}

/** Đề quy định khổ vải cố định theo dữ liệu, nên ô này khóa sẵn; chỉ mở khi khách đưa cây vải khổ khác. */
function lockWidth(locked) {
  const field = $("fabricWidth");
  field.readOnly = locked;
  if (locked) field.value = state.problem.W;
  $("unlockWidth").textContent = locked ? "Khách yêu cầu khổ khác" : "Dùng lại khổ trong tệp";
}

/** Rập của đơn hàng với khổ vải đang dùng; để trống thì theo tệp. */
function problemNow() {
  const field = $("fabricWidth");
  if (field.validity.badInput) throw new Error("Khổ vải phải là một số.");
  if (!field.value) return state.problem;
  const W = Number(field.value);
  if (!(W > 0)) throw new Error("Khổ vải phải là số dương.");
  return { ...state.problem, W };
}

/* ------------------------------------------------------------------ chạy thuật toán */

function stopJob() {
  const { job } = state;
  state.job = null;
  job?.cancel();
  job?.drop(null);
  renderBusy();
  renderEditor();
}

/** Gửi việc cho máy chủ tính toán; mỗi lúc chỉ một việc. Trả null khi người dùng hủy. */
async function runJob(message, watch) {
  stopJob();
  const job = startJob(message, (view) => {
    if (state.job !== job) return;
    job.view = view;
    watch?.(view);
    setStatus(jobText(view));
    renderBusy();
  });
  // Hủy là xong ngay, không chờ câu hỏi đang gửi: nếu không, lượt cũ có thể trả lại bàn cắt giữa lúc lượt mới đang chạy.
  const dropped = new Promise((resolve) => { job.drop = resolve; });
  state.job = job;
  renderBusy();
  renderEditor();
  try {
    return await Promise.race([job.done, dropped]);
  } finally {
    if (state.job === job) {
      state.job = null;
      renderBusy();
      renderEditor();
    }
  }
}

function jobText({ state: phase, ahead, best, angle }) {
  if (phase === "queued") return ahead ? `Đang chờ ${ahead} lượt tính trước` : "Đang chờ máy chủ";
  if (angle) return "Đang dò góc gốc ít tốn vải nhất";
  return best ? `Tốt nhất tới lúc này: ${percent(best.efficiency / 100)}, ${metres(best.fabric * 1000, 2)} m vải` : "Đang phối cỡ và giác sơ đồ";
}

function renderBusy() {
  const busy = Boolean(state.job);
  $("solve").hidden = busy;
  const view = state.job?.view;
  $("cancel").hidden = !busy;
  $("stop").hidden = !view?.best;
  $("progress").hidden = !busy;
  $("progress").value = view?.elapsed ? Math.min(1, view.elapsed / view.seconds) : 0;
  for (const id of ["nestRatio", "renest"]) $(id).disabled = busy;
  for (const id of ["edit", "waste", "measure"]) $(id).disabled = busy || !state.marker;
  $("factory").disabled = busy || !state.run?.wholeOrder;
  for (const button of $("runs").querySelectorAll("button")) button.disabled = busy;
  $("canvas").setAttribute("aria-busy", busy);
}

async function solve() {
  const settings = readSettings(), problem = problemNow();
  setEditing(false);
  setMeasuring(false);
  setStatus("Đang phối cỡ");
  state.watch = null;
  const from = performance.now();
  leaveShop();
  const before = state.run, follow = liveRun(problem, settings);
  let answer;
  try {
    answer = await runJob({ task: "solve", input: toInput(problem), settings }, follow.watch);
  } finally {
    // Hủy hay lỗi giữa chừng thì trả lại phương án đang mở trước đó, trừ khi người dùng đã chuyển sang mã khác.
    if (!answer && (state.run === follow.run || state.run === before) && state.problem === follow.source) showRun(before);
  }
  if (!answer) return state.problem === follow.source && state.run === before && setStatus("Đã hủy");
  // Không tin sẵn máy chủ: chấm lại từng phương án bằng bộ kiểm tra của trang.
  const plans = answer.plans.map((plan) => ({ ...plan, report: check(turnProblem(problem, plan.theta), plan.markers, settings) }));
  const seconds = (performance.now() - from) / 1000;
  const ranked = [...plans].sort((a, b) => b.report.valid - a.report.valid || b.report.efficiency - a.report.efficiency);
  const best = ranked[0], { frames } = follow, last = frames.at(-1), fabric = best.report.fabric / 1000;
  // Bước hoàn thiện cuối thường còn bớt được chút vải: thêm một mốc. Không thì mốc cuối chính là phương án này.
  if (last && fabric > last.fabric - 0.005) last.plan = best;
  else frames.push({ at: Math.round(seconds), efficiency: best.report.efficiency * 100, fabric, plan: best });
  keepRun({ problem, settings, plans, plan: best, best, seconds, wholeOrder: true, frames, how: answer.stopped ? "Cả đơn, dừng sớm" : "Cả đơn" });
}

/** Lượt tính đang chạy, xem được ngay: mỗi bản tốt hơn hiện lên bàn cắt cùng số liệu của nó. */
function liveRun(problem, settings) {
  const run = { problem, settings, plans: [], plan: null, best: null, seconds: null, wholeOrder: true }, frames = [];
  let waiting = null;
  timeline.clear();
  const watch = (view) => {
    if (!timeline.running) timeline.start(view.seconds);
    timeline.clock(view.elapsed ?? 0);
    if (view.fresh) {
      const { at, efficiency, fabric, plans: [plan] } = view.fresh;
      const frame = { at, efficiency, fabric, plan };
      frames.push(frame);
      timeline.add(frame);
      waiting = plan;
    }
    // Chờ các chi tiết bay xong mới vẽ bản kế tiếp; bản tới dồn dập thì chỉ vẽ bản mới nhất.
    if (!waiting || table?.motion) return;
    const shown = run.plan;
    run.plans = [waiting];
    run.seconds = view.elapsed;
    state.run = run;
    openPlan(judged(run, waiting), watched(waiting, shown));
    waiting = null;
  };
  return { run, frames, watch, source: state.problem };
}

/** Phương án kèm báo cáo của bộ kiểm tra trên trang. */
function judged(run, plan) {
  plan.report ??= check(turnProblem(run.problem, plan.theta), plan.markers, run.settings);
  return plan;
}

/**
 * Sơ đồ đáng xem của một bản mới: cái người xem đã bấm; chưa bấm thì cái tốn nhiều vải nhất trong những cái vừa đổi
 * so với bản `before`, để lần nào cũng thấy chỗ được cải thiện.
 */
function watched(plan, before) {
  if (state.watch != null && plan.markers[state.watch]) return plan.markers[state.watch];
  const same = (row) => before?.report.rows.some((old) => Math.abs(old.length - row.length) < 0.01 && SIZES.every((size) => old.counts[size] === row.counts[size]));
  const { rows } = plan.report, fresh = rows.some((row) => !same(row)) ? rows.map((row) => !same(row)) : rows.map(() => true);
  const use = rows.map((row, i) => (fresh[i] ? row.length * row.layers : 0));
  return plan.markers[use.indexOf(Math.max(...use))];
}

const timeline = new Timeline($("timeline"), ({ plan }) => {
  leaveShop();
  setEditing(false);
  const shown = state.run.plan;
  openPlan(judged(state.run, plan), watched(plan, shown));
});

function keepRun(run) {
  Object.assign(run, { input: state.input, name: state.name, number: (state.runs.at(-1)?.number ?? 0) + 1 });
  state.runs = [...state.runs, run].slice(-KEEP_RUNS);
  state.watch = null;
  showRun(run);
}

/** Mở một lượt đã có, hoặc bàn trống khi `run` là null. */
function showRun(run) {
  if (run && run.input !== state.input) useInput(run.input, run.name);
  leaveShop();
  setEditing(false);
  state.run = run;
  timeline.load(run?.frames, run?.seconds);
  if (run) return openPlan(run.plan);
  Object.assign(state, { marker: null, view: state.problem });
  table?.setProblem(state.problem, table.counts);
  render();
}

async function nestRatio() {
  const settings = readSettings(), problem = problemNow();
  const counts = Object.fromEntries(SIZES.map((size) => {
    const field = $(`ratio${size}`), value = Number(field.value);
    if (field.validity.badInput || !Number.isInteger(value) || value < 0) throw new Error(`Số bộ cỡ ${size} phải là số nguyên không âm.`);
    return [size, value];
  }));
  const sets = setsFrom(counts);
  if (!sets.length) throw new Error("Nhập ít nhất một bộ.");
  setEditing(false);
  setStatus(`Đang giác ${ratioText(counts)}`);
  const from = performance.now(), before = state.run, source = state.problem;
  let nested;
  try {
    nested = await runJob({ task: "nest", input: toInput(problem), sets, settings, locked: [] });
  } catch (error) {
    setStatus("Chưa giác được sơ đồ");
    throw error;
  }
  if (!nested) return state.problem === source && state.run === before && setStatus("Đã hủy");
  const plan = { name: `Theo tỷ lệ ${ratioText(counts)}`, theta: nested.theta, markers: [{ id: 1, spreads: [1], sets, placed: nested.placed }] };
  const run = { problem, settings, plans: [plan], plan, best: null, seconds: (performance.now() - from) / 1000, wholeOrder: false, how: "Theo tỷ lệ cỡ" };
  recheck(run);
  keepRun(run);
}

function openResult(result) {
  const settings = readSettings(), problem = problemNow(), { problem: turned, markers, errors } = fromResult(problem, result, settings);
  if (!markers.length) throw new Error("Tệp không có sơ đồ nào.");
  stopJob();
  setEditing(false);
  const plan = { name: "Tệp đã mở", theta: turned.theta, markers, imported: errors };
  const run = { problem, settings, plans: [plan], plan, best: null, seconds: null, wholeOrder: true, how: "Mở tệp" };
  recheck(run);
  keepRun(run);
}

function recheck(run = state.run, plan = run.plan) {
  plan.report = check(turnProblem(run.problem, plan.theta), plan.markers, run.settings, { wholeOrder: run.wholeOrder, errors: plan.imported });
}

/* ------------------------------------------------------------------ kết quả */

function openPlan(plan, marker = plan.markers[0]) {
  state.run.plan = plan;
  if (state.view.theta !== wrap(plan.theta) || state.view.W !== state.run.problem.W) {
    state.view = turnProblem(state.run.problem, plan.theta);
    table?.setProblem(state.view, table.counts);
  }
  openMarker(marker);
}

function openMarker(marker) {
  setMeasuring(false);
  state.marker = marker;
  drawMarker();
  render();
}

function drawMarker(duration) {
  if (table) table.show(state.marker.placed, duration);
  else $("flat").innerHTML = markerSvg(state.view, state.marker, { labels: false });
  markOverlaps();
}

const markerReport = () => state.run.plan.report.rows[state.run.plan.markers.indexOf(state.marker)];

function markOverlaps() {
  if (!table) return;
  const { placed } = state.marker;
  table.bad = new Set(overlappingPairs(state.view, placed).flat().map((i) => placed[i]));
  table.paint();
}

function describe() {
  const row = markerReport();
  setStatus(`Sơ đồ ${row.id}: ${ratioText(row.counts)}, dài ${metres(row.length)} m, hiệu suất ${percent(row.efficiency)}`);
}

/** Giá trị phần mềm đề xuất cho phương án đang mở; giới hạn người dùng đã nhập khi tính thì ghi lại số đó. */
function renderHints() {
  const { run, view: problem } = state;
  const proposed = run?.wholeOrder && run.seconds != null ? proposedLimits(problem, run.plan.markers) : null;
  $("thetaHint").textContent = run ? `Góc gốc phần mềm chọn: ${degrees(problem.theta)}.` : "Phần mềm tự chọn góc gốc ít tốn vải nhất.";
  $("fabricWidthHint").textContent = run ? `Đã theo: ${vi(problem.W)}` : "Theo tệp dữ liệu";
  for (const id of Object.keys(LIMITS)) {
    $(`${id}Hint`).textContent = !proposed ? "" : run.settings[id] ? `Đã theo: ${vi(run.settings[id])}` : `Đề xuất: ${vi(proposed[id])}`;
  }
}

function render() {
  const { run, view: problem } = state;
  renderHints();
  $("results").hidden = !run;
  $("empty").hidden = Boolean(run);
  renderRuns();
  renderBusy();
  renderEditor();
  $("waste").setAttribute("aria-pressed", Boolean(table?.waste));
  if (!run) return;
  const { plan, plans } = run, { report } = plan;
  describe();

  $("markers").replaceChildren(...plan.markers.map((marker, i) => {
    const row = report.rows[i];
    const card = element("button", undefined, { type: "button", class: "marker", "aria-pressed": marker === state.marker });
    card.innerHTML = markerSvg(problem, marker);
    card.append(element("b", `Sơ đồ ${row.id}: ${ratioText(row.counts)}`),
      element("span", `${run.wholeOrder ? `${spreadText(row.spreads)} lớp, ` : ""}dài ${metres(row.length)} m, ${percent(row.efficiency)}`));
    if (row.pairs.length || row.missing.length) card.append(element("span", row.missing.length ? "✕ Bộ chưa đủ chi tiết" : "✕ Có chi tiết chồng nhau", { class: "bad" }));
    card.addEventListener("click", () => { state.watch = i; timeline.pause(); leaveShop(); setEditing(false); openMarker(marker); });
    return card;
  }));

  $("nUse").textContent = percent(report.efficiency);
  $("nFabric").textContent = metres(report.fabric, 2);
  $("nWaste").textContent = metres(report.waste, 2);
  $("nAverage").textContent = metres(report.average);
  $("nCheck").textContent = report.valid ? "✓ Hợp lệ" : "✕ Chưa đạt";
  $("nCheckNote").textContent = report.valid ? (run.wholeOrder ? `Đúng ${vi(report.products)} sản phẩm` : "Chưa xét đơn hàng") : `${report.errors.length} điểm cần sửa`;
  $("nCheckBox").className = report.valid ? "" : "bad";
  const shown = report.errors.slice(0, 8);
  $("problems").hidden = report.valid;
  $("problems").replaceChildren(...shown.map((text) => element("li", text)), ...(report.errors.length > shown.length ? [element("li", `Và ${report.errors.length - shown.length} điểm khác.`)] : []));

  $("plansBox").hidden = plans.length < 2;
  $("plans").replaceChildren(...plans.map((item) => {
    const line = element("tr", undefined, item === plan ? { class: "current" } : {}), first = element("td"), open = element("button", item.name, { type: "button" });
    open.addEventListener("click", () => { leaveShop(); timeline.pause(); setEditing(false); openPlan(item); });
    first.append(open);
    if (item === run.best) first.append(element("span", "Phần mềm chọn", { class: "best" }));
    line.append(first, ...[item.report.rows.length, item.report.spreads, metres(item.report.fabric, 2), percent(item.report.efficiency), item.report.valid ? "✓ Hợp lệ" : "✕ Chưa đạt"].map((value) => element("td", value)));
    return line;
  }));
  $("cutsBox").hidden = !run.wholeOrder;
  $("cuts").innerHTML = cutRows(problem, report, run.wholeOrder);
  $("indicators").innerHTML = indicatorRows(report, run.seconds);
}

function renderRuns() {
  $("runsBox").hidden = !state.runs.length;
  $("runs").replaceChildren(...state.runs.map((run) => {
    const line = element("tr", undefined, run === state.run ? { class: "current" } : {}), first = element("td"), open = element("button", `Lần ${run.number}`, { type: "button" });
    open.disabled = Boolean(state.job);
    open.addEventListener("click", () => showRun(run));
    first.append(open);
    const { report } = run.plan;
    line.append(first, ...[run.name, run.how, MODES[run.settings.mode], metres(report.fabric, 2), percent(report.efficiency), run.seconds == null ? "" : `${vi(run.seconds, 1)} s`].map((value) => element("td", value)));
    return line;
  }).reverse());
}

/* ------------------------------------------------------------------ xưởng chạy thử */

const SPEEDS = [1, 2, 4];

function enterShop() {
  timeline.pause();
  setEditing(false);
  setMeasuring(false);
  if (table.top) toggleTop(false);
  $("table").classList.add("working");
  $("workshop").hidden = false;
  $("shopSpeed").textContent = "Tốc độ 1×";
  $("shopPause").textContent = "Tạm dừng";
  state.shop = new Workshop(table, state.view, state.run.plan.markers, renderShop);
  $("table").scrollIntoView({ block: "nearest", behavior: "smooth" });
  $("shopPause").focus({ preventScroll: true });
}

function leaveShop() {
  if (!state.shop) return;
  state.shop.close();
  state.shop = null;
  $("workshop").hidden = true;
  $("table").classList.remove("working");
}

function renderShop({ over, index, total, job, note, used, left }) {
  const short = Object.values(left).some((count) => count);
  setText("shopNote", over
    ? (short ? "Cắt xong nhưng chưa khớp đơn hàng. Xem phần kiểm tra bên dưới." : `Đủ đơn: ${vi(state.run.plan.report.products)} sản phẩm, dùng ${metres(used, 2)} m vải.`)
    : `Bàn ${index + 1}/${total}, sơ đồ ${job.marker.id}. ${note}. Đã dùng ${metres(used, 1)} m vải`);
  const list = $("shopDue");
  if (list.children.length !== Object.keys(left).length) {
    list.replaceChildren(...Object.keys(left).map((size) => {
      const item = element("li");
      item.innerHTML = `<span>${dot(size)}${size}</span><b></b><small></small>`;
      return item;
    }));
  }
  Object.entries(left).forEach(([size, count], i) => {
    const item = list.children[i], text = count < 0 ? `+${vi(-count)}` : vi(count);
    if (item.children[1].textContent === text && item.children[2].textContent) return;
    item.children[1].textContent = text;
    item.children[2].textContent = count > 0 ? `còn thiếu trong ${vi(state.view.order[size])}` : count ? "cắt thừa" : `đủ ${vi(state.view.order[size])}`;
    item.classList.toggle("met", !count);
  });
  $("shopPause").disabled = $("shopNext").disabled = over;
}

const setText = (id, text) => { if ($(id).textContent !== text) $(id).textContent = text; };

/* ------------------------------------------------------------------ chỉnh tay */

/** Đo khe: bấm lần lượt hai chi tiết. Tắt thì đưa máy quay về khung toàn sơ đồ nếu vừa phóng gần. */
function setMeasuring(on) {
  if (!table || state.measuring === on) return;
  state.measuring = on;
  $("measure").setAttribute("aria-pressed", on);
  const zoomed = table.picked.length === 2;
  table.clearGap();
  table.paint();
  if (zoomed) table.fit(false);
  if (on) setStatus("Chọn hai chi tiết để đo khe");
  else if (state.run) describe();
}

function pickForGap(piece) {
  const gap = table.pickForGap(piece);
  if (!gap) return setStatus(`Đã chọn ${typeOf(piece).id} cỡ ${typeOf(piece).size}. Bấm chi tiết thứ hai`);
  // Đề cho chạm nhau, chỉ cấm chồng quá 0,01 mm.
  setStatus(gap.overlap ? "Hai chi tiết chồng nhau, sai luật" : gap.distance < 0.0005 ? "Khe 0 mm: chạm nhau, hợp lệ" : `Khe ${vi(gap.distance, 3)} mm, hợp lệ`);
}

function setEditing(on) {
  if (on) setMeasuring(false);
  if (state.editing === on) return;
  state.editing = on;
  if (table) {
    table.selected = null;
    if (on) table.setWaste(false);
    if (on !== table.top) toggleTop(on);
    table.paint();
  }
  render();
}

function toggleTop(on) {
  table.setTop(on);
  $("view").setAttribute("aria-pressed", on);
}

const copy = (placed) => placed.map((piece) => ({ ...piece }));
const remember = (marker = state.marker) => { (marker.history ??= []).push(copy(marker.placed)); };

/** Sau mỗi lần sửa: kiểm tra lại, tính lại chỉ tiêu và vẽ. `moved` là sửa tại chỗ, không cần hoạt cảnh. */
function commit(moved) {
  // Lỗi đọc tệp chỉ đúng với tệp đã mở; từ lúc sửa, bộ kiểm tra chấm chính các chi tiết đang nằm trên sơ đồ.
  delete state.run.plan.imported;
  recheck();
  if (moved && table) {
    if (table.measure()) table.fit(false);
    table.refresh();
    markOverlaps();
  } else drawMarker(600);
  render();
}

function renderEditor() {
  $("editor").hidden = !state.editing;
  $("edit").setAttribute("aria-pressed", state.editing);
  $("table").classList.toggle("editing", state.editing);
  if (!state.editing) return;
  const { marker, view: problem } = state, piece = table.selected, { mode } = state.run.settings, busy = Boolean(state.job);
  if (piece) {
    const type = typeOf(piece), box = placedBox(problem, piece);
    $("picked").textContent = `${type.id} cỡ ${type.size}, bộ ${piece.set}, góc ${degrees(angleOf(state.view, piece))}, cách đầu vải ${vi(box.x0, 1)} mm, cách biên dưới ${vi(box.y0, 1)} mm${piece.locked ? ", đã khóa" : ""}.`;
  } else $("picked").textContent = "Bấm một chi tiết để chọn rồi kéo. Phím mũi tên dời 1 mm, giữ Shift dời 10 mm.";
  $("lock").textContent = piece?.locked ? "Mở khóa" : "Khóa";
  $("turn").textContent = mode === "set" ? "Xoay cả bộ 180°" : "Xoay 180°";
  $("lock").disabled = busy || !piece;
  $("turn").disabled = busy || !piece || mode === "one" || (mode === "free" && typeOf(piece).id in state.run.settings.angles) || targets(piece).some((item) => item.locked);
  $("remove").disabled = busy || !piece || piece.locked;
  $("undo").disabled = busy || !marker.history?.length;
  $("unlockAll").disabled = busy || !marker.placed.some((item) => item.locked);

  const missing = missingPieces(problem, marker).filter((item) => item.count > 0);
  $("missing").className = missing.length ? "missing bad" : "missing";
  $("missing").replaceChildren(missing.length ? "✕ Bộ còn thiếu chi tiết. Bấm để đặt lại vào cuối sơ đồ:" : "✓ Mọi bộ trên sơ đồ đều đủ chi tiết.");
  if (!missing.length) return;
  const list = element("ul");
  list.append(...missing.map((item) => {
    const line = element("li"), button = element("button", `${problem.types[item.type].id}, bộ ${item.set} cỡ ${item.size}${item.count > 1 ? ` × ${item.count}` : ""}`, { type: "button" });
    button.disabled = busy;
    button.addEventListener("click", () => putBack(item));
    line.append(button);
    return line;
  }));
  $("missing").append(list);
}

/** Ở chế độ mỗi bộ 1 chiều, xoay một chi tiết là xoay cả bộ. */
const targets = (piece) => (state.run.settings.mode === "set" ? state.marker.placed.filter((item) => item.set === piece.set) : [piece]);

function putBack({ set, type }) {
  remember();
  const { marker, view: problem, run } = state, { box, id } = problem.types[type];
  const mate = marker.placed.find((piece) => piece.set === set);
  const turned = run.settings.mode === "set" ? Boolean(mate?.turned) : run.settings.mode === "free" && run.settings.angles[id] === 180;
  const end = Math.max(0, ...marker.placed.map((piece) => placedBox(problem, piece).x1));
  marker.placed.push({ type, set, turned, locked: false, x: end + (turned ? box.x1 : -box.x0), y: turned ? box.y1 : -box.y0 });
  commit(false);
}

/** Dời chi tiết nhưng giữ nó trong khổ vải và không lùi quá x = 0. */
function moveTo(piece, x, y) {
  delete piece.raw;
  piece.x = x;
  piece.y = y;
  const box = placedBox(state.view, piece);
  piece.x -= Math.min(0, box.x0);
  piece.y -= box.y0 < 0 ? box.y0 : Math.max(0, box.y1 - state.view.W);
}

function turn() {
  remember();
  for (const piece of targets(table.selected)) {
    delete piece.raw;
    const { cx, cy } = typeOf(piece).box, sign = piece.turned ? -1 : 1;
    // Xoay quanh tâm khung bao nên chi tiết vẫn nằm đúng chỗ cũ.
    piece.x += 2 * sign * cx;
    piece.y += 2 * sign * cy;
    piece.turned = !piece.turned;
  }
  commit(true);
}

async function renest() {
  const { marker, run } = state, { plan } = run;
  timeline.pause();
  setStatus("Đang giác lại phần chưa khóa");
  const lying = (locked) => marker.placed.filter((piece) => Boolean(piece.locked) === locked).map(({ type, set, turned, x, y }) => ({ type, set, turned, x, y }));
  let nested;
  try {
    nested = await runJob({ task: "nest", input: toInput(run.problem), theta: plan.theta, seconds: 15, sets: marker.sets, settings: run.settings, locked: lying(true), others: lying(false) });
  } finally {
    if (!nested && state.run === run) describe();
  }
  if (!nested) return;
  remember(marker);
  marker.placed = nested.placed;
  if (state.marker === marker) return commit(false);
  // Người dùng đã chuyển sang sơ đồ hay phương án khác trong lúc chờ: chỉ cập nhật số liệu, không động tới sơ đồ đang mở.
  delete plan.imported;
  recheck(run, plan);
  render();
}

if (table) {
  const canvas = $("canvas"), tag = $("tag");
  let drag = null, press = null;
  canvas.addEventListener("pointerdown", (event) => { press = [event.clientX, event.clientY]; });
  canvas.addEventListener("pointerup", (event) => {
    // Kéo để xoay máy quay thì không tính là bấm chọn.
    if (!state.measuring || !press || Math.hypot(event.clientX - press[0], event.clientY - press[1]) > 5) return;
    const piece = table.pieceAt(event);
    if (piece) pickForGap(piece);
  });
  addEventListener("keydown", (event) => { if (event.key === "Escape") { setMeasuring(false); leaveShop(); } });
  // Bắt ở pha capture để tắt máy quay trước khi OrbitControls nhận cú kéo.
  canvas.addEventListener("pointerdown", (event) => {
    if (!state.editing || state.job || event.button) return;
    const piece = table.pieceAt(event);
    table.selected = piece;
    table.paint();
    renderEditor();
    if (!piece || piece.locked) return;
    table.controls.enabled = false;
    drag = { piece, from: table.pointAt(event), x: piece.x, y: piece.y, before: copy(state.marker.placed), moved: false };
    canvas.setPointerCapture(event.pointerId);
  }, { capture: true });
  canvas.addEventListener("pointermove", (event) => {
    if (drag) {
      const point = table.pointAt(event);
      if (!point) return;
      moveTo(drag.piece, drag.x + point[0] - drag.from[0], drag.y + point[1] - drag.from[1]);
      drag.moved = true;
      table.bad = new Set(overlappingPairs(state.view, state.marker.placed).flat().map((i) => state.marker.placed[i]));
      table.refresh();
      setStatus(table.bad.has(drag.piece) ? "Đang chồng lên chi tiết khác" : "Vị trí này đặt được");
      return;
    }
    const piece = event.buttons ? null : table.pieceAt(event);
    tag.hidden = !piece;
    if (!piece) return;
    const type = typeOf(piece);
    tag.textContent = `${type.id} cỡ ${type.size}, bộ ${piece.set}, góc ${degrees(angleOf(state.view, piece))}${piece.locked ? ", đã khóa" : ""}`;
    const left = event.clientX + 16 + tag.offsetWidth > innerWidth ? event.clientX - 16 - tag.offsetWidth : event.clientX + 16;
    tag.style.transform = `translate(${left}px, ${event.clientY + 16}px)`;
  });
  const drop = () => {
    if (!drag) return;
    const { moved, before } = drag;
    drag = null;
    table.controls.enabled = true;
    if (!moved) return;
    (state.marker.history ??= []).push(before);
    commit(true);
  };
  canvas.addEventListener("pointerup", drop);
  canvas.addEventListener("pointercancel", drop);
  canvas.addEventListener("pointerleave", () => { tag.hidden = true; });
  canvas.addEventListener("keydown", (event) => {
    const step = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, 1], ArrowDown: [0, -1] }[event.key];
    const piece = table.selected;
    if (!state.editing || state.job || drag || !step || !piece || piece.locked) return;
    event.preventDefault();
    remember();
    const size = event.shiftKey ? 10 : 1;
    moveTo(piece, piece.x + step[0] * size, piece.y + step[1] * size);
    commit(true);
  });
} else {
  for (const id of ["edit", "waste", "measure", "factory", "view", "fit"]) $(id).hidden = true;
}

/* ------------------------------------------------------------------ nút bấm */

function save(text, name, kind) {
  const link = element("a", undefined, { href: URL.createObjectURL(new Blob([text], { type: kind })), download: name });
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 1000);
}

/** Nút mở tệp: đọc nội dung rồi đưa cho `use(json, tên tệp)`. */
function fileButton(button, field, errorId, use) {
  $(button).addEventListener("click", () => $(field).click());
  $(field).addEventListener("change", ({ target }) => guarded(errorId, async () => {
    const [file] = target.files;
    if (!file) return;
    const text = await file.text();
    target.value = "";
    use(parseJson(text), file.name.replace(/\.json$/i, ""));
  }));
}

let opening = 0;  // số lần mở đề, để mẫu tải chậm không đè lên đề mở sau nó

async function openSample(name) {
  const mine = ++opening;
  const response = await fetch(`data/${name}.json`);
  if (!response.ok) throw new Error(`Không tải được data/${name}.json.`);
  const input = await response.json();
  if (mine === opening) useInput(input, name);
}

$("sample").addEventListener("change", ({ target }) => guarded("inputError", () => openSample(target.value)));
fileButton("openInput", "inputFile", "inputError", useInput);
fileButton("openResult", "resultFile", "resultError", openResult);
$("togglePaste").addEventListener("click", () => {
  $("pasteBox").hidden = !$("pasteBox").hidden;
  $("togglePaste").setAttribute("aria-expanded", !$("pasteBox").hidden);
  if (!$("pasteBox").hidden) $("pasteText").focus();
});
$("pasteBox").addEventListener("submit", (event) => {
  event.preventDefault();
  guarded("inputError", () => useInput(parseJson($("pasteText").value), "JSON đã dán"));
});
$("modes").addEventListener("change", renderTypes);
$("pieceSizes").addEventListener("change", ({ target }) => { state.size = target.value; renderTypes(); });

$("unlockWidth").addEventListener("click", () => {
  lockWidth(!$("fabricWidth").readOnly);
  if (!$("fabricWidth").readOnly) $("fabricWidth").select();
});

$("solve").addEventListener("click", () => guarded("solveError", async () => {
  try {
    await solve();
  } catch (error) {
    setStatus("Chưa lập được kế hoạch");
    throw error;
  }
}));
$("cancel").addEventListener("click", stopJob);
$("stop").addEventListener("click", () => guarded("solveError", () => state.job?.keepBest()));
$("nestRatio").addEventListener("click", () => guarded("ratioError", nestRatio));
$("suggest").addEventListener("click", () => guarded("ratioError", () => {
  const counts = suggestCounts(problemNow(), readSettings());
  for (const size of SIZES) $(`ratio${size}`).value = counts[size] ?? 0;
}));

/** Đóng hoặc mở cột thiết lập, nhớ lựa chọn cho lần mở trang sau. */
function foldPanel(on) {
  document.body.classList.toggle("folded", on);
  $("fold").setAttribute("aria-expanded", !on);
  $("fold").textContent = on ? "Mở thiết lập" : "Đóng thiết lập";
  try { localStorage.setItem("folded", on ? "1" : ""); } catch { /* trình duyệt chặn lưu thì thôi nhớ */ }
}
$("fold").addEventListener("click", () => foldPanel(!document.body.classList.contains("folded")));
try { if (localStorage.getItem("folded")) foldPanel(true); } catch { /* như trên */ }

$("view").addEventListener("click", () => toggleTop(!table.top));
$("fit").addEventListener("click", () => table.fit(false));
$("edit").addEventListener("click", () => { timeline.pause(); setEditing(!state.editing); });
$("measure").addEventListener("click", () => {
  const on = !state.measuring;
  timeline.pause();
  setEditing(false);
  if (table.waste) { table.setWaste(false); $("waste").setAttribute("aria-pressed", false); }
  setMeasuring(on);
});
$("waste").addEventListener("click", () => {
  const on = !table.waste;
  setEditing(false);
  setMeasuring(false);
  table.setWaste(on);
  $("waste").setAttribute("aria-pressed", on);
  if (on) setStatus(`Vùng hồng tới vạch đỏ là vải thừa, chiếm ${percent(1 - markerReport().efficiency)}`);
  else describe();
});

$("factory").addEventListener("click", enterShop);
$("shopClose").addEventListener("click", leaveShop);
$("shopNext").addEventListener("click", () => state.shop.open(state.shop.index + 1));
$("shopPause").addEventListener("click", () => {
  state.shop.paused = !state.shop.paused;
  $("shopPause").textContent = state.shop.paused ? "Chạy tiếp" : "Tạm dừng";
});
$("shopSpeed").addEventListener("click", () => {
  state.shop.speed = SPEEDS[(SPEEDS.indexOf(state.shop.speed) + 1) % SPEEDS.length];
  $("shopSpeed").textContent = `Tốc độ ${state.shop.speed}×`;
});

$("lock").addEventListener("click", () => { remember(); table.selected.locked = !table.selected.locked; commit(true); });
$("unlockAll").addEventListener("click", () => { remember(); state.marker.placed.forEach((piece) => { piece.locked = false; }); commit(true); });
$("turn").addEventListener("click", turn);
$("remove").addEventListener("click", () => {
  remember();
  state.marker.placed = state.marker.placed.filter((piece) => piece !== table.selected);
  commit(false);
});
$("undo").addEventListener("click", () => { state.marker.placed = state.marker.history.pop(); commit(false); });
$("renest").addEventListener("click", () => guarded("solveError", renest));

$("saveResult").addEventListener("click", () =>
  save(JSON.stringify(toResult(state.view, state.run.plan.markers)), `${state.name}-ket-qua.json`, "application/json"));
$("saveReport").addEventListener("click", () => {
  const { run, view: problem, name } = state;
  save(reportHtml({ name, ...run, problem, proposed: proposedLimits(problem, run.plan.markers) }), `${name}-cutting-plan.html`, "text/html");
});

/* ------------------------------------------------------------------ mở trang */

await guarded("inputError", async () => {
  $("sample").replaceChildren(...SAMPLES.map((name) => element("option", name, { value: name })));
  await document.fonts.load("700 40px 'Bricolage Grotesque'");
  const wanted = new URLSearchParams(location.search).get("set");
  await openSample(SAMPLES.includes(wanted) ? wanted : SAMPLES[0]);
});
