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
  max_credits: null, locked: [], not_offered: [], free_choices: [], semester_targets: {}, assumed_fail: [],
  offered: [], preferences: {wanted_courses: []}, frozen_semesters: []};
let names = {}, horizon = [], inProgress = [], previousPlan = null, lastGraduation = null, remaining = [];
let source = null, marked = [];
// 07/12: môn đang học chọn được bất kỳ môn toàn trường (như BK_uni) và chọn khối tính vào trong CTĐT của mình.
let blocks = [], markedBlocks = {}, knownCourses = {}, searchHits = [], searchTimer = null;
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
// ===== Trang Gợi ý BK_uni chép sang (07/12, theo người dùng) =====================================
// Như SemesterBoard + index.tsx của BK_uni: mọi thao tác chỉ sửa kịch bản; **bấm "Giải lại" mới gọi lõi**.
// Thẻ đã chuyển mà chưa giải có chấm ●; danh sách "Thay đổi chưa giải" bỏ được từng mục.
const PRIORITY_LABEL = {S1: "Ra trường sớm nhất", S8: "Mỗi kỳ chính 15–18 TC (chỉ dàn môn cần học, không thêm môn)", S2: "Không học dư môn tự chọn"};
const HIDDEN_ORDER = ["S6", "S4", "OH", "S3"];
const PREFERENCE_LABEL = {S1: "Học xong sớm nhất", S6: "Giữ khuyến nghị học trước", S4: "Môn bạn muốn học",
  S9: "Kỳ hè ưu tiên môn đại cương, cơ sở ngành", S7: "Kỳ hè có học thì 6–9 TC", S2: "Không học thừa tín chỉ",
  SM: "Không vượt mức tối đa của trường (25 TC, hè 12 TC)", S11: "Kỳ chính đủ 11 TC (không học thừa để đủ)", S8: "Kỳ chính 15–18 TC (không thêm môn để đủ)", S5: "Các kỳ đều tải",
  S3: "Ít đổi so với lộ trình trước", S10: "Ưu tiên kỳ chính hơn kỳ hè", S12: "Đúng kỳ theo kế hoạch giảng dạy"};
const REQUEST_KIND = {pin: "Ghim", target: "Số TC muốn", skip: "Nghỉ kỳ", frozen: "Khóa kỳ", wanted: "Môn muốn học",
  graduate_by: "Hạn tốt nghiệp", not_offered: "Môn không mở", assumed_fail: "Thử rớt", offered: "Báo có mở"};
const REQUEST_STATUS = {met: "Đáp ứng", warning: "Giữ, nhưng trái luật", partial: "Một phần", unmet: "Chưa đáp ứng"};
let priorities = Object.keys(PRIORITY_LABEL).map((id) => ({id, on: true}));
let lastBody = null, solvedKey = null, solvedResult = null, prevSolvedResult = null, changeLog = [];
const order = (code) => Number(code.slice(0, 2)) * 2 + (code[2] === "3" ? 1.5 : Number(code[2]) - 1);
const isSummerCode = (code) => code.endsWith("3");

function syncPreferences() {
  scenario.preferences = {wanted_courses: scenario.preferences.wanted_courses || [],
    order: [...priorities.filter((p) => p.on).map((p) => p.id), ...HIDDEN_ORDER],
    disabled: priorities.filter((p) => !p.on && (p.id === "S2" || p.id === "S8")).map((p) => p.id)};
}
// Ghi lại một thay đổi: vẽ lại bảng ngay (vị trí mới), chưa giải.
function changed(message) {
  syncPreferences();
  changeLog.push(message);
  drawScenario();
  if (lastBody) drawBoard(lastBody);
  updatePending();
  saveSettingsSoon();
}
const itemKey = (x) => `${x.course_code}@${x.semester_code}`;
function scenarioChanges() {
  if (!solvedKey) return [];
  const before = JSON.parse(solvedKey), now = JSON.parse(scenarioKey(scenario)), out = [];
  const lists = {locked: "Ghim", not_offered: "Không mở", free_choices: "Chọn môn", assumed_fail: "Thử rớt", offered: "Báo có mở"};
  for (const [key, label] of Object.entries(lists)) {
    const a = new Set((before[key] || []).map(itemKey)), b = new Set((now[key] || []).map(itemKey));
    for (const k of b) if (!a.has(k)) out.push({label: `${label} ${k.replace("@", " ở ")}`, undo: () => { scenario[key] = scenario[key].filter((x) => itemKey(x) !== k); }});
    for (const k of a) if (!b.has(k)) out.push({label: `Bỏ ${label.toLowerCase()} ${k.replace("@", " ở ")}`, undo: () => { const [c, s] = k.split("@"); scenario[key].push({course_code: c, semester_code: s}); }});
  }
  for (const [key, label] of [["summer_opt_in", "Học hè"], ["skip_semesters", "Nghỉ kỳ"]]) {
    const a = new Set(before[key] || []), b = new Set(now[key] || []);
    for (const s of b) if (!a.has(s)) out.push({label: `${label} ${s}`, undo: () => { scenario[key] = scenario[key].filter((x) => x !== s); }});
    for (const s of a) if (!b.has(s)) out.push({label: `Bỏ ${label.toLowerCase()} ${s}`, undo: () => { scenario[key].push(s); }});
  }
  const ta = before.semester_targets || {}, tb = now.semester_targets || {};
  for (const s of new Set([...Object.keys(ta), ...Object.keys(tb)])) {
    if (ta[s] !== tb[s]) out.push({label: tb[s] ? `Muốn ${tb[s]} TC ở ${s}` : `Bỏ số TC muốn ở ${s}`, undo: () => { if (ta[s]) scenario.semester_targets[s] = ta[s]; else delete scenario.semester_targets[s]; }});
  }
  const ra = before.in_progress_results || {}, rb = now.in_progress_results || {};
  for (const c of new Set([...Object.keys(ra), ...Object.keys(rb)])) {
    if (ra[c] !== rb[c]) out.push({label: `${c}: ${rb[c] === "fail" ? "rớt" : "đậu"}`, undo: () => { if (ra[c]) scenario.in_progress_results[c] = ra[c]; else delete scenario.in_progress_results[c]; }});
  }
  for (const key of ["graduate_by", "max_credits"]) {
    if ((before[key] ?? null) !== (now[key] ?? null)) out.push({label: key === "graduate_by" ? `Học xong trước: ${now[key] || "không đặt"}` : `Trần TC mọi kỳ chính: ${now[key] || "mặc định"}`,
      undo: () => { scenario[key] = before[key] ?? null; }});
  }
  if (JSON.stringify(before.preferences || {}) !== JSON.stringify(now.preferences || {})) out.push({label: "Đổi ưu tiên / môn muốn học", undo: () => {
    scenario.preferences = before.preferences || {wanted_courses: []};
    const seen = (scenario.preferences.order || Object.keys(PRIORITY_LABEL)).filter((id) => PRIORITY_LABEL[id]);
    priorities = [...seen, ...Object.keys(PRIORITY_LABEL).filter((id) => !seen.includes(id))].map((id) => ({id, on: seen.includes(id)}));
  }});
  return out;
}
function updatePending() {
  const changes = scenarioChanges();
  $("pending-button").hidden = !changes.length;
  $("pending-button").textContent = `Thay đổi chưa giải (${changes.length})`;
  $("run-plan").classList.toggle("needs-run", changes.length > 0);
  $("last-change").textContent = changes.length && changeLog.length ? `Gần nhất: ${changeLog[changeLog.length - 1]}` : "";
  const box = $("pending-list");
  box.replaceChildren();
  if (!changes.length) box.appendChild(el("p", "table-footnote", "Chưa sửa gì sau lần giải gần nhất."));
  for (const c of changes) {
    const row = el("div", "remaining-item");
    const undo = el("button", "text-action", "Bỏ");
    undo.type = "button";
    undo.addEventListener("click", () => { c.undo(); changed(`Bỏ: ${c.label}`); });
    row.append(el("span", "remaining-pick", c.label), undo);
    box.appendChild(row);
  }
}
$("pending-button").addEventListener("click", () => { updatePending(); $("pending-dialog").showModal(); });
$("pending-clear").addEventListener("click", () => {
  if (!solvedKey) return;
  const before = JSON.parse(solvedKey);
  for (const key of SCENARIO_KEYS) scenario[key] = before[key] !== undefined ? JSON.parse(JSON.stringify(before[key])) : emptyValue(key);
  $("pending-dialog").close();
  changed("Bỏ mọi thay đổi chưa giải");
});
function emptyValue(key) {
  const special = {in_progress_results: {}, semester_targets: {}, preferences: {wanted_courses: []}};
  if (key in special) return JSON.parse(JSON.stringify(special[key]));
  return Array.isArray(scenario[key]) ? [] : null;
}

