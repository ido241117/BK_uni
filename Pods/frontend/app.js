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
function courseTableRow(item) {
  const row = el("tr");
  const label = item.isGroup ? "Yêu cầu khối" : courseState(item.flag);
  const status = el("span", item.isGroup ? "status-pill group-pill" : item.flag === 1 || item.flag === "1" ? "status-pill passed-pill" : "status-pill pending-pill", label);
  const stateCell = el("td");
  stateCell.append(status);
  const codeCell = el("td", "course-code", item.code || "—");
  if (!item.isGroup && item.code) {
    const history = el("button", "course-history-button", "Lịch sử");
    history.type = "button";
    history.setAttribute("aria-label", `Xem lịch sử mở môn ${item.code}`);
    history.addEventListener("click", () => showCourseHistory(item.code));
    codeCell.append(history);
  }
  row.append(codeCell, nameCell(item.name),
    el("td", "group-cell", item.groupName), el("td", "credit-cell", item.credits), stateCell);
  return row;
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
  const message = !progressAvailable ? "Chưa lấy được tiến độ học tập." : tableGroups.length ? "Không tìm thấy môn hoặc khối phù hợp." : "myBK chưa trả danh sách khối.";
  replace($("course-groups"), sections.length ? sections : [empty(message)]);
  $("course-meta").textContent = query && sections.length ? `${sections.length} khối phù hợp` : "";
}
$("course-search").addEventListener("input", drawCourses);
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
  info.append(el("p", null, `Điểm tổng kết: ${number} · Điểm chữ: ${letter}`), el("p", "grade-detail-note", "Chưa lấy được điểm thành phần từ myBK."));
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
function renderImport(data) {
  $("connect-section").hidden = true;
  $("dashboard").hidden = true;
  $("import-summary").hidden = false;
  $("disconnect").hidden = false;
  $("roadmap-link").hidden = false;
  $("welcome-title").textContent = "Tổng quan học tập.";
  $("import-curriculum").textContent = data.curriculum_name || data.curriculum_code;
  const when = data.updated_at ? ` · myBK cập nhật ${data.updated_at.split("-").reverse().join("/")}` : "";
  $("import-detail").textContent = `Mã CTĐT ${data.curriculum_code} · đọc từ ${data.format === "pdf" ? "file PDF" : "nội dung dán"}${when}.`;
  $("import-credits").textContent = data.total_earned != null ? `${data.total_earned} / ${data.total_required}` : "—";
  $("import-passed").textContent = data.passed_count;
  $("import-cohort").textContent = data.admission_year || "—";
  const unknown = data.unknown_codes || [];
  $("import-unknown").textContent = unknown.length ? `Pods chưa có các mã này trong danh mục nên bỏ qua: ${unknown.join(", ")}.` : "";
}
function render(data) {
  if (data.source === "import") { renderImport(data); return; }
  $("import-summary").hidden = true;
  $("connect-section").hidden = true;
  $("dashboard").hidden = false;
  $("disconnect").hidden = false;
  $("roadmap-link").hidden = false;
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
  $("curriculum-detail").textContent = data.curriculum_code ? `Mã CTĐT · ${data.curriculum_code}` : "Chưa tìm thấy mã chương trình trong myBK.";
  const catalogHints = {matched: "Đã tìm thấy chương trình trong dữ liệu Pods · đang tiếp tục kiểm chứng", not_found: "Pods chưa có chương trình này trong dữ liệu local", multiple_versions: "Có nhiều phiên bản; Pods cần xác định bản phù hợp", unavailable: "Chưa kết nối được database chương trình", unknown: "Chưa xác định được chương trình"};
  $("catalog-hint").textContent = catalogHints[catalog.status] || catalogHints.unknown;
  const names = {progress: "tiến độ", grades: "bảng điểm", schedule: "thời khóa biểu"};
  const failed = Object.keys(names).filter((key) => data.source_status[key] !== "success").map((key) => names[key]);
  const warnings = [];
  if (failed.length) warnings.push(`Chưa lấy được ${failed.join(", ")}. Các phần đó chưa được coi là dữ liệu rỗng.`);
  if (academicSummary.status !== "success") warnings.push("myBK chưa trả thống kê tín chỉ và điểm tích lũy.");
  if (data.needs_review) warnings.push("Có một số dòng cần kiểm tra thêm trước khi dùng để tính lộ trình.");
  $("source-warning").hidden = !warnings.length;
  $("source-warning").textContent = warnings.join(" ");
  $("group-count").textContent = data.source_status.progress === "success" ? `${data.groups.length} khối` : "";
  $("schedule-count").textContent = data.source_status.schedule === "success" ? `${data.schedule.length} mã` : "";
  $("schedule-semester").textContent = data.semester_source === "mybk_current" ? "Hiện hành theo myBK" : "Kỳ bạn đã chọn";
  scheduleRows = data.schedule; scheduleExpanded = false; scheduleAvailable = data.source_status.schedule === "success"; drawSchedule();
  tableGroups = data.groups; openGroups.clear(); progressAvailable = data.source_status.progress === "success";
  $("course-search").value = "";
  drawCourses();
  $("grade-count").textContent = data.source_status.grades === "success" ? `${data.attempts.length} lần học` : "Chưa có dữ liệu";
  gradeRows = data.attempts; openGradeTerms.clear(); gradesAvailable = data.source_status.grades === "success";
  $("grade-search").value = ""; drawGrades();
  showPanel(location.hash === "#grades" ? "grades" : "schedule");
}
function showDisconnected() {
  $("connect-section").hidden = false;
  $("import-summary").hidden = true;
  $("paste").value = "";
  $("pdf").value = "";
  $("import-message").textContent = "";
  $("dashboard").hidden = true;
  $("disconnect").hidden = true;
  $("roadmap-link").hidden = true;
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
    if (result.connected) render(result.data); else showDisconnected();
  } catch (_) {
    showDisconnected();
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
$("disconnect").addEventListener("click", async () => {
  try {
    const response = await fetch("/api/disconnect", {method: "POST"});
    if (!response.ok) throw new Error();
    showDisconnected();
  } catch (_) {
    $("source-warning").hidden = false;
    $("source-warning").textContent = "Chưa ngắt được kết nối. Vui lòng thử lại.";
  }
});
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
  if (!text && !file) { $("import-message").textContent = "Dán nội dung trang Tiến độ hoặc chọn file PDF trước nhé."; return; }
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
async function loadConfig() {
  try {
    const response = await fetch("/api/config", {cache: "no-store"});
    if (response.ok && (await response.json()).sso_enabled) $("sso-choice").hidden = false;
  } catch (_) { /* SSO giữ ẩn */ }
}
loadConfig();
loadSession();
