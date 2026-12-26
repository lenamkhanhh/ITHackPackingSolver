// Xưởng chạy thử: diễn cả kế hoạch cắt trên bàn 3D. Mỗi bàn trải đi qua ba bước: trải vải, cắt, chia chồng vào thùng theo cỡ.
// Số còn thiếu của từng cỡ giảm theo đúng số bộ × số lớp trong kế hoạch, nên kế hoạch đủ đơn thì cuối cùng về 0.

import * as THREE from "three";
import { PRINTED, Pieces, clamp, ease, hidden, lerp, span } from "./cloth.js";
import { Plies, TILE, denim, paint, pliesTexture } from "./fabric.js";
import { SIZES, SIZE_COLORS, countSizes, markerLength } from "./plan.js";

const STEPS = [["spread", 2400], ["cut", 2300], ["sort", 2300]];  // ms ở tốc độ 1×
const PLY = 1.5;  // mm mỗi lớp trên hình; chồng quá dày thì vẽ mỏng lại
const CRATE = { w: 640, d: 440, h: 280, gap: 80, y: -500 };
const FRONT = -800;  // mép trước khung hình (mm), đủ thấy các thùng

/** Kế hoạch thành danh sách bàn trải, theo thứ tự cắt: mỗi bàn làm ra bao nhiêu sản phẩm mỗi cỡ. */
export function spreadsOf(problem, markers) {
  return markers.flatMap((marker) => {
    const counts = countSizes(marker.sets), length = markerLength(problem, marker.placed);
    return marker.spreads.map((layers) => ({ marker, layers, length, made: Object.fromEntries(SIZES.map((size) => [size, counts[size] * layers])) }));
  });
}

export class Workshop {
  /** `report(view)` nhận tình trạng mỗi khi có gì đổi, để trang ghi chữ và số. */
  constructor(table, problem, markers, report) {
    Object.assign(this, { table, problem, report, stage: table.stage, jobs: spreadsOf(problem, markers), speed: 1, paused: false, last: performance.now(), tops: new Map() });
    table.enter(this, FRONT);
    this.group = new THREE.Group();
    this.stage.table.add(this.group);
    this.buildCrates();
    this.buildKnife();
    this.setBench(0);
    this.open(0);
  }

  /* ---------------------------------------------------------------- đồ vật trong xưởng */

  buildCrates() {
    const { sizes } = this.problem, { w, d, h, gap, y } = CRATE;
    const card = new THREE.MeshStandardMaterial({ color: "#C39A68", roughness: 0.95 });
    this.crates = Object.fromEntries(sizes.map((size, i) => {
      const crate = new THREE.Group();
      const wall = (width, depth, height, dx, dy, dz, material = card) => {
        const mesh = new THREE.Mesh(new THREE.BoxGeometry(width, depth, height), material);
        mesh.position.set(dx, dy, dz);
        mesh.castShadow = mesh.receiveShadow = true;
        crate.add(mesh);
        return mesh;
      };
      const label = new THREE.MeshStandardMaterial({ roughness: 0.95, map: paint(760, 300, (context) => {
        context.fillStyle = "#C39A68";
        context.fillRect(0, 0, 760, 300);
        context.fillStyle = "#F4EBD8";
        context.fillRect(230, 45, 300, 210);
        context.fillStyle = SIZE_COLORS[size];
        context.fillRect(230, 45, 300, 34);
        Object.assign(context, { fillStyle: "#141C3A", textAlign: "center", font: "400 150px 'Shrikhand VN'" });
        context.fillText(size, 380, 225);
      }) });
      wall(w, 8, h, 0, d / 2, h / 2);
      wall(w, 8, h, 0, -d / 2, h / 2);
      wall(8, d, h, -w / 2, 0, h / 2);
      wall(8, d, h, w / 2, 0, h / 2);
      const front = new THREE.Mesh(new THREE.PlaneGeometry(w, h), label);
      front.rotation.x = Math.PI / 2;
      front.position.set(0, -d / 2 - 5, h / 2);
      crate.add(front);
      const pile = wall(w - 16, d - 16, 1, 0, 0, 2, denim({ repeat: [w / TILE, d / TILE] }));
      this.group.add(crate);
      return [size, { crate, pile, offset: (i - (sizes.length - 1) / 2) * (w + gap), y }];
    }));
    this.wide = sizes.length * (w + gap);
  }