// --- Ngăn "Mục tiêu & ưu tiên": hạn tốt nghiệp, 3 ưu tiên sắp được, môn muốn học, TC tối đa, yêu cầu đang áp dụng.
function drawScenario() {
  const pbox = $("result-options");
  pbox.replaceChildren(el("h3", "", "Ưu tiên (mục trên quan trọng hơn)"));
  priorities.forEach((p, i) => {
    const row = el("div", "priority-row");
    const on = el("input");
    on.type = "checkbox"; on.checked = p.on;
    on.setAttribute("aria-label", `Bật ${PRIORITY_LABEL[p.id]}`);
    on.addEventListener("change", () => { p.on = on.checked; changed(`${on.checked ? "Bật" : "Tắt"} ưu tiên: ${PRIORITY_LABEL[p.id]}`); });
    const up = el("button", "text-action", "↑"); up.type = "button"; up.disabled = i === 0;
    up.setAttribute("aria-label", `Đưa ${PRIORITY_LABEL[p.id]} lên`);
    up.addEventListener("click", () => { priorities.splice(i - 1, 0, priorities.splice(i, 1)[0]); changed(`Đưa lên: ${PRIORITY_LABEL[p.id]}`); });
    row.append(on, el("span", "", `${i + 1}. ${PRIORITY_LABEL[p.id]}`), up);
    pbox.appendChild(row);
  });
  const wbox = $("wanted-options");
  wbox.replaceChildren();
  for (const code of scenario.preferences.wanted_courses || []) {
    wbox.appendChild(chip(`${code} ${names[code] || ""} ✕`, true, () => {
      scenario.preferences.wanted_courses = scenario.preferences.wanted_courses.filter((c) => c !== code);
      changed(`Bỏ môn muốn học ${code}`);
    }));
  }
  const select = $("graduate-by");
  select.replaceChildren(new Option("Không đặt", ""), ...horizon.filter((x) => !isSummerCode(x)).map((s) => new Option(semesterLabel(s), s)));
  select.value = scenario.graduate_by || "";
  $("max-credits").value = scenario.max_credits || "";
  const pins = $("pin-list");
  pins.replaceChildren();
  const items = [...scenario.locked.map((x) => ["locked", x]), ...scenario.free_choices.map((x) => ["free_choices", x]),
    ...scenario.not_offered.map((x) => ["not_offered", x]), ...scenario.assumed_fail.map((x) => ["assumed_fail", x]),
    ...scenario.offered.map((x) => ["offered", x])];
  const verbs = {locked: "ghim", free_choices: "ghim", not_offered: "không mở", assumed_fail: "thử rớt", offered: "báo có mở"};
  if (items.length) {
    pins.appendChild(el("h3", "", "Yêu cầu đang áp dụng"));
    const row = el("div", "chip-row");
    for (const [kind, item] of items) {
      row.appendChild(chip(`${item.course_code} ${verbs[kind]} ${semesterLabel(item.semester_code)} ✕`, true, () => {
        scenario[kind] = scenario[kind].filter((x) => !sameItem(x, item)); changed(`Bỏ ${verbs[kind]} ${item.course_code}`);
      }));
    }
    pins.appendChild(row);
  }
}
$("graduate-by").addEventListener("change", (event) => { scenario.graduate_by = event.target.value || null; changed(`Học xong trước: ${event.target.value || "không đặt"}`); });
$("max-credits").addEventListener("change", (event) => {
  const value = Number(event.target.value);
  scenario.max_credits = event.target.value && Number.isInteger(value) ? value : null;
  changed(`Trần TC mọi kỳ chính: ${scenario.max_credits || "mặc định"}`);
});
let wantedTimer = null;
$("wanted-search").addEventListener("input", () => {
  clearTimeout(wantedTimer);
  const q = $("wanted-search").value.trim();
  const box = $("wanted-hits");
  if (q.length < 2) { box.replaceChildren(); return; }
  wantedTimer = setTimeout(async () => {
    try {
      const {courses} = await (await fetch(`/api/course-search?q=${encodeURIComponent(q)}`, {cache: "no-store"})).json();
      box.replaceChildren(...courses.slice(0, 8).map((c) => {
        const b = el("button", "text-action free-hit", `${c.code} ${c.name}`);
        b.type = "button";
        b.addEventListener("click", () => {
          names[c.code] = c.name;
          if (!scenario.preferences.wanted_courses.includes(c.code)) scenario.preferences.wanted_courses.push(c.code);
          $("wanted-search").value = ""; box.replaceChildren();
          changed(`Muốn học ${c.code}`);
        });
        return b;
      }));
    } catch (_) { /* bỏ qua */ }
  }, 250);
});

