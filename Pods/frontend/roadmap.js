"use strict";
// Trang Lộ trình: gọi lõi gợi ý BK_uni qua POST /api/core-plan (G2, 05/12).
const $ = (id) => document.getElementById(id);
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

function el(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}
function semesterLabel(code) {
  const yy = Number(code.slice(0, 2)), t = code[2];
  const year = `${2000 + yy}–${2001 + yy}`;
  return t === "3" ? `Hè ${year}` : `HK${t} ${year}`;
}

// Kịch bản what-if: cùng tên trường với SolvePlanDto của BK_uni.
const scenario = {in_progress_results: {}, summer_opt_in: [], skip_semesters: [], graduate_by: null,
  max_credits: null, locked: [], not_offered: [], free_choices: []};
let names = {}, horizon = [], inProgress = [], previousPlan = null, lastGraduation = null, remaining = [];
let source = null, marked = [];
// Phương án đang xem (góp ý dùng thử 06/12: phải biết đang ở phương án nào, đã sửa chưa).
let currentPlan = null;  // {id, name, scenario: JSON đã gửi khi lưu/mở}

function toggle(list, value) {
  const i = list.indexOf(value);
  if (i >= 0) list.splice(i, 1); else list.push(value);
}
function sameItem(a, b) { return a.course_code === b.course_code && a.semester_code === b.semester_code; }
function toggleItem(list, item) {
  const i = list.findIndex((x) => sameItem(x, item));
  if (i >= 0) list.splice(i, 1); else list.push(item);
}

function chip(label, active, onClick) {
  const button = el("button", "chip" + (active ? " active" : ""), label);
  button.type = "button";
  button.setAttribute("aria-pressed", String(active));
  button.addEventListener("click", onClick);
  return button;
}
function drawScenario() {
  const results = $("result-options");
  results.replaceChildren();
  if (inProgress.length) {
    results.appendChild(el("h3", "", "Môn đang học: giả định kết quả"));
    const box = el("div", "outcome-list");
    for (const code of inProgress) {
      const fail = scenario.in_progress_results[code] === "fail";
      const line = el("div", "outcome-row");
      const label = el("span", "outcome-name");
      label.append(el("strong", "", code), document.createTextNode(names[code] ? ` ${names[code]}` : ""));
      const group = el("div", "segmented");
      group.setAttribute("role", "group");
      group.setAttribute("aria-label", `Giả định kết quả môn ${code}`);
      const pick = (isFail) => () => {
        if (isFail) scenario.in_progress_results[code] = "fail"; else delete scenario.in_progress_results[code];
        drawScenario();
      };
      group.append(chip("Đậu", !fail, pick(false)), chip("Rớt", fail, pick(true)));
      line.append(label, group);
      box.appendChild(line);
    }
    results.appendChild(box);
  }
  const summers = horizon.filter((s) => s.endsWith("3")).slice(0, 4);
  $("summer-options").replaceChildren(...summers.map((s) => chip(semesterLabel(s), scenario.summer_opt_in.includes(s),
    () => { toggle(scenario.summer_opt_in, s); drawScenario(); })));
  const mains = horizon.filter((s) => !s.endsWith("3")).slice(0, 6);
  $("skip-options").replaceChildren(...mains.map((s) => chip(semesterLabel(s), scenario.skip_semesters.includes(s),
    () => { toggle(scenario.skip_semesters, s); drawScenario(); })));
  const select = $("graduate-by");
  const current = scenario.graduate_by || "";
  select.replaceChildren(el("option", "", "Không đặt"));
  select.firstChild.value = "";
  for (const s of horizon.filter((x) => !x.endsWith("3"))) {
    const option = el("option", "", semesterLabel(s));
    option.value = s;
    select.appendChild(option);
  }
  select.value = current;
  const pins = $("pin-list");
  pins.replaceChildren();
  const items = [...scenario.locked.map((x) => ["locked", x]), ...scenario.not_offered.map((x) => ["not_offered", x]),
    ...scenario.free_choices.map((x) => ["free_choices", x])];
  const verbs = {locked: "ghim", not_offered: "không mở", free_choices: "tự chọn tự do"};
  if (items.length) {
    pins.appendChild(el("h3", "", "Môn đã ghim / kỳ không mở / tự chọn tự do"));
    const row = el("div", "chip-row");
    for (const [kind, item] of items) {
      const label = `${item.course_code} ${verbs[kind]} ${semesterLabel(item.semester_code)} ✕`;
      row.appendChild(chip(label, true, () => { toggleItem(scenario[kind], item); drawScenario(); }));
    }
    pins.appendChild(row);
  }
}
$("graduate-by").addEventListener("change", (event) => { scenario.graduate_by = event.target.value || null; });
$("max-credits").addEventListener("change", (event) => {
  const value = Number(event.target.value);
  scenario.max_credits = event.target.value && Number.isInteger(value) ? value : null;
});

