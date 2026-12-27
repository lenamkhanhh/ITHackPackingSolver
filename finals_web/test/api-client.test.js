import assert from "node:assert/strict";
import { afterEach, test } from "node:test";
import { startJob } from "../js/api-client.js";

const realFetch = globalThis.fetch;
afterEach(() => { globalThis.fetch = realFetch; });

/** Máy chủ giả: `steps` là các câu trả lời lần lượt cho GET; Error là rớt mạng. */
function server(steps, post = { status: 201, body: { id: "a1" } }) {
  const calls = [];
  globalThis.fetch = async (path, { method }) => {
    calls.push(`${method} ${path}`);
    const step = method === "POST" && path === "/api/jobs" ? post : method === "GET" ? (steps.length > 1 ? steps.shift() : steps[0]) : { status: 200, body: {} };
    if (step instanceof Error) throw step;
    return new Response(typeof step.body === "string" ? step.body : JSON.stringify(step.body), { status: step.status ?? 200 });
  };
  return calls;
}
const running = { body: { state: "running", elapsed: 1, seconds: 240, nested: 2 } };

test("theo dõi tới khi xong và chịu được rớt mạng giữa chừng", async () => {
  server([{ body: { state: "queued", ahead: 1 } }, new TypeError("fetch failed"), { status: 502, body: "<html>bad gateway" }, running, { body: { state: "ready", result: { plans: [1] } } }]);
  const seen = [];
  assert.deepEqual(await startJob({}, (view) => seen.push(view.state), 1).done, { plans: [1] });
  assert.deepEqual(seen, ["queued", "running"]);
});

test("mất mạng hẳn thì báo lỗi, không treo", async () => {
  server([new TypeError("fetch failed")]);
  await assert.rejects(startJob({}, undefined, 1).done, /Mất kết nối/);
});

test("không có máy chủ thì chỉ cách mở, yêu cầu sai thì đưa đúng câu của máy chủ", async () => {
  server([], { status: 404, body: "<html>" });
  await assert.rejects(startJob({}).done, /python -m finals_api/);
  server([], { status: 400, body: { error: "Số bộ tối đa phải là số nguyên dương." } });
  await assert.rejects(startJob({}).done, /Số bộ tối đa/);
  server([{ body: { state: "failed", error: "Hãy nới giới hạn." } }]);
  await assert.rejects(startJob({}, undefined, 1).done, /nới giới hạn/);
});

test("hủy: trả null, xóa lượt trên máy chủ và bỏ qua kết quả đến muộn", async () => {
  const calls = server([running]);
  const job = startJob({}, undefined, 1);
  await new Promise((resolve) => { setTimeout(resolve, 20); });
  job.cancel();
  assert.equal(await job.done, null);
  assert.ok(calls.includes("DELETE /api/jobs/a1"));

  const early = server([{ body: { state: "ready", result: {} } }]), quick = startJob({}, undefined, 1);
  quick.cancel();                      // hủy trước khi máy chủ kịp trả mã lượt tính
  assert.equal(await quick.done, null);
  assert.ok(early.includes("DELETE /api/jobs/a1"));
});

test("giữ phương án tốt nhất gọi đúng địa chỉ", async () => {
  const calls = server([running, running, { body: { state: "ready", result: { plans: [2], stopped: true } } }]);
  const job = startJob({}, undefined, 5);
  await new Promise((resolve) => { setTimeout(resolve, 8); });
  await job.keepBest();
  assert.equal((await job.done).stopped, true);
  assert.ok(calls.includes("POST /api/jobs/a1/finish"));
});

test("bản tốt hơn được tải đúng một lần, và lỗi khi tải nó không làm hỏng lượt tính", async () => {
  const best = (version) => ({ body: { state: "running", elapsed: 1, seconds: 240, nested: 2, best: { efficiency: 80, fabric: 9, version, at: 1 } } });
  const calls = server([best(1), { body: { version: 1, at: 1, plans: ["a"] } }, best(1), best(2), { status: 409, body: { error: "Chưa có phương án nào." } }, { body: { state: "ready", result: { plans: [1] } } }]);
  const seen = [];
  await startJob({}, (view) => seen.push(view.fresh?.plans?.[0] ?? null), 1).done;
  assert.deepEqual(seen, ["a", null, null]);
  assert.equal(calls.filter((call) => call.endsWith("/best")).length, 2);
});

test("dừng sớm lúc mất mạng thì báo bằng tiếng Việt", async () => {
  server([running]);
  const job = startJob({}, undefined, 1);
  await new Promise((resolve) => { setTimeout(resolve, 20); });
  globalThis.fetch = async () => { throw new TypeError("Failed to fetch"); };
  await assert.rejects(job.keepBest(), /Mất kết nối/);
  job.cancel();
  assert.equal(await job.done, null);
});