// Cách gỡ khi vô nghiệm: lõi trả `infeasible_fixes` (pipeline/planner/cli.py), áp thẳng vào kịch bản rồi giải lại.
function applyFix(fix) {
  const byCourse = (list) => list.filter((x) => !(x.course_code === fix.course && x.semester_code === fix.semester));
  switch (fix.kind) {
    case "unpin": scenario.locked = byCourse(scenario.locked); scenario.free_choices = byCourse(scenario.free_choices); break;
    case "remove_not_offered": scenario.not_offered = byCourse(scenario.not_offered); break;
    case "unskip": scenario.skip_semesters = scenario.skip_semesters.filter((s) => s !== fix.semester); break;
    case "assume_pass": delete scenario.in_progress_results[fix.course]; break;
    case "remove_assumed_fail": scenario.assumed_fail = scenario.assumed_fail.filter((x) => x.course_code !== fix.course); delete scenario.in_progress_results[fix.course]; break;
    case "enable_summer": if (!scenario.summer_opt_in.includes(fix.semester)) scenario.summer_opt_in.push(fix.semester); break;
    case "remove_graduate_by": scenario.graduate_by = null; break;
    case "remove_max_credits": scenario.max_credits = null; break;
    case "remove_target": delete scenario.semester_targets[fix.semester]; break;
    default: return false;
  }
  changed(fix.label);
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

// --- Thẻ môn, ô khối, menu môn, popup chọn môn -------------------------------------------------------
let blockInfo = {};
const isSlot = (c) => Boolean(c.slot && c.block) && c.reason !== "free_elective" && !c.code.startsWith("FREE_");
const isFree = (c) => c.code.startsWith("FREE_");
// TC còn chưa chọn môn của từng khối, đếm trên bảng đang hiện (ô "Tự chọn" còn lại sau khi trừ môn vừa chọn).
let slotLeft = {};
const slotPicks = {};  // mã môn vừa chọn → ô Tự chọn đã bấm để chọn (thay đúng ô đó)
function blockNeed(name) {
  const b = blockInfo[name];
  if (!b || b.required_credits == null) return "";
  const left = name in slotLeft ? slotLeft[name] : (b.any_course ? null : Math.max(0, b.required_credits - b.done_credits));
  if (left == null) return `khối cần ${b.required_credits} TC`;
  return left > 0 ? `còn ${left}/${b.required_credits} TC chưa chọn môn` : `đủ ${b.required_credits} TC`;
}
// 07/12 (người dùng): chọn môn cho khối mà chưa giải thì ô "Tự chọn" của khối đó phải trừ ngay: còn 6/9 TC, chọn môn
// 3 TC → còn 3/9; chọn thêm 3 TC → ô biến mất. Môn mới (draftNew) trừ vào ô cùng khối, ưu tiên ô cùng kỳ, rồi ô kỳ sau.
// Lõi giải lại sẽ xếp đúng; đây chỉ là bản nháp trên trang.
function consumeSlots(cards) {
  const picked = {};
  for (const card of cards.values()) {
    if (!card.draftNew) continue;
    const block = card.course.block;
    if (!block || !blockInfo[block]) continue;  // môn bắt buộc/không thuộc khối tự chọn: không trừ ô nào
    (picked[block] = picked[block] || []).push(card);
  }
  for (const [block, picks] of Object.entries(picked)) {
    let need = 0;
    for (const p of picks) {  // ô sinh viên bấm để chọn môn: bỏ đúng ô đó trước
      const key = slotPicks[p.course.code];
      const slot = key && cards.get(key);
      const credits = p.course.credits || 0;
      if (slot && (isSlot(slot.course) || isFree(slot.course))) { cards.delete(key); need += Math.max(0, credits - (slot.course.credits || 0)); }
      else need += credits;
    }
    const sems = new Set(picks.map((p) => p.semester));
    const slots = [...cards.entries()].filter(([, c]) => (isSlot(c.course) || isFree(c.course)) && (c.course.block || "Tự chọn tự do") === block)
      .sort(([, a], [, b]) => (sems.has(b.semester) - sems.has(a.semester)) || (order(b.semester) - order(a.semester)));
    for (const [key, slot] of slots) {
      if (need <= 0) break;
      const credits = slot.course.credits || 0;
      if (credits <= need) { cards.delete(key); need -= credits; }
      else { cards.set(key, {...slot, course: {...slot.course, credits: credits - need}}); need = 0; }
    }
  }
  // Còn thiếu = khối cần − đã đạt − môn sinh viên đã chọn cho khối (đã giải hoặc vừa chọn). Không cộng các ô trên
  // bảng: lõi có thể xếp thêm môn tự chọn để kỳ đủ TC tối thiểu, phần dư đó cũng mang nhãn "Tự chọn tự do".
  const chosen = {};
  for (const c of cards.values()) {
    if (isSlot(c.course) || isFree(c.course) || !c.course.block || !blockInfo[c.course.block]) continue;
    chosen[c.course.block] = (chosen[c.course.block] || 0) + (c.course.credits || 0);
  }
  slotLeft = {};
  for (const [name, b] of Object.entries(blockInfo)) {
    if (b.required_credits != null) slotLeft[name] = Math.max(0, b.required_credits - (b.done_credits || 0) - (chosen[name] || 0));
  }
}
// 08/12 (người dùng: "đủ rồi mà sao thêm 1 nùi tự do"): lõi xếp thêm môn tự chọn khi khối còn thiếu, NHƯNG cũng khi
// kỳ chính (trừ kỳ cuối) dưới 11 TC (luật cứng QĐ 285, cpsat.py H "used_after") hoặc để kỳ gần 15–18 TC (S8). Phần
// dư đó lõi gắn nhãn "Tự chọn tự do". Ô nào nằm trong phần khối còn thiếu (slotLeft) → "còn X/Y"; phần ngoài → "extra".
function markExtraSlots(cards) {
  const left = {...slotLeft}, first = new Set();
  const slots = [...cards.values()].filter((c) => isSlot(c.course) || isFree(c.course))
    .sort((a, b) => order(a.semester) - order(b.semester));
  for (const card of slots) {
    const name = card.course.block || "Tự chọn tự do";
    const need = name in left ? left[name] : 0;
    card.extra = need <= 0;
    card.firstNeed = !card.extra && !first.has(name);
    if (!card.extra) { first.add(name); left[name] = need - (card.course.credits || 0); }
  }
}
function warningsOf(course, semester) {
  if (!solvedResult || scenarioChanges().length) return [];
  return (solvedResult.warning_items || []).filter((w) => (course ? w.course === course : !w.course) && (!semester || !w.semester || w.semester === semester));
}
// Kỳ nào chuyển vào được (port `moveHint` của BK_uni localHints.ts): tính tại trang từ `course_facts`, không gọi lõi.
function moveHint(code, target, placement) {
  if (placement.get(code) === target) return {current: true};
  const summer = isSummerCode(target);
  if (summer && !scenario.summer_opt_in.includes(target)) return {block: "Chưa bật học hè kỳ này"};
  if (!summer && scenario.skip_semesters.includes(target)) return {block: "Bạn nghỉ kỳ này"};
  if ((scenario.frozen_semesters || []).includes(target)) return {block: "Kỳ đã khóa"};
  const facts = (solvedResult && solvedResult.course_facts) || {};
  const fact = facts[code];
  if (scenario.not_offered.some((x) => x.course_code === code && x.semester_code === target)) return {block: "Bạn báo kỳ này không mở"};
  const failed = scenario.assumed_fail.find((a) => a.course_code === code);
  if (failed && order(target) <= order(failed.semester_code)) return {block: "Học lại phải sau kỳ thử rớt"};
  for (const p of (fact && fact.prerequisites) || []) {
    const at = placement.get(p);
    if (at && order(at) >= order(target)) return {block: `Cần xong ${p} trước`};
  }
  for (const p of (fact && fact.corequisites) || []) {
    const at = placement.get(p);
    if (at && order(at) > order(target)) return {block: `Cần học ${p} trước hoặc cùng kỳ`};
  }
  for (const [other, f] of Object.entries(facts)) {
    const at = placement.get(other);
    if (!at) continue;
    if ((f.prerequisites || []).includes(code) && order(at) <= order(target)) return {block: `Phải học trước ${other}`};
    if ((f.corequisites || []).includes(code) && order(at) < order(target)) return {block: `Phải học trước hoặc cùng kỳ ${other}`};
  }
  const soft = [];
  if (summer && fact && fact.summer === "excluded") soft.push("đồ án ít khi học hè");
  const told = scenario.offered.some((x) => x.course_code === code && x.semester_code === target);
  if (!told && summer && fact && fact.summer === "no_history") soft.push("chưa từng mở hè");
  else if (!told && fact && fact.terms && !fact.terms.includes(target.slice(-1))) soft.push(`chưa từng mở ${{1: "kỳ 1", 2: "kỳ 2", 3: "kỳ hè"}[target.slice(-1)]}`);
  return {ok: true, soft: soft.join(" · ") || null};
}
let picker = null, pickerTimer = null;
function openPicker(opts) {
  picker = opts;
  const where = semesterLabel(opts.semester);
  $("pin-title").textContent = opts.block ? `Chọn môn cho khối ${opts.block}` : `Thêm môn vào ${where}`;
  $("pin-where").textContent = opts.block ? `${where} · ${blockNeed(opts.block) || "môn bất kỳ của trường"}` : `${where} · môn bất kỳ của trường; khối theo CTĐT của bạn`;
  $("pin-search").value = "";
  $("pin-message").textContent = "";
  drawPicker([]);
  $("pin-dialog").showModal();
  $("pin-search").focus();
}
function pickerRow(c) {
  const row = el("div", "remaining-item");
  const text = el("span", "remaining-pick", `${c.code} ${c.name} (${c.credits} TC)`);
  if (c.block) text.appendChild(el("small", "pin-block", `Khối: ${c.block}`));
  const b = el("button", "quiet-button", "Chọn");
  b.type = "button";
  b.addEventListener("click", () => pickCourse(c));
  row.append(text, b);
  return row;
}
function drawPicker(hits) {
  const box = $("pin-hits");
  box.replaceChildren();
  const q = $("pin-search").value.trim().toLowerCase();
  const members = picker && picker.block && blockInfo[picker.block] ? blockInfo[picker.block].members : [];
  const shownMembers = members.filter((c) => c.code !== (picker && picker.from) && (!q || c.code.toLowerCase().includes(q) || c.name.toLowerCase().includes(q)));
  if (shownMembers.length) {
    box.appendChild(el("p", "remaining-heading", "Trong khối"));
    shownMembers.forEach((c) => box.appendChild(pickerRow({...c, block: picker.block})));
  }
  const inBlock = new Set(members.map((c) => c.code));
  const others = hits.filter((c) => !inBlock.has(c.code));
  if (others.length) {
    if (shownMembers.length) box.appendChild(el("p", "remaining-heading", "Môn khác trong trường"));
    others.forEach((c) => box.appendChild(pickerRow(c)));
  }
  if (!shownMembers.length && !others.length) box.appendChild(el("p", "table-footnote", q.length >= 2 ? "Không có môn khớp." : "Gõ mã hoặc tên môn để tìm."));
}
$("pin-search").addEventListener("input", () => {
  clearTimeout(pickerTimer);
  const q = $("pin-search").value.trim();
  drawPicker([]);
  if (q.length < 2) return;
  pickerTimer = setTimeout(async () => {
    try {
      const {courses} = await (await fetch(`/api/course-search?q=${encodeURIComponent(q)}`, {cache: "no-store"})).json();
      if ($("pin-search").value.trim() === q) drawPicker(courses || []);
    } catch (_) { $("pin-message").textContent = "Chưa tìm được, thử lại nhé."; }
  }, 250);
});
// Gửi như ô tự chọn của BK_uni (`free_choices`): môn trong CTĐT thì lõi chỉ ghim vào kỳ đó, môn ngoài CTĐT tính
// vào khối tự chọn tự do (core_input.build_planner_input).
function pickCourse(c) {
  const semester = picker.semester;
  names[c.code] = c.name;
  knownCourses[c.code] = c;
  for (const key of ["locked", "free_choices"]) {
    scenario[key] = scenario[key].filter((x) => x.course_code !== c.code && x.course_code !== picker.from);
  }
  scenario.free_choices.push({course_code: c.code, semester_code: semester});
  if (picker.slotKey) slotPicks[c.code] = picker.slotKey;
  if (isSummerCode(semester) && !scenario.summer_opt_in.includes(semester)) scenario.summer_opt_in.push(semester);
  if (scenario.skip_semesters.includes(semester)) scenario.skip_semesters = scenario.skip_semesters.filter((x) => x !== semester);
  $("pin-dialog").close();
  changed(picker.from ? `Đổi ${picker.from} → ${c.code} ở ${semester}` : `Thêm ${c.code} vào ${semester}`);
}
// --- Bảng kiểu BK_uni (SemesterBoard.tsx, nhánh feature/goi-y-hoc-phan) -----------------------------------
// Mỗi môn là một chấm tròn rỗng + mã, tên ở dưới. Bấm môn: chấm tô đặc, hiện bảng thao tác, hàng kỳ chuyển vào được
// sáng lên kèm "Chuyển vào đây", hàng không được mờ đi kèm lý do. Kéo thả cũng chuyển được. Dấu • cạnh mã: đã chuyển,
// chưa giải. Bảng bắt đầu từ kỳ tới (môn đang học nằm trong popup "Môn đang học").
const REASON_LABEL = {required: "Bắt buộc", elective: "Tự chọn", wanted: "Bạn muốn học", retake: "Học lại", free_elective: "Ô tự chọn tự do", chosen: "Bạn chọn"};
let selectedKey = null, currentPlacement = new Map(), boardCards = new Map(), dragCode = null;
function dot(cls) { return el("span", `dot ${cls || ""}`); }
function closePop() { const p = document.getElementById("bead-pop"); if (p) p.remove(); }
document.addEventListener("keydown", (e) => { if (e.key === "Escape" && selectedKey) { selectedKey = null; closePop(); if (lastBody) drawBoard(lastBody); } });
document.addEventListener("click", (e) => {
  if (!selectedKey) return;
  if (e.target.closest("#bead-pop, .bead, .move-here, dialog")) return;
  selectedKey = null; closePop(); if (lastBody) drawBoard(lastBody);
});
function beadDetails(c, semester, opts) {
  if (isSlot(c)) return `${c.block}\n${c.credits} TC · chưa chọn môn; bấm để chọn môn trong khối`;
  if (isFree(c)) return `Ô tự chọn tự do · ${c.credits} TC\nBấm để chọn môn bất kỳ`;
  const lines = [names[c.code] || c.code, `${c.credits} TC · ${REASON_LABEL[c.reason] || c.reason || ""}${c.block ? ` (${c.block})` : ""}`];
  if (opts.pinned) lines.push("Đã ghim vào kỳ này");
  if (opts.moved) lines.push("Đã chuyển, chưa giải");
  if (opts.failed) lines.push("Thử: nếu lần học này rớt thì học lại ở kỳ sau");
  if (scenario.not_offered.some((n) => n.course_code === c.code && n.semester_code === semester)) lines.push("Bạn báo kỳ này không mở");
  for (const w of warningsOf(c.code, semester)) lines.push(`Lưu ý: ${w.message || w.text}`);
  return lines.join("\n");
}
function bead(key, c, semester, opts = {}) {
  const slot = isSlot(c), free = isFree(c);
  const selected = selectedKey === key;
  const failedNow = scenario.assumed_fail.some((a) => a.course_code === c.code && a.semester_code === semester);
  const warn = warningsOf(c.code, semester).length > 0;
  const b = el("button", "bead" + (selected ? " selected" : ""));
  b.type = "button";
  b.dataset.key = key;
  b.title = beadDetails(c, semester, opts);
  const head = el("span", "bead-head");
  head.append(dot(`${selected ? "filled" : ""} ${free || slot ? "dashed" : ""} ${failedNow ? "error" : warn ? "warn" : ""}`),
    el("strong", "", free || slot ? "Tự chọn" : c.code));
  if (opts.moved) head.appendChild(el("span", "moved-dot", "•"));
  else if (opts.pinned) head.appendChild(el("span", "pin-mark", "ghim"));
  if (c.reason === "retake") head.appendChild(el("span", "pin-mark retake-mark", "học lại"));
  b.append(head, el("span", "bead-name", slot || free ? `${c.block || "Tự chọn tự do"} · ${c.credits} TC` : (names[c.code] || c.name || "")));
  if (slot || free) {
    if (opts.extra) {
      // 08/12: lõi không còn tự độn môn (S8/S11 xếp sau S2). Ô dư chỉ còn khi sinh viên đặt "TC muốn" cho kỳ (ST).
      b.appendChild(el("small", "bead-need extra", "thêm theo TC bạn muốn"));
      b.title = "Khối này đã đủ. Môn này thêm vì bạn đặt số TC muốn cho kỳ này (Cài kỳ). Bỏ số TC muốn thì lõi không thêm.";
    } else {
      const need = opts.firstNeed ? blockNeed(c.block || "Tự chọn tự do") : "khối còn thiếu";
      if (need) b.appendChild(el("small", "bead-need", need));
    }
    if (c.failed_elective) b.appendChild(el("small", "bead-need", `thay ${c.code} (rớt)`));
  }
  if (!slot && !free) {
    b.draggable = true;
    b.addEventListener("dragstart", (e) => { dragCode = c.code; e.dataTransfer.setData("text/plain", c.code); });
    b.addEventListener("dragend", () => { dragCode = null; });
  }
  b.addEventListener("click", (e) => {
    e.stopPropagation();
    if (slot || free) { selectedKey = null; closePop(); openPicker({semester, block: c.block || (free ? "Tự chọn tự do" : null), from: free ? null : c.code, slotKey: key}); return; }
    selectedKey = selected ? null : key;
    closePop();
    drawBoard(lastBody);
    if (selectedKey) showActions(c, semester);
  });
  return b;
}
function failedBead(c, semester) {
  const b = el("div", "bead failed");
  b.title = beadDetails(c, semester, {failed: true});
  const head = el("span", "bead-head");
  const undo = el("button", "text-action", "↶");
  undo.type = "button";
  undo.setAttribute("aria-label", `Bỏ thử rớt ${c.code}`);
  undo.addEventListener("click", () => { scenario.assumed_fail = scenario.assumed_fail.filter((a) => a.course_code !== c.code); changed(`Bỏ thử rớt ${c.code}`); });
  head.append(dot("filled error"), el("s", "", c.code), undo);
  b.append(head, el("span", "bead-name error-text", "Rớt (thử)"));
  return b;
}
function pinTo(code, semester, message) {
  const key = scenario.free_choices.some((x) => x.course_code === code) ? "free_choices" : "locked";
  scenario[key] = scenario[key].filter((x) => x.course_code !== code);
  scenario[key].push({course_code: code, semester_code: semester});
  scenario.assumed_fail = scenario.assumed_fail.map((a) => (a.course_code === code ? {course_code: code, semester_code: semester} : a));
  if (isSummerCode(semester) && !scenario.summer_opt_in.includes(semester)) scenario.summer_opt_in.push(semester);
  selectedKey = null; closePop();
  changed(message);
}
// Bảng thao tác khi chọn một môn (M7, M8), nổi ngay dưới chấm.
function showActions(course, semester) {
  const anchor = document.querySelector(`.bead[data-key="${CSS.escape(selectedKey)}"]`);
  if (!anchor) return;
  const item = {course_code: course.code, semester_code: semester};
  const chosen = scenario.free_choices.some((x) => x.course_code === course.code);
  const pinned = [...scenario.locked, ...scenario.free_choices].some((x) => sameItem(x, item));
  const failedHere = scenario.assumed_fail.some((x) => sameItem(x, item));
  const pop = el("div", "bead-pop");
  pop.id = "bead-pop";
  pop.appendChild(el("strong", "", `${course.code} · ${names[course.code] || ""}`));
  pop.appendChild(el("small", "muted", `${course.credits} TC · ${semesterLabel(semester)}${course.block ? " · " + course.block : ""}`));
  const action = (label, fn) => {
    const b = el("button", "pop-action", label);
    b.type = "button";
    b.addEventListener("click", (e) => { e.stopPropagation(); fn(); });
    pop.appendChild(b);
  };
  action(pinned ? "Bỏ ghim" : `Ghim vào kỳ ${semesterLabel(semester)}`, () => {
    selectedKey = null; closePop();
    if (pinned) {
      scenario.locked = scenario.locked.filter((x) => x.course_code !== course.code);
      scenario.free_choices = scenario.free_choices.filter((x) => x.course_code !== course.code);
      changed(`Bỏ ghim ${course.code}`);
    } else pinTo(course.code, semester, `Ghim ${course.code} vào ${semester}`);
  });
  action(`Kỳ ${semesterLabel(semester)} không mở môn này`, () => {
    // Bắt buộc: lõi dời sang kỳ khác. Tự chọn (môn thuộc khối): bỏ chọn môn ở kỳ này, khối trả về cho lõi tự lấp
    // (môn khác trong khối, hoặc chính môn này ở kỳ khác). Kiểm bằng tools/kich-ban-lo-trinh.py K3, K4.
    const elective = course.block && blockInfo[course.block];
    if (!confirm(`${course.code} không mở ở kỳ ${semesterLabel(semester)}?\nLần Giải sau, ` +
      (elective ? `khối ${course.block} được xếp lại (môn khác hoặc kỳ khác).` : "lõi sẽ xếp môn này sang kỳ khác."))) return;
    scenario.locked = scenario.locked.filter((x) => !sameItem(x, item));
    scenario.free_choices = scenario.free_choices.filter((x) => !sameItem(x, item));
    if (!scenario.not_offered.some((x) => sameItem(x, item))) scenario.not_offered.push(item);
    selectedKey = null; closePop();
    changed(`${course.code} không mở ở ${semester}`);
  });
  action(failedHere ? "Bỏ thử rớt" : "Thử nếu rớt kỳ này", () => {
    if (failedHere) scenario.assumed_fail = scenario.assumed_fail.filter((x) => x.course_code !== course.code);
    else { scenario.assumed_fail.push(item); scenario.locked = scenario.locked.filter((x) => !sameItem(x, item)); }
    selectedKey = null; closePop();
    changed(failedHere ? `Bỏ thử rớt ${course.code}` : `Thử rớt ${course.code} ở ${semester}`);
  });
  if (chosen) action("Bỏ môn này khỏi lộ trình", () => {
    scenario.free_choices = scenario.free_choices.filter((x) => x.course_code !== course.code);
    selectedKey = null; closePop();
    changed(`Bỏ ${course.code} khỏi ô tự chọn`);
  });
  if (course.block && blockInfo[course.block]) action("Đổi môn khác cùng khối", () => {
    selectedKey = null; closePop();
    openPicker({semester, block: course.block, from: course.code});
  });
  for (const w of warningsOf(course.code, semester).filter((w) => w.confirm === "offered")) {
    action(`Kỳ này có mở (${w.message || w.text})`, () => {
      scenario.offered.push(item); selectedKey = null; closePop(); changed(`${course.code} có mở ở ${semester}`);
    });
  }
  action("Chi tiết môn", () => { selectedKey = null; closePop(); drawBoard(lastBody); openCourseDetail(course.code); });
  pop.appendChild(el("small", "muted", "Bấm \"Chuyển vào đây\" ở hàng đang sáng để chuyển môn, hoặc kéo thả."));
  document.body.appendChild(pop);
  const r = anchor.getBoundingClientRect();
  pop.style.top = `${r.bottom + window.scrollY + 4}px`;
  pop.style.left = `${Math.min(r.left + window.scrollX, window.scrollX + document.documentElement.clientWidth - pop.offsetWidth - 12)}px`;
}
// Chi tiết môn: quan hệ, kỳ từng mở (từ `course_facts` của lõi) — như CourseDrawer của BK_uni.
async function openCourseDetail(code) {
  const fact = ((solvedResult && solvedResult.course_facts) || {})[code] || {};
  $("menu-title").textContent = `${code} ${names[code] || ""}`;
  const known = knownCourses[code] || {};
  $("menu-detail").textContent = [known.credits ? `${known.credits} TC` : "", currentPlacement.get(code) ? `xếp ở ${semesterLabel(currentPlacement.get(code))}` : ""].filter(Boolean).join(" · ");
  const box = $("menu-actions");
  box.replaceChildren();
  const row = (label, values) => { if (values && values.length) box.appendChild(el("p", "detail-line", `${label}: ${values.map((c) => `${c}${names[c] ? " " + names[c] : ""}`).join("; ")}`)); };
  row("Tiên quyết (học trước)", fact.prerequisites);
  row("Song hành (trước hoặc cùng kỳ)", fact.corequisites);
  row("Khuyến nghị học trước", fact.recommended || fact.recommended_before);
  const terms = {1: "HK1", 2: "HK2", 3: "Hè"};
  if (fact.terms) box.appendChild(el("p", "detail-line", `Thường mở: ${fact.terms.map((t) => terms[t] || t).join(", ") || "chưa có dữ liệu"}`));
  if (fact.summer === "excluded") box.appendChild(el("p", "detail-line", "Đồ án/luận văn: thường không học hè."));
  try {
    const response = await fetch(`/api/course-detail/${encodeURIComponent(code)}`, {cache: "no-store"});
    if (response.ok) {
      const d = await response.json();
      if (d.opened && d.opened.length) box.appendChild(el("p", "detail-line", `Các kỳ đã mở: ${d.opened.join(", ")}`));
      if (d.outline) {
        const o = d.outline;
        box.appendChild(el("h3", "", `Đề cương ${o.version ? "bản " + o.version : ""}`));
        for (const [label, text] of o.sections || []) {
          const det = el("details", "outline-part");
          det.append(el("summary", "", label), el("p", "", text));
          box.appendChild(det);
        }
      }
    }
  } catch (_) { /* chỉ hiện phần có sẵn */ }
  if (!box.childNodes.length) box.appendChild(el("p", "table-footnote", "Chưa có thêm thông tin cho môn này."));
  $("course-menu").showModal();
}
function setTarget(code, value) {
  const v = Number(value);
  if (value !== "" && Number.isInteger(v) && v > 0) scenario.semester_targets[code] = v; else delete scenario.semester_targets[code];
  changed(scenario.semester_targets[code] ? `Muốn ${v} TC ở ${code}` : `Bỏ số TC muốn ở ${code}`);
}
function toggleOff(code, on) {
  const key = isSummerCode(code) ? "summer_opt_in" : "skip_semesters";
  scenario[key] = scenario[key].filter((x) => x !== code);
  if (on) scenario[key].push(code);
  changed(isSummerCode(code) ? `${on ? "Học" : "Không học"} hè ${code}` : `${on ? "Nghỉ" : "Không nghỉ"} ${code}`);
}
function addButton(code) {
  const add = el("button", "text-action add-course", "+ Thêm môn");
  add.type = "button";
  add.addEventListener("click", (e) => { e.stopPropagation(); openPicker({semester: code, block: null, from: null}); });
  return add;
}
function semMenuButton(code) {
  const b = el("button", "text-action sem-menu", "Cài kỳ");
  b.type = "button";
  b.title = "Nghỉ / học hè, số TC muốn, khóa kỳ";
  b.setAttribute("aria-label", `Cài đặt ${semesterLabel(code)}`);
  b.addEventListener("click", (e) => { e.stopPropagation(); openSemesterSettings(code); });
  return b;
}
// Popup ⋯ của một kỳ (M5): nghỉ / học hè và số TC muốn.
let settingsFor = null;
function openSemesterSettings(code) {
  settingsFor = code;
  const summer = isSummerCode(code);
  $("sem-title").textContent = semesterLabel(code);
  $("sem-off-label").textContent = summer ? "Học hè kỳ này" : "Nghỉ kỳ này";
  $("sem-off").checked = summer ? scenario.summer_opt_in.includes(code) : scenario.skip_semesters.includes(code);
  $("sem-target").value = scenario.semester_targets[code] || "";
  $("sem-freeze").checked = (scenario.frozen_semesters || []).includes(code);

  $("sem-freeze-row").hidden = summer && !scenario.summer_opt_in.includes(code);
  $("sem-dialog").showModal();
}
$("sem-off").addEventListener("change", () => toggleOff(settingsFor, $("sem-off").checked));
$("sem-target").addEventListener("change", () => setTarget(settingsFor, $("sem-target").value));
// Khóa kỳ (08/12, theo người dùng): chụp nguyên kỳ lúc bấm (mọi môn và ô Tự chọn, ghim hay chưa) và giữ tới khi bỏ khóa:
// ghim tất cả vào kỳ + frozen_semesters (lõi không thêm môn khác). Ô Tự chọn tự do (FREE_) cũng ghim; nếu sau đó lõi
// cần ít ô hơn thì core.solve bỏ ghim ô không còn. Bỏ khóa: bỏ ghim các môn của kỳ đó, lõi xếp lại tự do.
$("sem-freeze").addEventListener("change", () => {
  const code = settingsFor, on = $("sem-freeze").checked;
  scenario.frozen_semesters = (scenario.frozen_semesters || []).filter((x) => x !== code);
  if (on) {
    scenario.frozen_semesters.push(code);
    for (const card of boardCards.values()) {
      if (card.semester !== code) continue;  // chụp nguyên kỳ, kể cả ô Tự chọn chưa chọn môn (FREE_)
      const list = scenario.free_choices.some((x) => x.course_code === card.course.code) ? "free_choices" : "locked";
      if (!scenario[list].some((x) => x.course_code === card.course.code && x.semester_code === code)) {
        scenario[list] = scenario[list].filter((x) => x.course_code !== card.course.code);
        scenario[list].push({course_code: card.course.code, semester_code: code});
      }
    }
  } else {
    scenario.locked = scenario.locked.filter((x) => x.semester_code !== code);
  }
  changed(on ? `Khóa ${semesterLabel(code)}` : `Bỏ khóa ${semesterLabel(code)}`);
});
function drawBoard(body) {
  const out = $("plan-board");
  out.replaceChildren();
  const r = body.result;
  if (!["OPTIMAL", "FEASIBLE", "SAT_NOT_PROVEN_OPTIMAL"].includes(r.status)) return;
  // Vị trí theo kết quả giải, rồi áp chỗ sinh viên vừa chuyển/chọn mà chưa giải (dấu •).
  const cards = new Map(), failedCards = [];
  // Môn sinh viên tự chọn (free_choices): lõi trả reason "required", không có khối với môn ngoài CTĐT → hiện "Bạn chọn".
  const chosenCodes = new Set(scenario.free_choices.map((x) => x.course_code));
  // 08/12 (người dùng): rớt môn tự chọn thì trả lại KHỐI, không bắt học lại đúng môn đó. Lõi có xếp lại môn rớt
  // (để khối/kỳ đủ TC) thì hiện là ô "Tự chọn" của khối, bấm để chọn môn khác. Môn bắt buộc rớt vẫn là "học lại".
  const pinnedCodes = new Set(scenario.locked.map((x) => x.course_code));
  const electiveOf = (code) => Object.keys(blockInfo).find((n) => (blockInfo[n].members || []).some((m) => m.code === code));
  for (const s of r.semesters) for (const c0 of s.courses) {
    const back = c0.reason === "retake" && !c0.slot && !pinnedCodes.has(c0.code) && !chosenCodes.has(c0.code) ? electiveOf(c0.code) : null;
    const c = back ? {...c0, slot: true, block: back, reason: "elective", failed_elective: true}
      : chosenCodes.has(c0.code) && !c0.slot
      ? {...c0, reason: "chosen", block: c0.block || (knownCourses[c0.code] || {}).block || "Tự chọn tự do"} : c0;
    if (c.assumed_fail) failedCards.push({course: c, semester: s.semester_code});
    else cards.set(isFree(c) || isSlot(c) ? `${c.code}@${s.semester_code}` : c.code, {course: c, semester: s.semester_code, moved: false});
  }
  const pending = [];
  const lockedSet = new Set(scenario.locked);
  for (const l of [...scenario.locked, ...scenario.free_choices]) {
    // Ghim do khóa kỳ có cả ô (FREE_/ô tự chọn, key mã@kỳ). Chỉ ghim mới tra theo mã@kỳ: môn sinh viên chọn
    // (free_choices) trùng mã với ô lõi tạm xếp thì vẫn là thẻ "Bạn chọn" riêng. Ô FREE_ lõi đã bỏ thì không vẽ lại.
    const card = cards.get(l.course_code) || (lockedSet.has(l) ? cards.get(itemKey(l)) : undefined);
    if (!card && isFree({code: l.course_code})) continue;
    if (card && card.semester !== l.semester_code) cards.set(l.course_code, {...card, semester: l.semester_code, moved: true});
    if (!card) {
      const k = knownCourses[l.course_code] || {};
      cards.set(l.course_code, {course: {code: l.course_code, credits: k.credits || 0, reason: "chosen", block: k.block || "Tự chọn tự do"},
        semester: l.semester_code, moved: true, draftNew: true});
    }
  }
  consumeSlots(cards);
  markExtraSlots(cards);
  for (const a of scenario.assumed_fail) if (!failedCards.some((f) => f.course.code === a.course_code)) pending.push(`học lại ${a.course_code}`);
  boardCards = cards;
  currentPlacement = new Map([...cards.values()].filter((c) => !isFree(c.course)).map((c) => [c.course.code, c.semester]));
  const selected = selectedKey ? cards.get(selectedKey) : null;
  const movable = selected && !isFree(selected.course) && !isSlot(selected.course) ? selected : null;
  if (pending.length) out.appendChild(el("p", "pending-line", `✦ Chờ xếp khi bấm Giải lại: ${pending.join(", ")}`));
  const timeline = el("div", "timeline");
  const grad = r.graduation_semester;
  const firstActive = horizon.find((code) => (isSummerCode(code) ? scenario.summer_opt_in.includes(code) : !scenario.skip_semesters.includes(code)));
  for (const code of horizon) {
    const items = [...cards.entries()].filter(([, c]) => c.semester === code);
    const failedHere = failedCards.filter((f) => f.semester === code);
    if (grad && order(code) > order(grad) && !items.length && !failedHere.length && !movable) continue;
    const summer = isSummerCode(code);
    const off = summer ? !scenario.summer_opt_in.includes(code) : scenario.skip_semesters.includes(code);
    const hint = movable ? moveHint(movable.course.code, code, currentPlacement) : null;
    const okHint = hint && hint.ok ? hint : null, blocked = hint && hint.block ? hint.block : null;
    const row = el("section", "tl-row" + (okHint ? " lit" : "") + (blocked ? " dim" : ""));
    row.addEventListener("dragover", (e) => { if (dragCode) { e.preventDefault(); row.classList.add("lit"); } });
    row.addEventListener("dragleave", () => { if (!okHint) row.classList.remove("lit"); });
    row.addEventListener("drop", (e) => {
      e.preventDefault();
      const c = e.dataTransfer.getData("text/plain") || dragCode;
      dragCode = null;
      if (c && currentPlacement.get(c) !== code) pinTo(c, code, `Chuyển ${c} vào ${code}`);
    });
    if (off && !items.length && !failedHere.length) {
      row.classList.add("thin");
      const dcell = el("span", "tl-dot");
      dcell.appendChild(dot("filled muted-dot"));
      const tside = el("div", "tl-side");
      const ttitle = el("div", "tl-title");
      ttitle.append(el("strong", "tl-code muted", semesterLabel(code)), semMenuButton(code));
      tside.append(ttitle, el("small", "muted", summer ? "không học hè" : "nghỉ kỳ này"), addButton(code));
      const cell = el("div", "tl-beads");
      if (blocked) cell.appendChild(el("em", "tl-block", blocked));
      row.append(dcell, tside, cell);
      timeline.appendChild(row);
      continue;
    }
    const load = items.reduce((s, [, c]) => s + (c.course.credits || 0), 0) + failedHere.reduce((s, f) => s + f.course.credits, 0);
    const target = scenario.semester_targets[code];
    const dotCell = el("span", "tl-dot");
    dotCell.appendChild(dot(`filled ${code === firstActive || okHint ? "" : "muted-dot"}`));
    const side = el("div", "tl-side");
    const title = el("div", "tl-title");
    title.append(el("strong", "tl-code", semesterLabel(code)));
    if (summer) title.appendChild(el("span", "tag-summer", "Hè"));
    title.appendChild(el("small", target != null ? "target-tag" : "muted", `${load}${target != null ? ` / muốn ${target}` : ""} TC`));
    if ((scenario.frozen_semesters || []).includes(code)) title.appendChild(el("span", "frozen-tag", "🔒 đã khóa"));
    side.appendChild(title);
    if (code === firstActive) side.appendChild(el("small", "muted next-label", "Kỳ tới"));
    title.appendChild(semMenuButton(code));
    side.appendChild(addButton(code));
    const beads = el("div", "tl-beads");
    const notes = [...warningsOf(null, code)];
    const notOff = scenario.not_offered.filter((n) => n.semester_code === code);
    if (notes.length || notOff.length) {
      const nbox = el("div", "tl-notes");
      for (const w of notes) nbox.appendChild(el("p", "row-note", `⚠ ${w.course ? w.course + ": " : ""}${w.message || w.text}`));
      for (const n of notOff) nbox.appendChild(chip(`${n.course_code} không mở ✕`, false, () => {
        scenario.not_offered = scenario.not_offered.filter((x) => !sameItem(x, n)); changed(`${n.course_code} mở lại ở ${code}`);
      }));
      beads.appendChild(nbox);
    }
    const pinnedHere = new Set([...scenario.locked, ...scenario.free_choices].filter((x) => x.semester_code === code).map((x) => x.course_code));
    failedHere.forEach((f) => beads.appendChild(failedBead(f.course, code)));
    for (const [key, c] of items) beads.appendChild(bead(key, c.course, code, {moved: c.moved, pinned: pinnedHere.has(c.course.code), extra: c.extra, firstNeed: c.firstNeed}));
    if (!items.length && !failedHere.length) beads.appendChild(el("small", "muted", "Chưa có môn"));
    if (okHint) {
      const go = el("button", "move-here", "Chuyển vào đây");
      go.type = "button";
      go.addEventListener("click", (e) => { e.stopPropagation(); pinTo(movable.course.code, code, `Chuyển ${movable.course.code} vào ${code}`); });
      beads.appendChild(go);
      if (okHint.soft) beads.appendChild(el("small", "warn-text", okHint.soft));
    }
    if (blocked) beads.appendChild(el("em", "tl-block", blocked));
    row.append(dotCell, side, beads);
    timeline.appendChild(row);
  }
  out.appendChild(timeline);
  const help = el("details", "board-help");
  help.append(el("summary", "", "Cách dùng bảng"), el("p", "table-footnote", "Bấm môn để ghim, đổi môn, báo không mở, thử rớt, xem chi tiết; hàng sáng lên là chuyển vào được (bấm \"Chuyển vào đây\" hoặc kéo thả), hàng mờ là không. Dấu • cạnh mã: đã chuyển, chưa giải. \"Cài kỳ\" cạnh tên kỳ: nghỉ / học hè, số TC muốn, khóa kỳ. Sửa xong bấm Giải lại."));
  out.appendChild(help);
}
// Popup "Môn đang học" (08/12, làm lại theo góp ý): MỘT danh sách, mỗi môn một dòng: tên · Đậu|Rớt · khối · ✕.
// Thêm môn bằng ô "+ Thêm môn" (chỉ hiện kết quả khi gõ). Một nút "Lưu và giải lại": lưu danh sách + giữ Đậu/Rớt, rồi giải.
// Phiên SSO: danh sách lấy từ thời khóa biểu, chỉ chọn Đậu/Rớt.
function doingCodes() { return source === "import" ? marked : inProgress; }
function drawDoing() {
  const box = $("doing-results");
  box.replaceChildren();
  const codes = doingCodes();
  updateCounts();
  if (!codes.length) { box.appendChild(el("p", "table-footnote", "Chưa có môn đang học.")); return; }
  for (const code of codes) {
    const known = knownCourses[code] || {};
    const fail = scenario.in_progress_results[code] === "fail";
    const row = el("div", "doing-row" + (fail ? " is-fail" : ""));
    const name = el("span", "doing-name");
    name.append(el("strong", "", code), el("span", "", ` ${names[code] || known.name || ""}`));
    if (known.credits != null) name.appendChild(el("small", "muted", ` · ${known.credits} TC`));
    const seg = el("div", "chip-row tight seg");
    seg.append(chip("Đậu", !fail, () => { delete scenario.in_progress_results[code]; changed(`${code}: đậu`); drawDoing(); }),
      chip("Rớt", fail, () => { scenario.in_progress_results[code] = "fail"; changed(`${code}: rớt`); drawDoing(); }));
    row.append(name, seg);
    if (source === "import") {
      // 08/12 (người dùng): bỏ ô chọn khối. Khối của môn theo CTĐT (lõi tự tính, môn dư sang Tự chọn tự do); chỉ hiện để biết.
      if (known.credits && known.block) name.appendChild(el("small", "muted", ` · ${known.block}`));
      const remove = el("button", "icon-button small-x", "✕");
      remove.type = "button";
      remove.setAttribute("aria-label", `Bỏ ${code} khỏi môn đang học`);
      remove.addEventListener("click", () => {
        marked = marked.filter((x) => x !== code);
        delete markedBlocks[code];
        delete scenario.in_progress_results[code];
        drawDoing();
      });
      row.appendChild(remove);
    }
    box.appendChild(row);
  }
}

// --- Dải số tóm tắt + chi tiết kết quả (PlanResultView của BK_uni) -------------------------------------
function summarize(r) {
  const main = r.semesters.filter((s) => !isSummerCode(s.semester_code)).map((s) => s.credits);
  return {graduation: r.graduation_semester, heaviest: main.length ? Math.max(...main) : 0,
    summer: r.semesters.filter((s) => isSummerCode(s.semester_code)).reduce((a, s) => a + s.credits, 0),
    total: r.semesters.reduce((a, s) => a + s.credits, 0)};
}
function drawKpi(r, previous) {
  const box = $("plan-kpi");
  box.replaceChildren();
  const now = summarize(r), before = previous && previous.semesters ? summarize(previous) : null;
  const tile = (label, value, delta) => {
    const t = el("div", "kpi");
    t.append(el("small", "", label), el("strong", "", value));
    if (delta) t.appendChild(el("span", `kpi-delta ${delta.good ? "good" : "bad"}`, delta.text));
    return t;
  };
  const signed = (n) => `${n > 0 ? "+" : ""}${n} TC`;
  let gradDelta = null;
  if (before && before.graduation && now.graduation && before.graduation !== now.graduation) {
    const earlier = order(now.graduation) < order(before.graduation);
    gradDelta = {text: earlier ? "sớm hơn" : "muộn hơn", good: earlier};
  }
  box.append(tile("Dự kiến xong", now.graduation ? semesterLabel(now.graduation) : "—", gradDelta),
    tile("Kỳ chính nặng nhất", `${now.heaviest} TC`, before && before.heaviest !== now.heaviest ? {text: signed(now.heaviest - before.heaviest), good: now.heaviest < before.heaviest} : null),
    tile("Học hè", `${now.summer} TC`, before && before.summer !== now.summer ? {text: signed(now.summer - before.summer), good: now.summer < before.summer} : null),
    tile("Tổng còn lại", `${now.total} TC`, null));
}
function drawDetails(body) {
  const r = body.result, box = $("details-content");
  box.replaceChildren();
  const statusText = {OPTIMAL: "Đã tìm được lộ trình tốt nhất theo các lựa chọn của bạn", SAT_NOT_PROVEN_OPTIMAL: "Có lộ trình hợp lệ, có thể còn lộ trình tốt hơn", FEASIBLE: "Có lộ trình hợp lệ"};
  box.appendChild(el("p", "detail-status", statusText[r.status] || r.status));
  if ((r.requests || []).length) {
    box.appendChild(el("h3", "", "Yêu cầu của bạn"));
    for (const q of r.requests) box.appendChild(el("p", `request ${q.status}`, `[${REQUEST_STATUS[q.status] || q.status}] ${REQUEST_KIND[q.kind] || q.kind} ${q.item}: ${q.detail}`));
  }
  if ((r.preferences_report || []).length) {
    box.appendChild(el("h3", "", "Mong muốn mềm"));
    for (const p of r.preferences_report) box.appendChild(el("p", `request ${p.satisfied ? "met" : "unmet"}`, `${p.satisfied ? "✓" : "✗"} ${PREFERENCE_LABEL[p.id] || p.id}: ${p.detail}`));
  }
  if ((r.diff_vs_previous || []).length) box.appendChild(list("Thay đổi so với bản trước", r.diff_vs_previous));
  if ((r.warnings || []).length) box.appendChild(list("Cần lưu ý", r.warnings));
  if ((r.assumptions || []).length) box.appendChild(list("Pods đã giả định", r.assumptions));
  if ((r.violations || []).length) box.appendChild(list("Lõi tự kiểm thấy vi phạm (báo nhóm phát triển)", r.violations.map((v) => typeof v === "string" ? v : JSON.stringify(v)), "plan-problem"));
  if ((body.unknown_codes || []).length) box.appendChild(el("p", "table-footnote", `Bỏ qua mã chưa có trong danh mục: ${body.unknown_codes.join(", ")}.`));
}
$("open-details").addEventListener("click", () => $("details-dialog").showModal());

function renderResult(body) {
  const out = $("plan-result");
  out.replaceChildren();
  $("plan-board").replaceChildren();
  $("plan-kpi").replaceChildren();
  const r = body.result;
  const ok = ["OPTIMAL", "FEASIBLE", "SAT_NOT_PROVEN_OPTIMAL"].includes(r.status);
  $("open-details").hidden = !ok;
  $("open-compare").hidden = !ok;
  if (!ok) {
    const box = el("div", "plan-problem");
    const titles = {UNSAT: "Không có lộ trình nào thỏa kịch bản này.", INFEASIBLE: "Không có lộ trình nào thỏa kịch bản này.",
      INPUT_ERROR: "Dữ liệu kịch bản chưa hợp lệ.", TIMEOUT: "Hết thời gian mà chưa tìm được lộ trình.", UNKNOWN: "Chưa tìm được lộ trình trong thời gian cho phép."};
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
  drawKpi(r, prevSolvedResult);
  drawBoard(body);
  drawDetails(body);
  previousPlan = {};
  for (const s of r.semesters) for (const c of s.courses) previousPlan[c.code] = s.semester_code;
  lastGraduation = r.graduation_semester;
}

// --- So sánh (ComparePanel + whatIf.ts của BK_uni): tính trên trang, không gọi lõi ----------------------------
let recommended = {};
const planOf = (r) => Object.fromEntries(r.semesters.flatMap((s) => s.courses.filter((c) => !isFree(c) && !c.assumed_fail).map((c) => [c.code, s.semester_code])));
// "Kế hoạch giảng dạy": môn còn lại xếp đúng kỳ khuyến nghị; quá kỳ thì vào kỳ chính kế tiếp; không có kỳ thì bỏ.
function teachingPlan(r, after) {
  const by = new Map(), yy = Number(after.slice(0, 2));
  const next = after.endsWith("1") ? `${yy}2` : `${yy + 1}1`;
  for (const s of r.semesters) for (const c of s.courses) {
    if (isFree(c) || isSlot(c) || c.assumed_fail || !recommended[c.code]) continue;
    const sem = order(recommended[c.code]) <= order(after) ? next : recommended[c.code];
    if (!by.has(sem)) by.set(sem, []);
    by.get(sem).push({code: c.code, credits: c.credits, reason: c.reason});
  }
  const semesters = [...by.entries()].sort((a, b) => order(a[0]) - order(b[0]))
    .map(([semester_code, courses]) => ({semester_code, credits: courses.reduce((x, c) => x + c.credits, 0), courses}));
  return {status: "OPTIMAL", semesters, graduation_semester: semesters.length ? semesters[semesters.length - 1].semester_code : null};
}
function planMetrics(r, required, withWarnings) {
  const sems = [...r.semesters].sort((a, b) => order(a.semester_code) - order(b.semester_code));
  const last = sems.length ? sems[sems.length - 1].semester_code : null;
  const main = sems.filter((s) => !isSummerCode(s.semester_code));
  let late = 0;
  for (const [code, sem] of Object.entries(planOf(r))) if (required.has(code) && recommended[code] && order(sem) > order(recommended[code])) late += 1;
  return {graduation: r.graduation_semester || last,
    band: main.filter((s) => s.semester_code !== last && (s.credits < 15 || s.credits > 18)).length,
    heaviest: main.length ? Math.max(...main.map((s) => s.credits)) : 0,
    summer: sems.filter((s) => isSummerCode(s.semester_code)).reduce((x, s) => x + s.credits, 0),
    late: Object.keys(recommended).length ? late : null,
    warnings: withWarnings ? (r.warning_items || []).length : null};
}
const COMPARE_ROWS = [
  ["Ra trường", (m) => (m.graduation ? semesterLabel(m.graduation) : "—"), (m) => (m.graduation ? order(m.graduation) : null)],
  ["Kỳ chính ngoài 15–18 TC", (m) => `${m.band} kỳ`, (m) => m.band],
  ["Kỳ chính nặng nhất", (m) => `${m.heaviest} TC`, (m) => m.heaviest],
  ["Học hè", (m) => `${m.summer} TC`, () => null],
  ["Môn bắt buộc trễ hơn kế hoạch khoa", (m) => (m.late == null ? "—" : `${m.late} môn`), (m) => m.late],
  ["Cảnh báo", (m) => (m.warnings == null ? "—" : String(m.warnings)), (m) => m.warnings],
];
let compareItems = [], compareSide = {left: "current", right: "teaching"};
async function openCompare() {
  if (!solvedResult || !lastBody) return;
  compareItems = [{key: "current", name: "Đang xem", result: solvedResult},
    {key: "teaching", name: "Kế hoạch giảng dạy", result: teachingPlan(solvedResult, lastBody.current_semester), teaching: true}];
  if (prevSolvedResult) compareItems.push({key: "previous", name: "Lần giải trước", result: prevSolvedResult});
  if (podsAccount.state.logged_in) {
    try {
      const {plans} = await (await fetch("/api/plans", {cache: "no-store"})).json();
      for (const p of plans) {
        const full = await (await fetch(`/api/plans/${p.id}`, {cache: "no-store"})).json();
        if (full.result && full.result.semesters) compareItems.push({key: p.id, name: p.name, result: full.result});
      }
    } catch (_) { /* chỉ so các bản có sẵn */ }
  }
  for (const side of ["left", "right"]) {
    const select = $(`compare-${side}`);
    select.replaceChildren(...compareItems.map((i) => new Option(i.name, i.key)));
    if (!compareItems.some((i) => i.key === compareSide[side])) compareSide[side] = compareItems[side === "left" ? 0 : 1].key;
    select.value = compareSide[side];
  }
  drawCompare();
  $("compare-dialog").showModal();
}
for (const side of ["left", "right"]) $(`compare-${side}`).addEventListener("change", (e) => { compareSide[side] = e.target.value; drawCompare(); });
function drawCompare() {
  const a = compareItems.find((i) => i.key === compareSide.left), b = compareItems.find((i) => i.key === compareSide.right);
  const box = $("compare-content");
  box.replaceChildren();
  if (!a || !b) return;
  const required = new Set(solvedResult.semesters.flatMap((s) => s.courses).filter((c) => c.reason === "required").map((c) => c.code));
  const ma = planMetrics(a.result, required, !a.teaching), mb = planMetrics(b.result, required, !b.teaching);
  const table = el("table", "compare-table");
  const head = el("tr");
  head.append(el("th", "", ""), el("th", "", a.name), el("th", "", b.name));
  table.appendChild(head);
  for (const [label, value, num] of COMPARE_ROWS) {
    const tr = el("tr");
    tr.appendChild(el("td", "", label));
    for (const [m, other] of [[ma, mb], [mb, ma]]) {
      const x = num(m), y = num(other);
      tr.appendChild(el("td", x != null && y != null && x < y ? "better" : "", value(m)));
    }
    table.appendChild(tr);
  }
  box.appendChild(table);
  const withSem = Object.keys(planOf(solvedResult)).filter((c) => recommended[c]).length;
  box.appendChild(el("p", "table-footnote", `Chữ xanh: bản tốt hơn. "Trễ hơn kế hoạch khoa" chỉ tính môn có kỳ khuyến nghị (${withSem}/${Object.keys(planOf(solvedResult)).length} môn còn lại).`));
  const pa = planOf(a.result), pb = planOf(b.result);
  const moves = Object.keys(pa).filter((c) => pb[c] && pb[c] !== pa[c]).sort();
  box.appendChild(el("h3", "", `Môn đổi kỳ (${moves.length})`));
  if (!moves.length) box.appendChild(el("p", "table-footnote", "Không môn nào đổi kỳ."));
  else {
    const t = el("table", "compare-table");
    const h = el("tr");
    h.append(el("th", "", "Mã"), el("th", "", "Môn"), el("th", "", `${a.name} → ${b.name}`));
    t.appendChild(h);
    for (const c of moves) {
      const tr = el("tr");
      tr.append(el("td", "", c), el("td", "", names[c] || ""), el("td", "", `${pa[c]} → ${pb[c]}`));
      t.appendChild(tr);
    }
    box.appendChild(t);
  }
}
$("open-compare").addEventListener("click", openCompare);

let running = false, lastScenario = null, lastResult = null;
function closeDialogs() { document.querySelectorAll("dialog.roadmap-dialog[open]").forEach((d) => d.close()); }
function updateCounts() { const n = doingCodes().length; $("start-count").textContent = n ? `· ${n}` : ""; }
for (const [button, dialog] of [["open-start", "start-dialog"], ["open-scenario", "scenario-dialog"], ["open-plans", "plans-dialog"]]) {
  $(button).addEventListener("click", () => {
    if (dialog === "plans-dialog") loadPlans();
    if (dialog === "start-dialog") {  // mở lại = bắt đầu từ danh sách đã lưu (đóng mà không lưu thì bỏ phần vừa sửa)
      marked = [...inProgress];
      $("remaining-search").value = "";
      drawRemaining();
      drawDoing();
    }
    $(dialog).showModal();
  });
}
document.querySelectorAll(".dialog-close").forEach((b) => b.addEventListener("click", () => b.closest("dialog").close()));
$("menu-close").addEventListener("click", () => $("course-menu").close());
document.querySelectorAll("dialog.roadmap-dialog").forEach((d) => d.addEventListener("click", (event) => { if (event.target === d) d.close(); }));
async function runPlan() {
  if (running) return;
  closeDialogs();
  updateCounts();
  syncPreferences();
  running = true;
  $("run-plan").disabled = true;
  $("plan-message").textContent = "Lõi đang tính, có thể mất tới 20 giây…";
  const body = {};
  for (const [key, value] of Object.entries(scenario)) {
    if (value === null || (Array.isArray(value) && !value.length) || (typeof value === "object" && !Array.isArray(value) && !Object.keys(value).length)) continue;
    body[key] = value;
  }
  const sent = JSON.parse(JSON.stringify(body));
  if (previousPlan) body.previous_plan = previousPlan;
  try {
    const response = await fetch("/api/core-plan", {method: "POST", headers: {"content-type": "application/json"}, body: JSON.stringify(body)});
    const result = await response.json();
    if (response.status === 401) { showDisconnected(); return; }
    if (!response.ok) throw new Error(result.detail || "Chưa tính được lộ trình.");
    if (result.status === "curriculum_missing") throw new Error("Pods chưa có CTĐT của bạn. Về trang Tổng quan để chọn CTĐT gần nhất nhé.");
    Object.assign(names, result.names || {});
    blockInfo = result.blocks || {};
    recommended = result.recommended || {};
    horizon = result.horizon || [];
    inProgress = result.in_progress || [];
    $("open-start").hidden = !(inProgress.length || source === "import");
    drawDoing();
    $("roadmap-source").textContent = `${result.curriculum_code} · kỳ hiện tại ${semesterLabel(result.current_semester)} · tính trong ${Math.round((result.result.solve_ms || 0) / 100) / 10} giây.`;
    const ok = ["OPTIMAL", "FEASIBLE", "SAT_NOT_PROVEN_OPTIMAL"].includes(result.result.status);
    if (ok) { prevSolvedResult = solvedResult; solvedResult = result.result; }
    solvedKey = scenarioKey(scenario);
    changeLog = [];
    lastBody = result;
    drawScenario();
    renderResult(result);
    updatePending();
    lastScenario = sent;
    showCurrentPlan();
    lastResult = ok ? {status: result.result.status, graduation_semester: result.result.graduation_semester,
      semesters: result.result.semesters, warnings: result.result.warnings, warning_items: result.result.warning_items} : null;
    $("plan-save").hidden = !(ok && podsAccount.state.logged_in);
    $("save-message").textContent = "";
    $("plan-message").textContent = "";
    saveSettingsSoon();
  } catch (error) {
    $("plan-message").textContent = error.message || "Chưa tính được lộ trình. Thử lại sau nhé.";
  } finally {
    running = false;
    $("run-plan").disabled = false;
  }
}
$("run-plan").addEventListener("click", runPlan);
// Trạng thái trang lưu theo tài khoản (M17, như `PUT /plans/settings` của BK_uni).
let settingsTimer = null;
function saveSettingsSoon() {
  if (!podsAccount.state.logged_in) return;
  clearTimeout(settingsTimer);
  settingsTimer = setTimeout(() => {
    podsAccount.post("/api/planner-settings", "PUT", {settings: {scenario, priorities}}).catch(() => {});
  }, 800);
}
async function loadSettings() {
  if (!podsAccount.state.logged_in) return;
  try {
    const {settings} = await (await fetch("/api/planner-settings", {cache: "no-store"})).json();
    if (!settings || !settings.scenario) return;
    for (const key of SCENARIO_KEYS) {
      if (settings.scenario[key] !== undefined) scenario[key] = settings.scenario[key];
    }
    if (Array.isArray(settings.priorities) && settings.priorities.length === 3) priorities = settings.priorities;
  } catch (_) { /* dùng mặc định */ }
}

// Ô "+ Thêm môn đang học": gõ mới hiện kết quả (trong CTĐT trước, rồi môn khác trong trường), bấm để thêm vào danh sách.
function courseLine(course) {
  const item = el("button", "remaining-item add-hit");
  item.type = "button";
  const when = course.recommended_year ? ` · gợi ý năm ${course.recommended_year} kỳ ${course.recommended_term}` : "";
  item.append(el("strong", "", course.code), el("span", "", ` ${course.name}`), el("small", "muted", ` ${course.credits} TC${when}`), el("span", "add-plus", "＋"));
  item.addEventListener("click", () => {
    knownCourses[course.code] = course;
    if (!marked.includes(course.code)) marked.push(course.code);
    $("remaining-search").value = "";
    searchHits = [];
    drawRemaining();
    drawDoing();
  });
  return item;
}
function drawRemaining() {
  const query = searchable($("remaining-search").value.trim());
  const box = $("remaining-list");
  box.replaceChildren();
  if (!query) return;
  const match = (c) => searchable(`${c.code} ${c.name}`).includes(query);
  const inPlan = new Set(remaining.map((c) => c.code));
  const hits = [...remaining.filter(match), ...searchHits.filter((c) => !inPlan.has(c.code))]
    .filter((c) => !marked.includes(c.code)).slice(0, 12);
  if (!hits.length) { box.appendChild(el("p", "table-footnote", query.length >= 2 ? "Không có môn khớp." : "Gõ thêm…")); return; }
  hits.forEach((c) => box.appendChild(courseLine(c)));
}
function searchable(value) {
  return String(value || "").toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g, "").replace(/đ/g, "d");
}
$("remaining-search").addEventListener("input", () => {
  drawRemaining();
  clearTimeout(searchTimer);
  const q = $("remaining-search").value.trim();
  if (q.length < 2) { searchHits = []; return; }
  searchTimer = setTimeout(async () => {
    try {
      const {courses} = await (await fetch(`/api/course-search?q=${encodeURIComponent(q)}`)).json();
      if ($("remaining-search").value.trim() !== q) return;
      searchHits = courses || [];
      searchHits.forEach((c) => { knownCourses[c.code] = c; });
      drawRemaining();
    } catch (_) { /* giữ danh sách trong CTĐT */ }
  }, 250);
});
$("save-start").addEventListener("click", async () => {
  const semester = $("current-semester").value.trim();
  if (semester && !/^[0-9]{2}[123]$/.test(semester)) { $("start-message").textContent = "Kỳ hiện tại có dạng 3 số, vd 261."; return; }
  $("save-start").disabled = true;
  try {
    if (source === "import") {
      const response = await fetch("/api/core-student", {method: "PUT", headers: {"content-type": "application/json"},
        body: JSON.stringify({in_progress: marked, current_semester: semester || null,
          blocks: Object.fromEntries(Object.entries(markedBlocks).filter(([code]) => marked.includes(code)))})});
      const result = await response.json();
      if (!response.ok) throw new Error(result.detail || "Chưa lưu được.");
      inProgress = result.in_progress;
      marked = [...result.in_progress];
      markedBlocks = {...(result.in_progress_blocks || {})};
      if (result.skipped.length) $("plan-message").textContent = `Bỏ qua ${result.skipped.join(", ")} (đã đạt hoặc chưa có trong danh mục).`;
    }
    // Giữ Đậu/Rớt đã chọn (08/12: trước đây bị xóa khi lưu); chỉ bỏ môn không còn đang học.
    scenario.in_progress_results = Object.fromEntries(Object.entries(scenario.in_progress_results).filter(([code]) => doingCodes().includes(code)));
    saveSettingsSoon();
    previousPlan = null; lastGraduation = null;
    $("start-message").textContent = "";
    $("start-dialog").close();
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
    blocks = student.blocks || [];
    markedBlocks = {...(student.in_progress_blocks || {})};
    for (const c of [...remaining, ...(student.in_progress_courses || [])]) knownCourses[c.code] = c;
    $("roadmap-loading").hidden = true;
    $("roadmap-connected").hidden = false;
    if (source === "import") {
      $("start-point").hidden = false;
      $("sem-inline").hidden = false;
      $("open-start").hidden = false;
      $("current-semester").value = student.current_semester || "";
    }
    await podsAccount.ready.catch(() => {});
    await loadSettings();
    drawScenario();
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
  closeDialogs();
  try {
    const plan = await (await fetch(`/api/plans/${id}`, {cache: "no-store"})).json();
    for (const key of SCENARIO_KEYS) {
      const value = plan.scenario[key];
      scenario[key] = value === undefined ? emptyValue(key) : JSON.parse(JSON.stringify(value));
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
podsAccount.ready.then(() => { $("open-plans").hidden = !podsAccount.state.logged_in; loadPlans(); });
loadRoadmap();
