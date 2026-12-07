"use strict";

const $ = (id) => document.getElementById(id);
const el = (tag, className, text) => {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined && text !== null) node.textContent = String(text);
  return node;
};
const replace = (node, children) => node.replaceChildren(...children);

let theme = localStorage.getItem("pods-theme") || (matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light");
function applyTheme() {
  document.documentElement.dataset.theme = theme;
  $("theme").textContent = theme === "dark" ? "☼" : "☾";
  $("theme").setAttribute("aria-label", theme === "dark" ? "Chuyển sang chế độ sáng" : "Chuyển sang chế độ tối");
}
applyTheme();
$("theme").addEventListener("click", () => {
  theme = theme === "dark" ? "light" : "dark";
  localStorage.setItem("pods-theme", theme);
  applyTheme();
});
$("show-password").addEventListener("click", () => {
  const input = $("password");
  const showing = input.type === "password";
  input.type = showing ? "text" : "password";
  $("show-password").textContent = showing ? "Ẩn" : "Hiện";
  $("show-password").setAttribute("aria-label", showing ? "Ẩn mật khẩu" : "Hiện mật khẩu");
});

function courseState(flag) {
  if (flag === 1 || flag === "1") return "myBK báo đạt";
  if (flag === 0 || flag === "0") return "Chưa xác nhận đạt";
  return "Chưa rõ trạng thái";
}
function empty(message) { return el("div", "empty-state", message); }
let tableGroups = [], scheduleRows = [], scheduleExpanded = false;
let progressAvailable = false, scheduleAvailable = false, activeSemester = null;
let gradeRows = [], gradesAvailable = false;
const openGroups = new Set(), openGradeTerms = new Set();

function showPanel(panel) {
  for (const button of document.querySelectorAll(".dashboard-tab")) {
    const selected = button.dataset.panel === panel;
    button.setAttribute("aria-pressed", String(selected));
    $(`panel-${button.dataset.panel}`).hidden = !selected;
  }
}
document.querySelectorAll(".dashboard-tab").forEach(button => button.addEventListener("click", () => showPanel(button.dataset.panel)));

function nextCalendarTerm(semester) {
  const text = String(semester || "");
  if (!/^20\d{2}[123]$/.test(text)) return null;
  const year = Number(text.slice(0, 4)), kind = Number(text[4]);
  if (kind === 3 && year === 2099) return null;
  return kind === 3 ? `${year + 1}1` : `${year}${kind + 1}`;
}
let historyRequest = 0;
async function showCourseHistory(course) {
  const target = nextCalendarTerm(activeSemester);
  const dialog = $("history-dialog");
  const request = ++historyRequest;
  $("history-title").textContent = course;
  $("history-caption").textContent = activeSemester ? `6 kỳ gần đây đến ${activeSemester}` : "6 kỳ gần đây";
  $("history-content").textContent = "Đang tải lịch sử…";
  dialog.showModal();
  if (!target) {
    $("history-content").textContent = "Chưa xác định được kỳ đang xem.";
    return;
  }
  try {
    const response = await fetch(`/api/course-history/${encodeURIComponent(course)}?target_term=${encodeURIComponent(target)}`, {cache: "no-store"});
    if (!response.ok) throw new Error();
    const data = await response.json();
    if (request !== historyRequest || !dialog.open) return;
    const labels = {recorded: "Có ghi nhận", not_recorded: "Không thấy bản ghi", term_not_in_dataset: "Chưa có dữ liệu kỳ",
                    course_not_found: "Chưa có dữ liệu môn", ambiguous_course_code: "Cần kiểm tra mã môn"};
    const rows = (data.history || []).map(entry => {
      const row = el("div", "history-row");
      row.append(el("strong", null, entry.term), el("span", null, labels[entry.status] || "Chưa rõ"));
      return row;
    });
    replace($("history-content"), rows.length ? rows : [el("p", null, "Chưa có dữ liệu lịch sử.")]);
  } catch (_) {
    if (request === historyRequest && dialog.open) $("history-content").textContent = "Chưa lấy được lịch sử. Bạn thử lại sau nhé.";
  }
}
$("history-close").addEventListener("click", () => $("history-dialog").close());
$("history-dialog").addEventListener("close", () => { historyRequest++; });

function tableEmpty(message, columns) {
  const row = el("tr", "table-empty-row");
  const cell = el("td", "table-empty", message);
  cell.colSpan = columns;
  row.append(cell);
  return row;
}
function nameCell(name) {
  const cell = el("td", "name-cell");
  cell.append(el("span", "course-dot"), el("span", "course-name", name));
  return cell;
}
function scheduleLine(course) {
  const row = el("tr");
  row.append(el("td", "course-code", course.course_code || "—"),
    nameCell(course.source_course_name || course.course_code || "Chưa có tên"),
    el("td", "credit-cell", course.source_credits === null || course.source_credits === undefined ? "—" : `${course.source_credits} TC`),
    el("td", null, "Từ thời khóa biểu"));
  return row;
}
function drawSchedule() {
  const shown = scheduleExpanded ? scheduleRows : scheduleRows.slice(0, 8);
  replace($("schedule-list"), shown.length ? shown.map(scheduleLine) : [tableEmpty(scheduleAvailable ? "Chưa có dòng lịch cho kỳ này." : "Chưa lấy được thời khóa biểu.", 4)]);
  $("schedule-more").hidden = scheduleRows.length <= 8;
  $("schedule-more").textContent = scheduleExpanded ? "Thu gọn" : `Xem tất cả ${scheduleRows.length} mã`;
  $("schedule-meta").textContent = scheduleRows.length ? `Hiển thị ${shown.length} / ${scheduleRows.length}` : "";
}
$("schedule-more").addEventListener("click", () => { scheduleExpanded = !scheduleExpanded; drawSchedule(); });

function searchable(value) {
  return String(value || "").toLocaleLowerCase("vi").normalize("NFD").replace(/[\u0300-\u036f]/g, "").replace(/đ/g, "d");
}
// Hiệu chỉnh như BK_uni (07/12): một nút "Hiệu chỉnh" ở đầu bảng; bật lên thì mỗi môn có 3 nút Đạt / Đang học /
// Chưa học, thay đổi gom vào nháp ("N thay đổi chưa lưu"), "Lưu" gửi một lần PUT /api/course-statuses. Chọn đúng
// trạng thái myBK = bỏ hiệu chỉnh. Lõi, TC khối, tổng TC và popup "Môn đang học" cùng dùng một danh sách.
const STATE_LABEL = {completed: "Đạt", "in-progress": "Đang học", "not-started": "Chưa học"};
let adjusting = false;
const adjustDraft = new Map();  // mã → completed | in-progress | not-started | mybk
const overridesNow = () => (currentData && currentData.overrides) || {};
function myBkState(code, flag) {
  const base = currentData && currentData.base && currentData.base.flags;
  const f = base && code in base ? base[code] : flag;
  return f === 1 || f === "1" ? "completed" : "not-started";
}
function savedState(code, flag) { return overridesNow()[code] || myBkState(code, flag); }
function shownState(code, flag) {
  const d = adjustDraft.get(code);
  return d === "mybk" ? myBkState(code, flag) : d || savedState(code, flag);
}
function adjustChips(code, flag, saved) {
  const wrap = el("div", "adjust-chips");
  const now = shownState(code, flag);
  for (const [value, label] of Object.entries(STATE_LABEL)) {
    const b = el("button", "chip" + (now === value ? " active" : ""), label);
    b.type = "button";
    b.setAttribute("aria-pressed", String(now === value));
    b.setAttribute("aria-label", `${code}: ${label}`);
    b.addEventListener("click", () => {
      if (value === saved) adjustDraft.delete(code);
      else if (value === myBkState(code, flag)) adjustDraft.set(code, "mybk");
      else adjustDraft.set(code, value);
      drawAdjustBar();
      drawCourses();
    });
    wrap.append(b);
  }
  if (adjustDraft.has(code)) wrap.append(el("span", "unsaved-tag", "Chưa lưu"));
  return wrap;
}
function drawAdjustBar() {
  $("adjust-toggle").hidden = adjusting;
  $("adjust-bar").hidden = !adjusting;
  $("adjust-count").textContent = adjustDraft.size ? `${adjustDraft.size} thay đổi chưa lưu` : "Chọn Đạt / Đang học / Chưa học cho từng môn";
  $("adjust-save").disabled = !adjustDraft.size;
}
$("adjust-toggle").addEventListener("click", () => { adjusting = true; adjustDraft.clear(); drawAdjustBar(); drawCourses(); });
$("adjust-cancel").addEventListener("click", () => { adjusting = false; adjustDraft.clear(); drawAdjustBar(); drawCourses(); });
$("adjust-save").addEventListener("click", async () => {
  if (!adjustDraft.size) return;
  $("adjust-save").disabled = true;
  try {
    const response = await fetch("/api/course-statuses", {method: "PUT", headers: {"content-type": "application/json"},
      body: JSON.stringify({changes: Object.fromEntries(adjustDraft)})});
    const body = await response.json();
    if (!response.ok) throw new Error(body.detail || "Chưa lưu được.");
    const n = adjustDraft.size;
    currentData.overrides = body.overrides;
    if (body.groups) { currentData.groups = body.groups; tableGroups = body.groups; }
    if (body.summary) { currentData.academic_summary = body.summary; $("credit-total").textContent = body.summary.credits || "—"; }
    adjusting = false; adjustDraft.clear(); drawAdjustBar(); drawCourses();
    $("course-meta").textContent = `Đã lưu ${n} thay đổi${body.saved ? " vào tài khoản" : ""}. Tín chỉ đã tính lại; trang Lộ trình tính theo trạng thái này.`;
  } catch (error) {
    $("adjust-save").disabled = false;
    $("course-meta").textContent = error.message;
  }
});
function courseTableRow(item) {
  const row = el("tr");
  const label = item.isGroup ? "Yêu cầu khối" : courseState(item.flag);
  const status = el("span", item.isGroup ? "status-pill group-pill" : item.flag === 1 || item.flag === "1" ? "status-pill passed-pill" : "status-pill pending-pill", label);
  const stateCell = el("td");
  stateCell.append(status);
  if (!item.isGroup && item.code) {
    const saved = savedState(item.code, item.flag);
    const ov = overridesNow()[item.code];
    if (ov) status.textContent = `Bạn sửa: ${STATE_LABEL[ov]}`;
    if (adjusting) stateCell.replaceChildren(adjustChips(item.code, item.flag, saved));
  }
  const codeCell = el("td", "course-code", item.code || "—");
  if (!item.isGroup && item.code) {
    const history = el("button", "course-history-button", "Lịch sử");
    history.type = "button";
    history.setAttribute("aria-label", `Xem lịch sử mở môn ${item.code}`);
    history.addEventListener("click", () => showCourseHistory(item.code));
    codeCell.append(history);
  }
  row.append(codeCell, item.isGroup || !item.code ? nameCell(item.name) : openableNameCell(item.code, item.name),
    el("td", "group-cell", item.groupName), el("td", "credit-cell", item.credits), stateCell);
  return row;
}
// Bấm tên môn: mở Chi tiết môn (đề cương, kỳ đã mở, quan hệ) — course-detail.js.
function openableNameCell(code, name) {
  const cell = el("td", "name-cell");
  const button = el("button", "course-open");
  button.type = "button";
  button.title = "Xem chi tiết môn, đề cương";
  button.append(el("span", "course-dot"), el("span", "course-name", name));
  button.addEventListener("click", () => window.podsCourseDetail.open(code));
  cell.append(button);
  return cell;
}
// Ô tìm cũng tra cả danh mục toàn trường (môn ngoài CTĐT), để xem đề cương môn bất kỳ.
let catalogTimer = null, catalogRequest = 0;
function drawCatalogHits(query) {
  clearTimeout(catalogTimer);
  const box = $("catalog-hits");
  const mine = ++catalogRequest;
  if (query.length < 2) { box.replaceChildren(); return; }
  catalogTimer = setTimeout(async () => {
    try {
      const {courses} = await (await fetch(`/api/course-search?q=${encodeURIComponent(query)}`, {cache: "no-store"})).json();
      if (mine !== catalogRequest) return;
      const inTable = new Set(tableGroups.flatMap((g) => (g.courses || []).map((c) => c.code)));
      const hits = (courses || []).filter((c) => !inTable.has(c.code));
      if (!hits.length) { box.replaceChildren(); return; }
      const heading = el("h3", "", `Môn khác trong danh mục toàn trường (${hits.length})`);
      box.replaceChildren(heading, ...hits.map((c) => {
        const b = el("button", "catalog-hit");
        b.type = "button";
        b.append(el("strong", "", c.code), el("span", "", c.name), el("small", "", `${c.credits} TC${c.block ? " · " + c.block : ""}`));
        b.addEventListener("click", () => window.podsCourseDetail.open(c.code));
        return b;
      }));
    } catch (_) { if (mine === catalogRequest) box.replaceChildren(); }
  }, 250);
}
function drawCourses() {
  const query = searchable($("course-search").value.trim());
  const sections = [];
  tableGroups.forEach((group, index) => {
    const groupName = group.name || "Khối chưa có tên";
    const rows = group.courses.length ? group.courses.map(course => ({
      code: course.code, name: course.name || course.code || "Chưa có tên môn", groupName,
      credits: course.credits === null || course.credits === undefined ? "—" : `${course.credits} TC`,
      flag: course.source_pass_flag, isGroup: false,
    })) : [{code: null, name: group.type === "TUCHON_TUDO" ? "Tín chỉ tự chọn tự do" : "Khối chưa liệt kê môn",
      groupName, credits: group.required === null || group.required === undefined ? "—" : `${group.earned ?? "—"} / ${group.required} TC`,
      flag: null, isGroup: true}];
    const shown = rows.filter(item => !query || searchable(`${item.code || ""} ${item.name} ${item.groupName}`).includes(query));
    if (!shown.length) return;
    const section = el("details", "course-group");
    section.open = query ? true : openGroups.has(index);
    section.addEventListener("toggle", () => { if (!$("course-search").value.trim()) { if (section.open) openGroups.add(index); else openGroups.delete(index); } });
    const summary = el("summary", "course-group-summary");
    const title = el("span", "group-title", groupName);
    const info = el("span", "group-summary-meta", group.earned != null && group.required != null ? `${group.earned} / ${group.required} TC` : `${group.courses.length} môn`);
    summary.append(title, info, el("span", "group-chevron", "⌄"));
    const wrap = el("div", "group-table-wrap"), table = el("table", "data-table group-table"), body = el("tbody");
    for (const item of shown) {
      const row = courseTableRow(item);
      row.removeChild(row.children[2]);
      body.appendChild(row);
    }
    table.appendChild(body); wrap.appendChild(table); section.append(summary, wrap); sections.push(section);
  });
  const message = !progressAvailable ? "Chưa lấy được tiến độ học tập." : tableGroups.length ? "Không có trong CTĐT của bạn; xem danh mục toàn trường bên dưới." : "myBK chưa trả danh sách khối.";
  replace($("course-groups"), sections.length ? sections : [empty(message)]);
  $("course-meta").textContent = query && sections.length ? `${sections.length} khối phù hợp` : "";
}
$("course-search").addEventListener("input", () => { drawCourses(); drawCatalogHits($("course-search").value.trim()); });
function attemptLine(attempt) {
  const line = el("details", "grade-course"), summary = el("summary", "grade-course-summary");
  const left = el("span", "grade-course-title");
  const knownCourse = tableGroups.flatMap(group => group.courses || []).find(course => course.code === attempt.code);
  left.append(el("strong", null, attempt.code || "Chưa có mã môn"));
  if (knownCourse?.name) left.append(el("span", "grade-course-name", knownCourse.name));
  const grade = attempt.letter !== null && attempt.letter !== "" ? attempt.letter : attempt.grade;
  summary.append(left, el("span", "course-state", grade === null || grade === undefined || grade === "" ? "Chưa có điểm" : String(grade)), el("span", "group-chevron", "⌄"));
  const info = el("div", "grade-course-detail");
  const number = attempt.grade === null || attempt.grade === undefined || attempt.grade === "" ? "Chưa có" : String(attempt.grade);
  const letter = attempt.letter === null || attempt.letter === undefined || attempt.letter === "" ? "Chưa có" : String(attempt.letter);
  info.append(el("p", null, `Điểm tổng kết: ${number} · Điểm chữ: ${letter}`));
  line.append(summary, info);
  return line;
}
function drawGrades() {
  const query = searchable($("grade-search").value.trim());
  const grouped = new Map();
  for (const row of gradeRows) {
    if (query && !searchable(`${row.code || ""} ${row.semester || ""}`).includes(query)) continue;
    const semester = row.semester || "Chưa rõ kỳ";
    if (!grouped.has(semester)) grouped.set(semester, []);
    grouped.get(semester).push(row);
  }
  const sections = [...grouped.entries()].sort(([a], [b]) => b.localeCompare(a)).map(([semester, rows]) => {
    const section = el("details", "course-group"); section.open = query ? true : openGradeTerms.has(semester);
    section.addEventListener("toggle", () => { if (!$("grade-search").value.trim()) { if (section.open) openGradeTerms.add(semester); else openGradeTerms.delete(semester); } });
    const summary = el("summary", "course-group-summary");
    summary.append(el("span", "group-title", semester === "Chưa rõ kỳ" ? semester : `Học kỳ ${semester}`), el("span", "group-summary-meta", `${rows.length} lần học`), el("span", "group-chevron", "⌄"));
    const body = el("div", "grade-group-body"); rows.forEach(row => body.appendChild(attemptLine(row)));
    section.append(summary, body); return section;
  });
  replace($("attempts-list"), sections.length ? sections : [empty(!gradesAvailable ? "Chưa lấy được bảng điểm." : "Không tìm thấy lần học phù hợp.")]);
  $("grade-meta").textContent = query && sections.length ? `${sections.length} học kỳ phù hợp` : "";
}
$("grade-search").addEventListener("input", drawGrades);
let currentData = null;
function savedNote(data) {  // "lấy lúc" theo giờ máy người dùng; chỉ có khi đã lưu vào tài khoản
  if (!data.saved_at) return "";
  const t = new Date(data.saved_at);
  return Number.isNaN(t.getTime()) ? "" : ` · lấy lúc ${t.toLocaleString("vi-VN", {hour: "2-digit", minute: "2-digit", day: "2-digit", month: "2-digit", year: "numeric"})}`;
}  // tiến độ đang hiển thị; còn giữ khi sinh viên bấm "Cập nhật tiến độ"
// 07/12: Pods không có đúng CTĐT của sinh viên (vd CLC) → dùng tạm bản gần nhất hoặc để sinh viên tự chọn.
let curriculaList = null;
function drawNotice(data) {
  const n = data.curriculum_notice;
  $("curriculum-notice").hidden = !n;
  $("curriculum-picker").hidden = !n || n.mode !== "missing";
  $("curriculum-message").textContent = "";
  if (!n) return;
  const kind = (n.requested || "").includes("_CLC_") ? " (chất lượng cao / tiếng Anh)" : "";
  const asked = n.requested ? `${n.requested}${kind}` : "của bạn";
  const texts = {
    closest: `Pods chưa có dữ liệu CTĐT ${asked}, đang dùng tạm ${n.used_name} (${n.used}) là bản gần nhất. Gợi ý có thể lệch so với chương trình thật; nếu chưa đúng, hãy chọn CTĐT khác.`,
    manual: `Pods chưa có dữ liệu CTĐT ${asked}; đang dùng ${n.used_name} (${n.used}) theo lựa chọn của bạn. Gợi ý có thể lệch so với chương trình thật.`,
    missing: `Pods chưa có dữ liệu CTĐT ${asked} và chưa tìm được bản gần nhất. Chọn CTĐT gần với bạn nhất để Pods tính lộ trình.`};
  $("notice-text").textContent = texts[n.mode] || "";
  const outside = n.outside || [];
  $("notice-outside").hidden = !outside.length;
  $("notice-outside").textContent = `Môn bạn đã đạt nhưng không có trong CTĐT đang dùng (${outside.length}): ${outside.join(", ")}.`;
  $("notice-choose").hidden = n.mode === "missing";
  if (n.mode === "missing") loadCurricula();
}
async function loadCurricula() {
  if (!curriculaList) {
    try { curriculaList = (await (await fetch("/api/curricula", {cache: "no-store"})).json()).curricula; }
    catch (_) { $("curriculum-message").textContent = "Chưa tải được danh sách CTĐT. Tải lại trang nhé."; return; }
  }
  drawCurricula();
}
function drawCurricula() {
  const q = $("curriculum-search").value.trim().toLowerCase();
  const hits = (curriculaList || []).filter((c) => !q || c.code.toLowerCase().includes(q) || c.name.toLowerCase().includes(q)).slice(0, 30);
  replace($("curriculum-results"), hits.length ? hits.map((c) => {
    const b = el("button", "", `${c.name} · ${c.code}`);
    b.type = "button";
    b.addEventListener("click", () => chooseCurriculum(c.code));
    return b;
  }) : [el("p", "table-footnote", "Không có CTĐT khớp.")]);
}
async function chooseCurriculum(code) {
  $("curriculum-message").textContent = "Đang đổi CTĐT…";
  try {
    const response = await fetch("/api/curriculum", {method: "PUT", headers: {"content-type": "application/json"}, body: JSON.stringify({code})});
    const result = await response.json();
    if (!response.ok) throw new Error(result.detail || "Chưa đổi được CTĐT.");
    render(result.data);
  } catch (error) {
    $("curriculum-message").textContent = error.message;
  }
}
$("curriculum-search").addEventListener("input", drawCurricula);
$("notice-choose").addEventListener("click", () => { $("curriculum-picker").hidden = false; loadCurricula(); $("curriculum-search").focus(); });
function renderImport(data) {
  $("connect-section").hidden = true;
  $("dashboard").hidden = true;
  $("import-summary").hidden = false;
  $("update-progress").hidden = false;
  $("welcome-title").textContent = "Tổng quan học tập.";
  $("import-curriculum").textContent = data.curriculum_name || data.curriculum_code || "Chưa xác định chương trình";
  const when = data.updated_at ? ` · myBK cập nhật ${data.updated_at.split("-").reverse().join("/")}` : "";
  $("import-detail").textContent = `Mã CTĐT ${data.curriculum_code || (data.curriculum_notice || {}).requested || "—"} · đọc từ ${{pdf: "file PDF", saved: "dữ liệu đã lưu"}[data.format] || "nội dung dán"}${when}${savedNote(data)}.`;
  $("import-credits").textContent = data.total_earned != null ? `${data.total_earned} / ${data.total_required}` : "—";
  $("import-passed").textContent = data.passed_count;
  $("import-cohort").textContent = data.admission_year || "—";
  const unknown = data.unknown_codes || [];
  $("import-unknown").textContent = unknown.length ? `Pods chưa có các mã này trong danh mục nên bỏ qua: ${unknown.join(", ")}.` : "";
}
function render(data) {
  currentData = data;
  $("login-gate").hidden = true;
  drawNotice(data);
  const canPlan = !data.curriculum_notice || data.curriculum_notice.mode !== "missing";
  $("roadmap-link").hidden = !canPlan;
  document.querySelector(".import-next").hidden = !canPlan;
  if (data.source === "import" && !data.groups) { renderImport(data); return; }  // tiến độ lưu trước 07/12
  $("import-summary").hidden = true;
  $("connect-section").hidden = true;
  $("dashboard").hidden = false;
  $("update-progress").hidden = false;
  const profile = data.profile || {};
  activeSemester = data.semester || null;
  $("welcome-title").textContent = profile.first_name ? `Chào ${profile.first_name}!` : "Tổng quan học tập";
  $("welcome-subtitle").textContent = "Mọi thông tin học tập của bạn, gọn gàng trong một nơi.";
  $("profile-name").textContent = profile.name || "Chưa có thông tin";
  $("profile-major").textContent = profile.major || "Chưa có thông tin";
  $("profile-class").textContent = profile.class_code || "Chưa có thông tin";
  $("profile-cohort").textContent = profile.cohort || "Chưa có thông tin";
  $("profile-department").textContent = profile.department || "Chưa có thông tin";
  const academicSummary = data.academic_summary || {};
  $("credit-total").textContent = academicSummary.credits || "—";
  $("gpa-ten").textContent = academicSummary.gpa_10 || "—";
  $("gpa-four").textContent = academicSummary.gpa_4 || "—";
  $("semester-stat").textContent = data.semester || "—";
  const catalog = data.catalog || {};
  $("curriculum-name").textContent = catalog.name || "Chương trình của bạn";
  $("curriculum-detail").textContent = data.curriculum_code ? `Mã CTĐT · ${data.curriculum_code}${savedNote(data)}` : "Chưa tìm thấy mã chương trình trong myBK.";
  const catalogHints = {matched: "Đã tìm thấy chương trình trong dữ liệu Pods · đang tiếp tục kiểm chứng", not_found: "Pods chưa có chương trình này trong dữ liệu local", multiple_versions: "Có nhiều phiên bản; Pods cần xác định bản phù hợp", unavailable: "Chưa kết nối được database chương trình", unknown: "Chưa xác định được chương trình"};
  $("catalog-hint").textContent = catalogHints[catalog.status] || catalogHints.unknown;
  const names = {progress: "tiến độ", grades: "bảng điểm", schedule: "thời khóa biểu"};
  const failed = Object.keys(names).filter((key) => !["success", "not_in_paste"].includes(data.source_status[key]) && !(data.source === "import" && key === "grades")).map((key) => names[key]);
  const warnings = [];
  if (failed.length) warnings.push(`Chưa lấy được ${failed.join(", ")}. Các phần đó chưa được coi là dữ liệu rỗng.`);
  if (academicSummary.status !== "success") warnings.push("myBK chưa trả thống kê tín chỉ và điểm tích lũy.");
  if (data.source === "import") warnings.length = 0;  // bản dán: không có TKB/GPA là bình thường
  if (data.needs_review) warnings.push("Có một số dòng cần kiểm tra thêm trước khi dùng để tính lộ trình.");
  $("source-warning").hidden = !warnings.length;
  $("source-warning").textContent = warnings.join(" ");
  $("group-count").textContent = data.source_status.progress === "success" ? `${data.groups.length} khối` : "";
  $("schedule-count").textContent = data.source_status.schedule === "success" ? `${data.schedule.length} mã` : "";
  $("schedule-semester").textContent = data.semester_source === "mybk_current" ? "Hiện hành theo myBK" : "Kỳ bạn đã chọn";
  scheduleRows = data.schedule; scheduleExpanded = false; scheduleAvailable = data.source_status.schedule === "success"; drawSchedule();
  if (data.source_status.schedule === "not_in_paste") replace($("schedule-list"), [tableEmpty("Trang Tiến độ dán vào không có thời khóa biểu. Chọn môn đang học ở trang Lộ trình (nút \"Môn đang học\").", 4)]);
  tableGroups = data.groups; openGroups.clear(); progressAvailable = data.source_status.progress === "success";
  $("course-search").value = "";
  $("catalog-hits").replaceChildren();
  adjusting = false; adjustDraft.clear(); drawAdjustBar();
  drawCourses();
  $("grade-count").textContent = data.source_status.grades === "success" ? `${data.attempts.length} lần học` : "Chưa có dữ liệu";
  gradeRows = data.attempts; openGradeTerms.clear(); gradesAvailable = data.source_status.grades === "success";
  $("grade-search").value = ""; drawGrades();
  showPanel(location.hash === "#grades" ? "grades" : data.source === "import" ? "courses" : "schedule");
}
// Hai cách đưa tiến độ lên: dán/PDF hoặc kết nối myBK (SSO). Lần đầu và khi bấm "Cập nhật tiến độ" đều về đây.
function chooseMethod(method) {
  document.querySelectorAll(".method-tab").forEach((tab) => tab.setAttribute("aria-pressed", String(tab.dataset.method === method)));
  $("method-paste").hidden = method !== "paste";
  $("method-sso").hidden = method !== "sso";
}
document.querySelectorAll(".method-tab").forEach((tab) => tab.addEventListener("click", () => chooseMethod(tab.dataset.method)));
function showChooser() {
  $("login-gate").hidden = true;
  $("connect-section").hidden = false;
  $("connect-kicker").textContent = currentData ? "CẬP NHẬT TIẾN ĐỘ" : "ĐƯA TIẾN ĐỘ LÊN";
  $("cancel-update").hidden = !currentData;
  $("update-progress").hidden = true;
  $("import-summary").hidden = true;
  $("curriculum-notice").hidden = true;
  $("paste").value = "";
  $("pdf").value = "";
  $("import-message").textContent = "";
  $("dashboard").hidden = true;
  $("roadmap-link").hidden = !currentData;
  $("welcome-title").textContent = "Tổng quan học tập.";
  $("password").value = "";
  activeSemester = null;
  if ($("history-dialog").open) $("history-dialog").close();
  $("connect-message").textContent = "";
}
async function loadSession() {
  try {
    const response = await fetch("/api/session", {cache: "no-store"});
    if (!response.ok) throw new Error();
    const result = await response.json();
    if (result.connected) render(result.data); else showChooser();
  } catch (_) {
    showChooser();
    $("import-message").textContent = "Chưa kết nối được với máy chủ Pods. Hãy tải lại trang nhé.";
  }
}
$("connect-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  if (!event.currentTarget.reportValidity()) return;
  const body = {username: $("username").value.trim(), password: $("password").value, semester: $("semester").value.trim() || null};
  $("password").value = "";
  $("connect-button").disabled = true;
  $("connect-button").textContent = "Đang kết nối myBK…";
  $("connect-message").textContent = "Pods đang lấy dữ liệu, chờ mình một chút nha.";
  try {
    const response = await fetch("/api/connect", {method: "POST", headers: {"content-type": "application/json"}, body: JSON.stringify(body)});
    body.password = "";
    const result = await response.json();
    if (!response.ok) throw new Error(result.detail || "Chưa kết nối được myBK.");
    render(result.data);
  } catch (error) {
    body.password = "";
    $("connect-message").textContent = error.message || "Chưa kết nối được myBK. Thử lại sau nhé.";
  } finally {
    $("connect-button").disabled = false;
    $("connect-button").textContent = "Kết nối myBK ✦";
  }
});
$("update-progress").addEventListener("click", showChooser);
$("cancel-update").addEventListener("click", () => { if (currentData) render(currentData); });
function readAsBase64(file) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(String(reader.result).split(",", 2)[1] || "");
    reader.onerror = () => reject(new Error("Chưa đọc được file trên máy bạn."));
    reader.readAsDataURL(file);
  });
}
$("import-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const text = $("paste").value.trim(), file = $("pdf").files[0];
  if (!text && !file) { $("import-message").textContent = "Dán nội dung trang Tiến độ myBK trước nhé."; return; }
  if (file && file.size > 5 * 1024 * 1024) { $("import-message").textContent = "File quá lớn (tối đa 5 MB)."; return; }
  $("import-button").disabled = true;
  $("import-message").textContent = "Pods đang đọc tiến độ…";
  try {
    const body = file ? {pdf_base64: await readAsBase64(file)} : {text};
    const response = await fetch("/api/import", {method: "POST", headers: {"content-type": "application/json"}, body: JSON.stringify(body)});
    const result = await response.json();
    if (!response.ok) throw new Error(result.detail || "Chưa đọc được tiến độ.");
    $("paste").value = "";
    $("import-message").textContent = "";
    render(result.data);
  } catch (error) {
    $("import-message").textContent = error.message || "Chưa đọc được tiến độ. Thử lại sau nhé.";
  } finally {
    $("import-button").disabled = false;
  }
});
async function start() {
  const account = await window.podsAccount.ready;
  const config = window.podsAccount.config;
  if (config.sso_enabled) document.querySelector('.method-tab[data-method="sso"]').hidden = false;
  if (config.google_client_id && !account.logged_in) {
    document.body.classList.add("login-mode");  // màn hình đăng nhập riêng; nút Google do account.js vẽ vào #login-button
    $("login-gate").hidden = false;
    return;
  }
  // Đã đăng nhập: máy chủ tự nạp tiến độ đã lưu (nếu có). Máy chủ tắt đăng nhập (chạy local): dùng phiên tạm như cũ.
  loadSession();
}
start();