  /** Bàn dài vừa sơ đồ sắp cắt, thùng đứng giữa mép trước. */
  setBench(length) {
    this.table.bench(Math.max(length + 100, this.wide));
    for (const box of Object.values(this.crates)) {
      box.x = this.stage.length / 2 + box.offset;
      box.crate.position.set(box.x, box.y, 0);
    }
  }

  /** Máy cắt tay lưỡi đứng: đế thép, lưỡi mỏng, thân máy và tay cầm. */
  buildKnife() {
    const steel = new THREE.MeshStandardMaterial({ color: "#C9D0DA", metalness: 0.9, roughness: 0.28 }), body = new THREE.MeshStandardMaterial({ color: "#1F6E5C", roughness: 0.45 });
    const dark = new THREE.MeshStandardMaterial({ color: "#20242C", roughness: 0.6 });
    this.knife = new THREE.Group();
    const add = (geometry, material, x, y, z, turn = 0) => {
      const mesh = new THREE.Mesh(geometry, material);
      mesh.position.set(x, y, z);
      mesh.rotation.x = turn;
      mesh.castShadow = true;
      this.knife.add(mesh);
    };
    add(new THREE.BoxGeometry(14, 2, 240), steel, 34, 0, 0);
    add(new THREE.BoxGeometry(40, 26, 240), steel, 2, 0, 0);
    add(new THREE.CylinderGeometry(62, 62, 130, 32), body, 0, 0, 175, Math.PI / 2);
    add(new THREE.CylinderGeometry(15, 15, 150, 20), dark, -95, 0, 200, Math.PI / 2);
    add(new THREE.BoxGeometry(80, 18, 20), dark, -58, 0, 200);
    this.group.add(this.knife);
  }

  /** Dựng bàn trải thứ `index`; số đã cắt của các bàn trước được cộng sẵn. */
  open(index) {
    this.clearJob();
    this.index = Math.min(index, this.jobs.length);
    this.step = 0;
    this.spent = 0;
    this.made = Object.fromEntries(SIZES.map((size) => [size, this.jobs.slice(0, this.index).reduce((total, job) => total + job.made[size], 0)]));
    this.fabric = this.jobs.slice(0, this.index).reduce((total, job) => total + job.length * job.layers, 0);
    const job = this.jobs[this.index];
    if (!job) return this.tell();
    this.setBench(job.length);
    const { problem, stage } = this, { placed } = job.marker, height = clamp(job.layers * PLY, 12, 190);
    this.height = height;
    this.plies = new Plies(stage, job.length + 40, job.layers, height / job.layers);
    const edge = new THREE.MeshStandardMaterial({ map: pliesTexture(16), roughness: 1 });
    edge.map.repeat.set(1, Math.max(1, job.layers / 16));
    // Tờ sơ đồ in màu theo cỡ dán trên lớp trên cùng; cạnh là mép từng lớp vải.
    const top = (type, theta) => {
      if (!this.tops.has(type.index)) this.tops.set(type.index, PRINTED.materials(type, theta)[0]);
      return this.tops.get(type.index);
    };
    this.stacks = new Pieces(stage, problem.types, problem.types.map((type) => placed.filter((piece) => piece.type === type.index).length), {
      depth: height, materials: (type, theta) => [top(type, theta), edge],
      uv: ([x, y, z], side, box) => (side ? [(x + y) / 300, z / height] : [x / box.w + 0.5, y / box.h + 0.5]),
    }, problem.theta);
    this.whole = this.stacks.arrange(this.stacks.current, placed, () => hidden(0, 0))[1].map((state) => ({ ...state, z: 1.5 }));
    this.under = this.whole.map((state) => ({ ...state, z: -9 }));
    this.sorted = this.whole.map((state, i) => {
      const { x, y } = this.crates[problem.types[this.stacks.items[i].type].size] ?? { x: 0, y: 0 };
      return { ...state, x, y, z: 170, a: state.a + Math.sin(i * 2.3) * 0.5, s: 0.3 };
    });
    this.rank = new Map(SIZES.map((size, i) => [size, i]));
    this.draw(0);
  }

