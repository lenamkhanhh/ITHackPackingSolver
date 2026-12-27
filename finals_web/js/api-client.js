// Gọi thuật toán của đội trên máy chủ (python -m finals_api). Không đụng tới giao diện nên chạy được trong Node.
//
// startJob({ task, input, settings, sets, locked, theta, seconds }, onUpdate) → { done, keepBest, cancel }
//   done      Promise: solve → { plans: [{ name, theta, markers }], stopped }, nest → { theta, placed }; null khi đã hủy
//   keepBest  dừng tìm và lấy phương án tốt nhất đang có; báo lỗi khi chưa có phương án nào
//   cancel    bỏ lượt tính
// onUpdate nhận { state, ahead, elapsed, seconds, nested, best: { efficiency, fabric, version, at } } sau mỗi lần hỏi.
// Khi có bản tốt hơn, view.fresh = { version, at, efficiency, fabric, plans: [{ name, theta, markers }] } là cả sơ đồ để vẽ.
// Trang hỏi lại đều đặn thay vì giữ một kết nối vài phút, vì đường hầm công khai thường ngắt kết nối dài.

const EVERY = 700;       // ms giữa hai lần hỏi
const RETRIES = 12;      // số lần mất mạng liên tiếp còn chịu được
const PATIENCE = 30000;  // ms chờ một câu trả lời
const LOST = "Mất kết nối với máy chủ tính toán. Kiểm tra mạng rồi bấm tính lại.";

const wait = (ms) => new Promise((resolve) => { setTimeout(resolve, ms); });

/** Trả JSON; lỗi do máy chủ báo có `refused = true`, lỗi mạng thì không. */
async function call(path, method = "GET", body) {
  // Mạng rớt lặng lẽ thì fetch có thể treo rất lâu, nên câu hỏi nào quá hạn cũng tính là một lần mất mạng.
  const response = await fetch(path, { method, headers: body && { "Content-Type": "application/json" }, body: body && JSON.stringify(body), signal: AbortSignal.timeout(PATIENCE) })
    .catch(() => { throw new Error(LOST); });
  const data = await response.json().catch(() => null);
  if (response.ok && data) return data;
  // 5xx hay trang HTML là của đường hầm khi mạng chập chờn, còn JSON có `error` là câu trả lời của máy chủ.
  throw Object.assign(new Error(data?.error ?? LOST), { refused: Boolean(data?.error) });
}

export function startJob(message, onUpdate = () => {}, every = EVERY) {
  let path = null, stopped = false, drawn = 0;

  const run = async () => {
    try {
      path = `/api/jobs/${(await call("/api/jobs", "POST", message)).id}`;
    } catch (error) {
      if (stopped) return null;
      throw error.refused ? error : new Error("Chưa nối được máy chủ tính toán. Mở trang bằng lệnh python -m finals_api.");
    }
    if (stopped) { call(path, "DELETE").catch(() => {}); return null; }
    for (let failures = 0; ;) {
      let view;
      try {
        view = await call(path);
        if (view.best?.version > drawn) {
          // Chỉ để xem: lượt tính có thể vừa xong giữa hai câu hỏi, khi đó lần hỏi sau có kết quả cuối.
          view.fresh = await call(`${path}/best`).catch(() => null);
          drawn = view.fresh?.version ?? drawn;
        }
        failures = 0;
      } catch (error) {
        if (stopped) return null;
        if (error.refused || ++failures > RETRIES) throw error.refused ? error : new Error(LOST);
        await wait(every);
        continue;
      }
      if (stopped || view.state === "cancelled") return null;
      if (view.state === "ready") return view.result;
      if (view.state === "failed") throw new Error(view.error);
      onUpdate(view);
      await wait(every);
    }
  };

  return {
    done: run(),
    keepBest: async () => {
      if (!path) throw new Error("Máy chủ chưa nhận lượt tính.");
      await call(`${path}/finish`, "POST", {});
    },
    cancel: () => {
      stopped = true;
      if (path) call(path, "DELETE").catch(() => {});
    },
  };
}