// Cách gỡ khi vô nghiệm: lõi trả `infeasible_fixes` (pipeline/planner/cli.py), áp thẳng vào kịch bản.
function applyFix(fix) {
  const byCourse = (list) => list.filter((x) => !(x.course_code === fix.course && x.semester_code === fix.semester));
  switch (fix.kind) {
    case "unpin": scenario.locked = byCourse(scenario.locked); scenario.free_choices = byCourse(scenario.free_choices); break;
    case "remove_not_offered": scenario.not_offered = byCourse(scenario.not_offered); break;
    case "unskip": scenario.skip_semesters = scenario.skip_semesters.filter((s) => s !== fix.semester); break;
    case "assume_pass": case "remove_assumed_fail": delete scenario.in_progress_results[fix.course]; break;
    case "enable_summer": if (!scenario.summer_opt_in.includes(fix.semester)) scenario.summer_opt_in.push(fix.semester); break;
    case "remove_graduate_by": scenario.graduate_by = null; break;
    case "remove_max_credits": scenario.max_credits = null; $("max-credits").value = ""; break;
    default: return false;
  }
  drawScenario();
  runPlan();
  return true;
}

function list(title, items, className) {
  const box = el("div", className || "plan-notes");
  box.appendChild(el("h3", "", title));
  const ul = el("ul");
  for (const item of items) ul.appendChild(el("li", "", item));
  box.appendChild(ul);
  return box;
}
// Ô FREE_k: lõi chừa chỗ cho môn tự chọn tự do; sinh viên chọn môn bất kỳ trong danh mục toàn trường.
function freeSlotRow(course, semester) {
  const row = el("tr", "free-slot");
  const cell = el("td");
  cell.appendChild(el("span", "muted", "Môn tự chọn tự do (bạn chọn môn bất kỳ của trường)"));
  row.append(el("td", "", "Tự chọn"), cell, el("td", "", String(course.credits)), el("td", "", course.block || "Tự chọn tự do"));
  const actions = el("td", "plan-actions");
  const open = el("button", "text-action", "Chọn môn");
  open.type = "button";
  open.addEventListener("click", () => {
    open.hidden = true;
    const input = el("input", "mini-input free-search");
    input.type = "search";
    input.placeholder = "Mã hoặc tên môn, vd quản trị";
    input.setAttribute("aria-label", "Tìm môn tự chọn tự do");
    const hits = el("div", "free-hits");
    let timer = null;
    input.addEventListener("input", () => {
      clearTimeout(timer);
      timer = setTimeout(async () => {
        const q = input.value.trim();
        hits.replaceChildren();
        if (q.length < 2) return;
        try {
          const {courses} = await (await fetch(`/api/course-search?q=${encodeURIComponent(q)}`)).json();
          if (!courses.length) hits.appendChild(el("p", "table-footnote", "Không có môn khớp."));
          for (const c of courses) {
            const b = el("button", "text-action free-hit", `${c.code} ${c.name} (${c.credits} TC)`);
            b.type = "button";
            b.addEventListener("click", () => {
              names[c.code] = c.name;
              scenario.free_choices = scenario.free_choices.filter((x) => x.course_code !== c.code);
              scenario.free_choices.push({course_code: c.code, semester_code: semester});
              drawScenario(); runPlan();
            });
            hits.appendChild(b);
          }
        } catch (_) { hits.appendChild(el("p", "table-footnote", "Chưa tìm được, thử lại nhé.")); }
      }, 250);
    });
    cell.append(input, hits);
    input.focus();
  });
  actions.appendChild(open);
  row.appendChild(actions);
  return row;
}
function courseRow(course, semester) {
  if (course.code.startsWith("FREE_")) return freeSlotRow(course, semester);
  const row = el("tr");
  const code = el("td", "", course.code + (course.locked ? " 📌" : ""));
  row.append(code, el("td", "", names[course.code] || ""), el("td", "", String(course.credits)), el("td", "", course.block || (course.reason === "required" ? "Bắt buộc" : "")));
  const actions = el("td", "plan-actions");
  const item = {course_code: course.code, semester_code: semester};
  const pinned = scenario.locked.some((x) => sameItem(x, item));
  const pin = el("button", "text-action", pinned ? "Bỏ ghim" : "Ghim");
  pin.type = "button";
  pin.title = "Giữ môn này ở kỳ này khi tính lại";
  pin.addEventListener("click", () => { toggleItem(scenario.locked, item); drawScenario(); runPlan(); });
  const closed = el("button", "text-action", "Kỳ này không mở");
  closed.type = "button";
  closed.title = "Thử nếu trường không mở môn này ở kỳ này";
  closed.addEventListener("click", () => {
    scenario.locked = scenario.locked.filter((x) => !sameItem(x, item));
    toggleItem(scenario.not_offered, item); drawScenario(); runPlan();
  });
  if (!course.locked || pinned) actions.append(pin, closed);
  row.appendChild(actions);
  return row;
}
function renderResult(body) {
  const out = $("plan-result");
  out.replaceChildren();
  const r = body.result;
  const ok = r.status === "OPTIMAL" || r.status === "FEASIBLE";
  if (!ok) {
    const box = el("div", "plan-problem");
    const titles = {UNSAT: "Không có lộ trình nào thỏa kịch bản này.", INFEASIBLE: "Không có lộ trình nào thỏa kịch bản này.",
      INPUT_ERROR: "Dữ liệu kịch bản chưa hợp lệ.", UNKNOWN: "Chưa tìm được lộ trình trong thời gian cho phép."};
    box.appendChild(el("h3", "", titles[r.status] || `Lõi trả trạng thái ${r.status}.`));
    if (r.infeasible_reason) box.appendChild(el("p", "", r.infeasible_reason));
    if (r.error) box.appendChild(el("p", "", r.error));
    const fixes = r.infeasible_fixes || [];
    if (fixes.length) {
      box.appendChild(el("p", "", "Thử một trong các cách sau:"));
      const row = el("div", "chip-row");
      for (const fix of fixes) row.appendChild(chip(fix.label, false, () => applyFix(fix)));
      box.appendChild(row);
    }
    out.appendChild(box);
    return;
  }
  const grad = r.graduation_semester;
  const notes = [];
  const late = grad ? scenario.summer_opt_in.filter((s) => s > grad) : [];
  if (late.length) notes.push(`${late.map(semesterLabel).join(", ")} nằm sau kỳ dự kiến xong chương trình (${semesterLabel(grad)}) nên không có môn để xếp vào.`);
  if (previousPlan && !(r.diff_vs_previous || []).length && lastGraduation === grad) notes.push("Đã tính lại: lộ trình không đổi so với bản trước.");
  if (notes.length) out.appendChild(list("Kết quả lần tính này", notes, "plan-notes diff"));
  let headline = grad ? `Dự kiến xong chương trình: ${semesterLabel(grad)}` : "Chưa xác định kỳ tốt nghiệp";
  if (lastGraduation && grad && lastGraduation !== grad) headline += ` (bản trước: ${semesterLabel(lastGraduation)})`;
  out.appendChild(el("h3", "plan-headline", headline));
  if ((r.diff_vs_previous || []).length) out.appendChild(list("Thay đổi so với bản trước", r.diff_vs_previous, "plan-notes diff"));
  for (const semester of r.semesters) {
    if (!semester.courses.length) continue;
    const card = el("section", "plan-semester");
    card.appendChild(el("h3", "", `${semesterLabel(semester.semester_code)} · ${semester.credits} TC`));
    const table = el("table", "data-table");
    const head = el("tr");
    for (const h of ["Mã", "Môn", "TC", "Khối", ""]) head.appendChild(el("th", "", h));
    const thead = el("thead"); thead.appendChild(head);
    const tbody = el("tbody");
    for (const course of semester.courses) tbody.appendChild(courseRow(course, semester.semester_code));
    table.append(thead, tbody);
    const wrap = el("div", "data-table-wrap"); wrap.appendChild(table);
    card.appendChild(wrap);
    out.appendChild(card);
  }
  if ((r.violations || []).length) out.appendChild(list("Lõi tự kiểm thấy vi phạm (báo nhóm phát triển)", r.violations.map((v) => typeof v === "string" ? v : JSON.stringify(v)), "plan-problem"));
  if ((r.warnings || []).length) out.appendChild(list("Cần lưu ý", r.warnings));
  const details = el("details", "plan-notes");
  details.appendChild(el("summary", "", "Pods đã giả định gì?"));
  const ul = el("ul");
  for (const a of r.assumptions || []) ul.appendChild(el("li", "", a));
  details.appendChild(ul);
  out.appendChild(details);
  if ((body.unknown_codes || []).length) out.appendChild(el("p", "table-footnote", `Bỏ qua mã chưa có trong danh mục: ${body.unknown_codes.join(", ")}.`));
  // Bản này thành "bản trước" của lần tính sau: lõi giữ ổn định và liệt kê thay đổi (S3, diff_vs_previous).
  previousPlan = {};
  for (const s of r.semesters) for (const c of s.courses) previousPlan[c.code] = s.semester_code;
  lastGraduation = grad;
}