  /** Vẽ bước hiện tại ở tiến độ `t`. */
  draw(t) {
    const job = this.jobs[this.index], [name] = STEPS[this.step], { plies, stacks, knife, height } = this, { W, types } = this.problem;
    this.done = { ...this.made };
    this.used = this.fabric;
    knife.visible = name === "cut";
    stacks.group.visible = name !== "spread";
    plies.mesh.visible = name !== "sort";
    if (name === "spread") {
      plies.fall(t);
      this.used += job.length * job.layers * t;
      this.note = `Trải ${Math.round(job.layers * t)}/${job.layers} lớp`;
    } else {
      this.used += job.length * job.layers;
      if (name === "cut") {
        stacks.blend(this.under, this.whole, span(t, 0, 0.86), { stagger: 0.9, arc: 0, order: (a) => a.x / job.length });
        // Vải vụn quanh các chi tiết chìm xuống và mờ đi khi dao đã qua hết bàn.
        plies.fall(1, ease(span(t, 0.82, 1)) * (height + 12));
        plies.fade(1 - span(t, 0.84, 1));
        const run = span(t, 0, 0.86);
        knife.position.set(run * job.length, W / 2 + Math.sin(run * 34) * W * 0.42, height + 118);
        knife.rotation.z = Math.cos(run * 34) * 1.1;
        this.note = `Cắt ${job.marker.placed.length} chi tiết, mỗi nhát ${job.layers} lớp`;
      } else {
        const count = this.problem.sizes.length;
        const order = (a, b) => (this.rank.get(types[(b.pose ?? a.pose).type].size) + a.x / job.length) / count;
        stacks.blend(this.whole, this.sorted, t, { stagger: 0.62, arc: 420, order });
        // Bộ đếm chạy theo chi tiết đã rơi vào thùng của cỡ đó.
        for (const size of SIZES) {
          const from = this.rank.get(size) / count * 0.62;
          this.done[size] += Math.round(job.made[size] * span(t, from + 0.12, Math.min(1, from + 0.38 + 0.62 / count)));
        }
        this.note = "Chia chồng theo cỡ";
      }
    }
    for (const [size, { pile }] of Object.entries(this.crates)) {
      const full = Math.max(1, (CRATE.h - 30) * clamp(this.done[size] / this.problem.order[size]));
      pile.scale.z = full;
      pile.position.z = 4 + full / 2;
    }
  }

  tick(now) {
    const passed = Math.min(80, now - this.last) * this.speed;
    this.last = now;
    if (this.paused || this.index >= this.jobs.length) return;
    this.spent += passed;
    const length = STEPS[this.step][1];
    this.draw(clamp(this.spent / length));
    this.tell();
    if (this.spent < length) return;
    this.spent = 0;
    if (++this.step === STEPS.length) this.open(this.index + 1);
  }

  tell() {
    const { index, jobs, problem } = this, over = index >= jobs.length, done = over ? this.made : this.done ?? this.made;
    this.report({ over, index, total: jobs.length, job: jobs[index], note: over ? "" : this.note, used: over ? this.fabric : this.used,
      left: Object.fromEntries(problem.sizes.map((size) => [size, problem.order[size] - done[size]])) });
  }

  clearJob() {
    for (const part of [this.plies, this.stacks]) part?.dispose();
    this.plies = this.stacks = null;
    if (this.knife) this.knife.visible = false;
  }

  close() {
    this.clearJob();
    this.group.removeFromParent();
    this.group.traverse((node) => { if (node.isMesh) { node.geometry.dispose(); node.material.map?.dispose(); node.material.dispose(); } });
    for (const material of this.tops.values()) { material.map?.dispose(); material.dispose(); }
    this.table.leave();
  }
}
