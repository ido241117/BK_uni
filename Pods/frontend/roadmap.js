"use strict";
const $ = (id) => document.getElementById(id);
let sessionData = null;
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
function addCell(row, value) {
  const cell = document.createElement("td");
  cell.textContent = value;
  row.appendChild(cell);
}
function numeric(value) {
  if (value === null || value === undefined || value === "") return null;
  const parsed = Number(value);
  return Number.isFinite(parsed) && parsed >= 0 ? parsed : null;
}
function renderRequirements(data) {
  const body = $("requirement-rows");
  body.replaceChildren();
  if (data.source_status?.progress !== "success") {
    $("requirements-note").textContent = "Chưa lấy được tiến độ myBK, nên chưa thể hiển thị các khối cần xem tiếp.";
    return;
  }
  const groups = Array.isArray(data.groups) ? data.groups : [];
  const pending = groups.filter((group) => {
    if (group.type === "NGOAICTDT") return false;
    const credits = numeric(group.remaining);
    const courses = numeric(group.remaining_courses);
    return credits === null || credits > 0 || courses === null || courses > 0;
  });
  for (const group of pending) {
    const row = document.createElement("tr");
    const name = group.name || "Khối chưa có tên";
    addCell(row, name);
    const earned = numeric(group.earned), required = numeric(group.required);
    addCell(row, earned === null || required === null ? "Chưa rõ" : `${earned} / ${required} TC`);
    const remaining = numeric(group.remaining), remainingCourses = numeric(group.remaining_courses);
    addCell(row, remaining === null ? "Chưa rõ" : `${remaining} TC`);
    addCell(row, remainingCourses === null ? "Chưa rõ" : `${remainingCourses} môn`);
    body.appendChild(row);
  }
  if (!pending.length) {
    const row = document.createElement("tr"), cell = document.createElement("td");
    cell.colSpan = 4;
    cell.className = "table-empty";
    cell.textContent = "myBK chưa báo khối nào còn thiếu hoặc chưa rõ trong dữ liệu này.";
    row.appendChild(cell);
    body.appendChild(row);
  }
  $("requirements-note").textContent = "Danh sách này không xác nhận bạn đã đủ điều kiện tốt nghiệp.";
}
function renderSpecialConditions(data) {
  const body = $("special-condition-rows");
  body.replaceChildren();
  const items = Array.isArray(data.special_conditions) ? data.special_conditions : [];
  const labels = {reported_pass: "myBK báo đạt", not_reported_pass: "myBK chưa báo đạt", unknown: "Chưa rõ"};
  for (const item of items) {
    const row = document.createElement("tr");
    addCell(row, item.name || item.code || "Chưa có tên");
    addCell(row, item.group_name || "Chưa rõ");
    addCell(row, labels[item.source_status] || labels.unknown);
    body.appendChild(row);
  }
  if (!items.length) {
    const row = document.createElement("tr"), cell = document.createElement("td");
    cell.colSpan = 3;
    cell.className = "table-empty";
    cell.textContent = data.source_status?.progress === "success"
      ? "Chưa thấy các mục này trong dữ liệu myBK đã lấy." : "Chưa lấy được tiến độ myBK.";
    row.appendChild(cell);
    body.appendChild(row);
  }
}
async function loadPlanningReadiness() {
  const status = $("planning-readiness"), list = $("planning-blockers");
  try {
    const response = await fetch("/api/planning-readiness", {cache: "no-store"});
    if (!response.ok) throw new Error();
    const result = await response.json();
    const messages = {
      ready_for_experiment: "Sẵn sàng tạo bản nháp đầu tiên ✨",
      blocked: "Một số phần cần được đối chiếu thêm trước khi tạo phương án thử:",
      missing_sources: "Chưa lấy đủ tiến độ, điểm hoặc thời khóa biểu từ myBK để chuẩn bị phương án.",
      curriculum_missing: "Chưa xác định được mã chương trình từ myBK.",
      catalog_unavailable: "Chưa đọc được dữ liệu chương trình trên máy. Hãy kiểm tra cơ sở dữ liệu local.",
      data_needs_review: "Dữ liệu chương trình hoặc tiến độ cần được kiểm tra thêm trước khi giải."
    };
    status.textContent = messages[result.status] || messages.data_needs_review;
    $("experiment-form").hidden = result.status !== "ready_for_experiment";
    list.replaceChildren();
    const reasons = {group_rule_unresolved: "Chưa đối chiếu được quy tắc khối",
      group_input_unresolved: "Chưa đủ dữ liệu để tính khối", free_requirement_unresolved: "Chưa rõ yêu cầu tín chỉ tự chọn tự do",
      multiple_free_groups_require_review: "Có nhiều khối tự chọn tự do cần kiểm tra", progress_courses_without_group: "Có môn chưa xác định được khối",
      progress_group_values_need_review: "Số liệu tiến độ của khối cần kiểm tra", group_rule_unsupported: "Quy tắc khối chưa được hỗ trợ"};
    for (const blocker of result.blockers || []) {
      const item = document.createElement("li");
      item.textContent = `${reasons[blocker.code] || "Dữ liệu cần kiểm tra thêm"}${blocker.group_name ? `: ${blocker.group_name}` : ""}`;
      list.appendChild(item);
    }
    list.hidden = !list.childElementCount;
  } catch (_) {
    status.textContent = "Chưa kiểm tra được dữ liệu để chuẩn bị phương án. Hãy tải lại trang nhé.";
  }
}
function nextTerm(code) {
  let year = Number(code.slice(0, 4)), term = Number(code[4]);
  if (term === 3) { year += 1; term = 1; } else term += 1;
  return `${year}${term}`;
}
function prepareTerms() {
  const root = $("experiment-terms");
  root.replaceChildren();
  const current = sessionData?.semester;
  if (!/^\d{4}[123]$/.test(current || "")) {
    $("experiment-message").textContent = "Chưa xác định được kỳ hiện tại để tạo danh sách kỳ tiếp theo.";
    $("experiment-form").hidden = true;
    return;
  }
  let term = current, mainCount = 0;
  const target = Number($("main-term-count").value);
  while (mainCount < target) {
    term = nextTerm(term);
    const summer = term.endsWith("3");
    if (!summer) mainCount++;
    const row = document.createElement("div"); row.className = "experiment-term";
    const label = document.createElement("label");
    const enabled = document.createElement("input"); enabled.type = "checkbox"; enabled.checked = !summer;
    if (!summer) enabled.disabled = true;
    label.append(enabled, document.createTextNode(` ${summer ? "Kỳ hè" : "Kỳ chính"} ${term}`));
    const cap = document.createElement("input"); cap.type = "number"; cap.min = "0"; cap.max = "40"; cap.step = "1";
    cap.placeholder = "Tối đa TC"; cap.setAttribute("aria-label", `Tín chỉ tối đa kỳ ${term}`);
    cap.disabled = summer;
    enabled.addEventListener("change", () => { cap.disabled = !enabled.checked; });
    row.dataset.code = term; row.append(label, cap); root.appendChild(row);
  }
}
function prepareAssumptions(data) {
  const root = $("current-assumptions"); root.replaceChildren();
  const courses = Array.isArray(data.schedule) ? data.schedule : [];
  if (!courses.length) return;
  const heading = document.createElement("p");
  heading.textContent = "Với các môn trong thời khóa biểu hiện tại, bạn muốn giả định kết quả nào?";
  root.appendChild(heading);
  for (const course of courses) {
    if (!course.course_code) continue;
    const label = document.createElement("label"); label.className = "experiment-assumption";
    label.append(document.createTextNode(`${course.course_code} · ${course.source_course_name || "Môn đang học"} `));
    const select = document.createElement("select"); select.dataset.course = course.course_code;
    for (const [value, text] of [["pass", "Giả định đạt"], ["fail", "Giả định chưa đạt"]]) {
      const option = document.createElement("option"); option.value = value; option.textContent = text; select.appendChild(option);
    }
    label.appendChild(select); root.appendChild(label);
  }
}
async function prepareFreeAllocationOptions() {
  try {
    const response = await fetch("/api/free-allocation-options", {cache: "no-store"});
    if (!response.ok) return;
    const data = await response.json(), eligible = new Set(data.courses || []);
    for (const select of $("current-assumptions").querySelectorAll("select[data-course]")) {
      if (!eligible.has(select.dataset.course)) continue;
      const row = select.parentElement, allocation = document.createElement("select");
      allocation.dataset.freeCourse = select.dataset.course;
      allocation.setAttribute("aria-label", `Khối giả định cho ${select.dataset.course}`);
      for (const [value, text] of [["source", "Khối hiện tại"], ["free", "Tự chọn tự do"]]) {
        const option = document.createElement("option"); option.value = value; option.textContent = text; allocation.appendChild(option);
      }
      select.addEventListener("change", () => { allocation.disabled = select.value !== "pass"; if (allocation.disabled) allocation.value = "source"; });
      row.appendChild(allocation);
    }
  } catch (_) { /* Allocation options remain unavailable when source data cannot be checked. */ }
}
$("main-term-count").addEventListener("change", prepareTerms);
$("experiment-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const terms = [...$("experiment-terms").children].map((row) => {
    const enabled = row.querySelector('input[type="checkbox"]').checked;
    const value = row.querySelector('input[type="number"]').value;
    return {code: row.dataset.code, enabled, max_credits: enabled && value !== "" ? Number(value) : null};
  });
  const assumptions = Object.fromEntries([...$("current-assumptions").querySelectorAll("select[data-course]")].map((select) => [select.dataset.course, select.value]));
  const free_allocations = [...$("current-assumptions").querySelectorAll("select[data-free-course]")].filter(select => select.value === "free").map(select => select.dataset.freeCourse);
  const message = $("experiment-message"), resultRoot = $("experiment-result"), button = event.currentTarget.querySelector('button[type="submit"]');
  resultRoot.replaceChildren(); message.textContent = "Đang thử sắp xếp…"; button.disabled = true;
  try {
    const response = await fetch("/api/experimental-plan", {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify({terms, assumptions, free_allocations})});
    if (!response.ok) throw new Error();
    const result = await response.json();
    if (result.status === "experimental_solution") {
      message.textContent = "Bản nháp đầu tiên của bạn ✨";
      if (result.free_allocation?.courses?.length) {
        const allocation = result.free_allocation;
        message.textContent += ` Đã giả định tính ${allocation.applied_credits} TC từ môn đang học vào tự chọn tự do.`;
        if (allocation.excess_credits) message.textContent += ` ${allocation.excess_credits} TC vượt phần còn thiếu.`;
      }
      let last = result.terms.length - 1;
      while (last > 0 && !result.terms[last].courses.length && !result.terms[last].free_credits) last--;
      for (const term of result.terms.slice(0, last + 1)) {
        const section = document.createElement("section"), heading = document.createElement("h3"), list = document.createElement("ul");
        section.className = "plan-term";
        const termKind = term.code.endsWith("3") ? "Kỳ hè" : `Học kỳ ${term.code.slice(-1)}`;
        heading.append(document.createTextNode(termKind));
        const termCode = document.createElement("small"); termCode.textContent = term.code; heading.appendChild(termCode);
        for (const course of term.courses) {
          const item = document.createElement("li");
          const name = document.createElement("span"); name.className = "plan-course-name"; name.textContent = course.name || course.code;
          const meta = document.createElement("small"); meta.textContent = `${course.code} · ${course.credits} TC`;
          item.append(name, meta); list.appendChild(item);
        }
        if (term.free_credits) { const item = document.createElement("li"); item.textContent = `Tín chỉ tự chọn tự do: ${term.free_credits} TC`; list.appendChild(item); }
        if (!list.childElementCount) { const item = document.createElement("li"); item.textContent = "Không có môn được xếp"; list.appendChild(item); }
        section.append(heading, list); resultRoot.appendChild(section);
      }
    } else {
      const messages = {no_validated_solution: "Chưa tìm được phương án hợp lệ trong các kỳ và giới hạn tín chỉ đã chọn. Hãy thử điều chỉnh; Pods chưa xác định đủ mọi nguyên nhân.",
        relations_or_inputs_need_review: "Có quan hệ môn hoặc dữ liệu đầu vào cần được kiểm tra thêm trước khi giải.", input_blocked: "Một số khối cần được kiểm tra thêm trước khi giải.",
        missing_sources: "Chưa lấy đủ tiến độ, điểm và thời khóa biểu.", catalog_unavailable: "Chưa đọc được database chương trình trên máy.", data_needs_review: "Dữ liệu hoặc lựa chọn cần được kiểm tra thêm."};
      message.textContent = messages[result.status] || "Chưa thể tạo phương án thử lúc này.";
    }
  } catch (_) { message.textContent = "Chưa tạo được phương án thử. Hãy kiểm tra kết nối và thử lại nhé."; }
  finally { button.disabled = false; }
});
async function loadRoadmap() {
  try {
    const response = await fetch("/api/session", {cache: "no-store"});
    if (!response.ok) throw new Error();
    const result = await response.json();
    $("roadmap-loading").hidden = true;
    if (!result.connected) {
      $("roadmap-disconnected").hidden = false;
      return;
    }
    const data = result.data;
    sessionData = data;
    prepareTerms();
    prepareAssumptions(data);
    prepareFreeAllocationOptions();
    const name = data.catalog?.name || data.profile?.major || "Chương trình của bạn";
    $("roadmap-source").textContent = `${name} · Kỳ đang xem ${data.semester || "chưa xác định"}.`;
    renderRequirements(data);
    renderSpecialConditions(data);
    $("roadmap-connected").hidden = false;
    loadPlanningReadiness();
  } catch (_) {
    $("roadmap-loading").textContent = "Chưa kết nối được với Pods trên máy này. Hãy tải lại trang nhé.";
  }
}
loadRoadmap();