let running = false, lastScenario = null, lastResult = null;
async function runPlan() {
  if (running) return;
  running = true;
  $("run-plan").disabled = true;
  $("plan-message").textContent = "Lõi đang tính, có thể mất tới 20 giây…";
  const body = {};
  for (const [key, value] of Object.entries(scenario)) {
    if (value === null || (Array.isArray(value) && !value.length)) continue;
    body[key] = value;
  }
  const sent = JSON.parse(JSON.stringify(body));
  if (previousPlan) body.previous_plan = previousPlan;
  try {
    const response = await fetch("/api/core-plan", {method: "POST", headers: {"content-type": "application/json"}, body: JSON.stringify(body)});
    const result = await response.json();
    if (response.status === 401) { showDisconnected(); return; }
    if (!response.ok) throw new Error(result.detail || "Chưa tính được lộ trình.");
    if (result.status === "curriculum_missing") throw new Error("Chưa xác định được chương trình đào tạo của bạn.");
    names = result.names || {};
    horizon = result.horizon || [];
    inProgress = result.in_progress || [];
    $("roadmap-source").textContent = `${result.curriculum_code} · kỳ hiện tại ${semesterLabel(result.current_semester)} · tính trong ${Math.round((result.result.solve_ms || 0) / 100) / 10} giây.`;
    drawScenario();
    renderResult(result);
    const ok = ["OPTIMAL", "FEASIBLE"].includes(result.result.status);
    lastScenario = sent;
    showCurrentPlan();
    lastResult = ok ? {status: result.result.status, graduation_semester: result.result.graduation_semester,
      semesters: result.result.semesters, warnings: result.result.warnings} : null;
    $("plan-save").hidden = !(ok && podsAccount.state.logged_in);
    $("save-message").textContent = "";
    $("plan-message").textContent = "";
  } catch (error) {
    $("plan-message").textContent = error.message || "Chưa tính được lộ trình. Thử lại sau nhé.";
  } finally {
    running = false;
    $("run-plan").disabled = false;
  }
}
$("run-plan").addEventListener("click", runPlan);

