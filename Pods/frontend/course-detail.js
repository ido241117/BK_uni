"use strict";
// Chi tiết một môn bất kỳ (07/12, như trang chi tiết môn của BK_uni): tên, TC, khối theo CTĐT của bạn,
// quan hệ (cần gì / môn nào cần nó), các kỳ đã mở, đề cương. Dùng ở Tổng quan; gọi GET /api/course-detail/{mã}.
(function () {
  const REL = {prerequisite: "Tiên quyết", prior: "Học trước", corequisite: "Song hành", recommended: "Khuyến nghị học trước"};
  const make = (tag, cls, text) => {
    const n = document.createElement(tag);
    if (cls) n.className = cls;
    if (text !== undefined && text !== null) n.textContent = String(text);
    return n;
  };
  let dialog, title, meta, body, request = 0;

  function ensure() {
    if (dialog) return;
    dialog = make("dialog", "roadmap-dialog detail-dialog");
    dialog.setAttribute("aria-labelledby", "detail-title");
    const head = make("div", "dialog-head");
    title = make("h2");
    title.id = "detail-title";
    const close = make("button", "icon-button", "✕");
    close.type = "button";
    close.setAttribute("aria-label", "Đóng");
    close.addEventListener("click", () => dialog.close());
    head.append(title, close);
    meta = make("p", "section-description");
    body = make("div", "detail-body");
    dialog.append(head, meta, body);
    dialog.addEventListener("close", () => { request++; });
    document.body.appendChild(dialog);
  }

  function codeLinks(codes) {
    const span = make("span");
    codes.forEach((c, i) => {
      const b = make("button", "detail-link", c);
      b.type = "button";
      b.addEventListener("click", () => open(c));
      span.append(b);
      if (i < codes.length - 1) span.append(", ");
    });
    return span;
  }

  function relationBlock(heading, rel) {
    const keys = Object.keys(REL).filter((k) => rel && rel[k] && rel[k].length);
    if (!keys.length) return null;
    const box = make("div", "detail-section");
    box.append(make("h3", "", heading));
    for (const k of keys) {
      const p = make("p", "detail-line");
      p.append(make("strong", "", `${REL[k]}: `), codeLinks(rel[k]));
      box.append(p);
    }
    return box;
  }

  async function open(code) {
    ensure();
    const mine = ++request;
    title.textContent = code;
    meta.textContent = "Đang tải…";
    body.replaceChildren();
    if (!dialog.open) dialog.showModal();
    let d;
    try {
      const response = await fetch(`/api/course-detail/${encodeURIComponent(code)}`, {cache: "no-store"});
      d = await response.json();
      if (!response.ok) throw new Error(d.detail || "Chưa tải được chi tiết môn.");
    } catch (error) {
      if (mine === request) meta.textContent = error.message || "Chưa tải được chi tiết môn.";
      return;
    }
    if (mine !== request) return;  // đã mở môn khác trong lúc chờ
    title.textContent = d.name ? `${d.code} ${d.name}` : d.code;
    meta.textContent = [d.credits ? `${d.credits} TC` : "", d.block ? `Khối: ${d.block}` : ""].filter(Boolean).join(" · ") ||
      (d.name ? "" : "Môn này chưa có trong danh mục Pods.");
    const parts = [
      relationBlock("Môn này cần", d.relations && d.relations.needs),
      relationBlock("Môn cần môn này", d.relations && d.relations.needed_by),
    ].filter(Boolean);
    if (d.opened && d.opened.length) {
      const box = make("div", "detail-section");
      box.append(make("h3", "", `Các kỳ đã mở (${d.opened.length})`), make("p", "detail-line", d.opened.join(", ")));
      parts.push(box);
    }
    if (d.outline) {
      const box = make("div", "detail-section");
      box.append(make("h3", "", `Đề cương${d.outline.version ? " bản " + d.outline.version : ""}${d.outline.applies_from ? " · áp dụng từ " + d.outline.applies_from : ""}`));
      (d.outline.sections || []).forEach(([label, text], i) => {
        const part = make("details", "outline-part");
        part.open = i === 0;
        part.append(make("summary", "", label), make("p", "", text));
        box.append(part);
      });
      parts.push(box);
    }
    if (!parts.length) parts.push(make("p", "table-footnote", "Chưa có đề cương hay lịch mở cho môn này."));
    if (!d.curriculum_code && d.name) parts.push(make("p", "table-footnote", "Đưa tiến độ myBK lên để xem quan hệ môn theo CTĐT của bạn."));
    body.replaceChildren(...parts);
  }

  window.podsCourseDetail = {open};
})();
