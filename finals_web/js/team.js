// Tên đội và thành viên. Chỉ cần điền mảng `members`: chân trang và báo cáo tự cập nhật.
//
// Mỗi người một dòng, đủ họ tên và MSSV, đặt trong dấu nháy để giữ số 0 ở đầu:
//   { name: "Họ và tên", id: "MSSV" },
export const TEAM = {
  name: "Khô Gà Xé Sợi",
  members: [
    { name: "Lê Trung Vinh", id: "25120470" },
    { name: "Nguyễn Chí Thành", id: "25120438" },
    { name: "Lê Nam Khánh", id: "25120355" },
    { name: "Hong Dao Kiệt", id: "26127242" },
  ],
};

/** Mỗi thành viên thành một dòng chữ. Mục chưa có tên bị bỏ qua. */
export const memberLines = (team = TEAM) => team.members
  .filter((member) => member.name?.trim())
  .map(({ name, id }) => name.trim() + (id ? `, MSSV ${id}` : ""));

/** Điền tên đội và danh sách vào chân trang. Danh sách trống thì vẫn ẩn. */
export function fillFooter(root, team = TEAM) {
  root.querySelector("[data-team-name]").textContent = team.name;
  const list = root.querySelector("[data-team-members]"), lines = memberLines(team);
  list.replaceChildren(...lines.map((line) => Object.assign(root.ownerDocument.createElement("li"), { textContent: line })));
  list.hidden = !lines.length;
}

// Báo cáo và bài kiểm tra cũng nạp tệp này, có khi ngoài trình duyệt.
const footer = globalThis.document?.getElementById("teamFooter");
if (footer) fillFooter(footer);