// Điểm xuất phát cho phiên dán/PDF: đánh dấu môn đang học, đổi kỳ hiện tại.
function drawRemaining() {
  const query = $("remaining-search").value.trim().toLowerCase();
  const box = $("remaining-list");
  box.replaceChildren();
  const picked = new Set(marked);
  const shown = remaining.filter((c) => !query || c.code.toLowerCase().includes(query) || c.name.toLowerCase().includes(query));
  for (const course of shown) {
    const label = el("label", "remaining-item");
    const input = el("input");
    input.type = "checkbox";
    input.value = course.code;
    input.checked = picked.has(course.code);
    input.addEventListener("change", () => { toggle(marked, course.code); });
    const when = course.recommended_year ? ` · gợi ý năm ${course.recommended_year} kỳ ${course.recommended_term}` : "";
    label.append(input, el("span", "", `${course.code} ${course.name} (${course.credits} TC${when})`));
    box.appendChild(label);
  }
  if (!shown.length) box.appendChild(el("p", "table-footnote", "Không có môn khớp."));
}
$("remaining-search").addEventListener("input", drawRemaining);
$("save-start").addEventListener("click", async () => {
  const semester = $("current-semester").value.trim();
  if (semester && !/^[0-9]{2}[123]$/.test(semester)) { $("start-message").textContent = "Kỳ hiện tại có dạng 3 số, vd 261."; return; }
  $("save-start").disabled = true;
  try {
    const response = await fetch("/api/core-student", {method: "PUT", headers: {"content-type": "application/json"},
      body: JSON.stringify({in_progress: marked, current_semester: semester || null})});
    const result = await response.json();
    if (!response.ok) throw new Error(result.detail || "Chưa lưu được.");
    inProgress = result.in_progress;
    marked = [...result.in_progress];
    scenario.in_progress_results = {};
    previousPlan = null; lastGraduation = null;
    $("start-message").textContent = result.skipped.length ? `Bỏ qua ${result.skipped.join(", ")} (đã đạt hoặc chưa có trong danh mục).` : "Đã lưu.";
    runPlan();
  } catch (error) {
    $("start-message").textContent = error.message;
  } finally {
    $("save-start").disabled = false;
  }
});

