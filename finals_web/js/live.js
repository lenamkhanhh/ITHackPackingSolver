// Dòng thời gian của một lượt tính: đường hiệu suất leo dần, nhật ký các mốc và nút tua lại.
//
// frame = { at, efficiency, fabric, plan }: giây tìm ra, hiệu suất (%), mét vải và phương án đầy đủ.
// show(frame, index) do app.js đưa vào để vẽ phương án lên bàn cắt.

import { ratioText, spreadText, vi } from "./report.js";
import { countSizes } from "./plan.js";

const WIDE = 1000, TALL = 170, LEFT = 58, RIGHT = 74, TOP = 16, BOTTOM = 26;  // khung vẽ, theo đơn vị viewBox
const HOLD = 1500;  // ms giữ mỗi mốc khi tua, đủ để các chi tiết bay tới chỗ mới

export class Timeline {
  constructor(root, show) {
    this.root = root;
    this.show = show;
    this.part = (name) => root.querySelector(`[data-part="${name}"]`);
    this.part("play").addEventListener("click", () => (this.timer ? this.pause() : this.play()));
    this.part("scrub").addEventListener("input", ({ target }) => { this.pause(); this.open(Number(target.value)); });
    this.clear();
  }

  clear() {
    this.pause();
    Object.assign(this, { frames: [], index: -1, seconds: 0, running: false });
    this.root.hidden = true;
    for (const name of ["plot", "log"]) this.part(name).replaceChildren();
  }

  /** Mở lại dòng thời gian của một lượt đã xong; không có mốc nào thì ẩn đi. */
  load(frames, seconds) {
    this.clear();
    if (!frames?.length) return;
    Object.assign(this, { frames, seconds, index: frames.length - 1 });
    this.draw();
  }

  start(seconds) {
    this.clear();
    Object.assign(this, { seconds, running: true });
  }

  add(frame) {
    this.frames.push(frame);
    this.index = this.frames.length - 1;
    this.draw();
  }

  /** Đồng hồ chạy tới giây `now` trong lúc còn tính. */
  clock(now) {
    this.now = now;
    if (this.frames.length) this.plot();
  }

  open(index) {
    this.index = index;
    this.draw();
    this.show(this.frames[index], index);
  }

  play() {
    if (this.running || this.frames.length < 2) return;
    const step = (index) => {
      this.open(index);
      if (index === this.frames.length - 1) return this.pause();
      this.timer = setTimeout(() => step(index + 1), HOLD);
    };
    this.timer = true;
    this.label();
    step(0);
  }

  pause() {
    if (this.timer) clearTimeout(this.timer);
    this.timer = null;
    this.label();
  }

  label() {
    this.part("play").textContent = this.timer ? "Dừng tua" : "Tua lại lượt tính";
  }

  draw() {
    const { frames, index, running } = this;
    this.root.hidden = false;
    this.part("play").disabled = running || frames.length < 2;
    const scrub = this.part("scrub"), frame = frames[index];
    Object.assign(scrub, { max: frames.length - 1, disabled: running || frames.length < 2 });
    scrub.value = index;
    scrub.setAttribute("aria-valuetext", `Giây ${vi(frame.at)}, hiệu suất ${vi(frame.efficiency, 2)}%`);
    this.part("now").textContent = `Giây ${vi(frame.at)}: ${vi(frame.efficiency, 2)}%, ${vi(frame.fabric, 2)} m vải`;
    this.plot();
    const log = this.part("log");
    log.replaceChildren(...frames.map((item, i) => {
      const line = document.createElement("li"), button = document.createElement("button"), before = frames[i - 1];
      button.type = "button";
      button.disabled = running;
      if (i === index) button.setAttribute("aria-current", "true");
      const time = document.createElement("time"), text = document.createElement("span");
      time.textContent = `${vi(item.at)} s`;
      text.textContent = before ? `Bớt ${vi(before.fabric - item.fabric, 2)} m vải, lên ${vi(item.efficiency, 2)}%` : `Phương án đầu tiên, ${vi(item.efficiency, 2)}%`;
      const detail = document.createElement("small");
      detail.textContent = item.plan.markers.map((marker) => `${ratioText(countSizes(marker.sets))} × ${spreadText(marker.spreads)} lớp`).join("; ");
      button.append(time, text, detail);
      button.addEventListener("click", () => { this.pause(); this.open(i); });
      line.append(button);
      return line;
    }));
    if (running) log.scrollTop = log.scrollHeight;
  }

  /** Đường bậc thang: hiệu suất chỉ đổi đúng lúc có bản mới. Trục đứng bắt đầu gần mốc thấp nhất, có ghi số. */
  plot() {
    const { frames, index, running, seconds } = this;
    // Đang tính thì trục dài bằng thời gian cho phép và đường vẽ tới giây hiện tại; xong thì vừa khít lượt tính.
    const end = Math.max(seconds, frames.at(-1).at, 1), reach = running ? Math.max(this.now ?? 0, frames.at(-1).at) : end;
    const values = frames.map((frame) => frame.efficiency), top = Math.ceil(Math.max(...values) + 0.3), low = Math.floor(Math.min(...values) - 0.3);
    const x = (at) => LEFT + (at / end) * (WIDE - LEFT - RIGHT), y = (value) => TOP + ((top - value) / (top - low)) * (TALL - TOP - BOTTOM);
    const path = frames.map((frame, i) => (i ? `H${x(frame.at).toFixed(1)}V${y(frame.efficiency).toFixed(1)}` : `M${x(frame.at).toFixed(1)} ${y(frame.efficiency).toFixed(1)}`)).join("") + `H${x(Math.min(reach, end)).toFixed(1)}`;
    const grid = [low, (low + top) / 2, top].map((value) => `<line x1="${LEFT}" x2="${WIDE - RIGHT}" y1="${y(value)}" y2="${y(value)}" class="grid"/><text x="${LEFT - 8}" y="${y(value) + 4}" text-anchor="end">${vi(value, value % 1 ? 1 : 0)}%</text>`).join("");
    const chosen = frames[index], last = frames.at(-1);
    this.part("plot").innerHTML = `<svg viewBox="0 0 ${WIDE} ${TALL}" role="img" aria-label="Hiệu suất tăng từ ${vi(values[0], 2)}% lên ${vi(last.efficiency, 2)}% sau ${vi(reach)} giây">${grid}` +
      `<text x="${LEFT}" y="${TALL - 6}">0 s</text><text x="${WIDE - RIGHT}" y="${TALL - 6}" text-anchor="end">${vi(end)} s</text>` +
      `<path d="${path}" class="climb"/>` +
      frames.map((frame, i) => `<circle cx="${x(frame.at).toFixed(1)}" cy="${y(frame.efficiency).toFixed(1)}" r="${i === index ? 7 : 4}" class="${i === index ? "chosen" : ""}"/>` +
        `<rect data-frame="${i}" x="${x(frame.at) - 12}" y="0" width="24" height="${TALL - BOTTOM}" fill="transparent"><title>Giây ${vi(frame.at)}: ${vi(frame.efficiency, 2)}%, ${vi(frame.fabric, 2)} m vải</title></rect>`).join("") +
      `<text x="${x(Math.min(reach, end)) + 10}" y="${y(last.efficiency) + 5}" class="value">${vi(last.efficiency, 2)}%</text></svg>`;
    if (chosen && !running) this.part("plot").querySelectorAll("[data-frame]").forEach((node) => node.addEventListener("click", () => { this.pause(); this.open(Number(node.dataset.frame)); }));
  }
}
