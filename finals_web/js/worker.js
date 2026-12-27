// Chạy thuật toán ngoài luồng giao diện, để trang vẫn mượt và nút Dừng dừng được ngay.
import { check, readProblem, turnProblem } from "./plan.js";
import { chooseTheta, nest, solve } from "./solver.js";

onmessage = ({ data: { task, input, settings, sets, locked, theta } }) => {
  try {
    const problem = readProblem(input);
    if (task === "nest") {
      const base = theta ?? chooseTheta(problem, settings);
      return postMessage({ done: { theta: base, placed: nest(turnProblem(problem, base), sets, settings, locked) } });
    }
    const plans = solve(problem, settings, (text) => postMessage({ progress: text }));
    postMessage({ progress: "Đang kiểm tra các phương án" });
    postMessage({ done: plans.map((plan) => ({ ...plan, report: check(turnProblem(problem, plan.theta), plan.markers, settings) })) });
  } catch (error) {
    postMessage({ error: error.message });
  }
};