function showDisconnected() {
  $("roadmap-loading").hidden = true;
  $("roadmap-connected").hidden = true;
  $("roadmap-disconnected").hidden = false;
}
async function loadRoadmap() {
  try {
    const response = await fetch("/api/core-student", {cache: "no-store"});
    if (response.status === 401) { showDisconnected(); return; }
    if (!response.ok) throw new Error();
    const student = await response.json();
    source = student.source;
    inProgress = student.in_progress || [];
    remaining = student.remaining || [];
    marked = [...inProgress];
    $("roadmap-loading").hidden = true;
    $("roadmap-connected").hidden = false;
    if (source === "import") {
      $("start-point").hidden = false;
      $("current-semester").value = student.current_semester || "";
      drawRemaining();
    }
    runPlan();
  } catch (_) {
    $("roadmap-loading").textContent = "Chưa kết nối được với máy chủ Pods. Hãy tải lại trang nhé.";
  }
}
// Phương án đã lưu theo tài khoản Google (G3).
const SCENARIO_KEYS = Object.keys(scenario);
function scenarioKey(value) {
  const clean = {};
  for (const key of SCENARIO_KEYS) {
    const v = (value || {})[key];
    if (v === null || v === undefined || (Array.isArray(v) && !v.length) || (typeof v === "object" && !Array.isArray(v) && !Object.keys(v).length)) continue;
    clean[key] = v;
  }
  return JSON.stringify(clean);
}
function showCurrentPlan() {
  const box = $("current-plan");
  if (!currentPlan) { box.hidden = true; return; }
  const edited = lastScenario && scenarioKey(lastScenario) !== currentPlan.key;
  box.hidden = false;
  box.textContent = `Đang xem phương án "${currentPlan.name}"` + (edited ? " · đã chỉnh, chưa lưu" : "");
  box.classList.toggle("edited", Boolean(edited));
  for (const node of document.querySelectorAll("#saved-plans .chip[data-plan]")) {
    const active = node.dataset.plan === currentPlan.id;
    node.classList.toggle("active", active);
    node.setAttribute("aria-pressed", String(active));
  }
}
async function loadPlans() {
  const box = $("saved-plans");
  if (!podsAccount.state.logged_in) { box.hidden = true; return; }
  try {
    const {plans} = await (await fetch("/api/plans", {cache: "no-store"})).json();
    box.replaceChildren();
    box.hidden = false;
    box.appendChild(el("h3", "", plans.length ? "Phương án đã lưu" : "Chưa lưu phương án nào. Tính xong bấm \"Lưu phương án\" ở dưới."));
    const row = el("div", "chip-row");
    for (const plan of plans) {
      const open = chip(plan.name, currentPlan && currentPlan.id === plan.id, () => openPlan(plan.id));
      open.dataset.plan = plan.id;
      row.appendChild(open);
      const remove = el("button", "text-action", "✕");
      remove.type = "button";
      remove.setAttribute("aria-label", `Xóa phương án ${plan.name}`);
      remove.addEventListener("click", async () => {
        if (!confirm(`Xóa phương án "${plan.name}"?`)) return;
        await podsAccount.post(`/api/plans/${plan.id}`, "DELETE").catch((e) => alert(e.message));
        if (currentPlan && currentPlan.id === plan.id) { currentPlan = null; showCurrentPlan(); }
        loadPlans();
      });
      row.appendChild(remove);
    }
    box.appendChild(row);
  } catch (_) { box.hidden = true; }
}
async function openPlan(id) {
  try {
    const plan = await (await fetch(`/api/plans/${id}`, {cache: "no-store"})).json();
    for (const key of SCENARIO_KEYS) {
      const value = plan.scenario[key];
      scenario[key] = value === undefined ? (Array.isArray(scenario[key]) ? [] : key === "in_progress_results" ? {} : null)
        : JSON.parse(JSON.stringify(value));
    }
    $("max-credits").value = scenario.max_credits || "";
    currentPlan = {id, name: plan.name, key: scenarioKey(scenario)};
    showCurrentPlan();
    $("plan-message").textContent = `Đã mở "${plan.name}", đang tính lại với dữ liệu hiện tại…`;
    drawScenario();
    runPlan();
  } catch (_) { $("plan-message").textContent = "Chưa mở được phương án này."; }
}
$("save-plan").addEventListener("click", async () => {
  const name = $("plan-name").value.trim();
  if (!name) { $("save-message").textContent = "Đặt tên phương án trước nhé."; return; }
  if (!lastResult) return;
  try {
    const saved = await podsAccount.post("/api/plans", "POST", {name, scenario: lastScenario, result: lastResult});
    currentPlan = {id: saved && saved.id, name, key: scenarioKey(lastScenario)};
    $("save-message").textContent = `✓ Đã lưu phương án "${name}".`;
    $("save-message").classList.add("saved-ok");
    setTimeout(() => $("save-message").classList.remove("saved-ok"), 2500);
    $("plan-name").value = "";
    await loadPlans();
    showCurrentPlan();
  } catch (error) { $("save-message").textContent = error.message; }
});
podsAccount.ready.then(loadPlans);
loadRoadmap();
