"use strict";
// Tài khoản Google (G3): nút đăng nhập, email, đăng xuất, xóa dữ liệu. Dùng chung trang chủ và Lộ trình.
window.podsAccount = (() => {
  const box = document.getElementById("account");
  let state = {logged_in: false};
  let config = {};
  const listeners = [];

  function button(text, onClick, className = "quiet-button") {
    const b = document.createElement("button");
    b.type = "button";
    b.className = className;
    b.textContent = text;
    b.addEventListener("click", onClick);
    return b;
  }
  async function post(url, method = "POST", body) {
    const response = await fetch(url, {method, headers: {"content-type": "application/json"}, body: body ? JSON.stringify(body) : undefined});
    const result = await response.json().catch(() => ({}));
    if (!response.ok) throw new Error(result.detail || "Có lỗi, thử lại sau nhé.");
    return result;
  }
  function loadGoogle(clientId) {
    // Trang chủ có ô đăng nhập lớn (#login-button) thì vẽ nút ở đó; trang khác vẽ trên thanh trên cùng.
    const gate = document.getElementById("login-button");
    const holder = gate || document.createElement("div");
    if (!gate) { holder.className = "google-button"; box.appendChild(holder); }
    const script = document.createElement("script");
    script.src = "https://accounts.google.com/gsi/client";
    script.async = true;
    script.onload = () => {
      google.accounts.id.initialize({client_id: clientId, callback: async ({credential}) => {
        try { await post("/api/auth/google", "POST", {credential}); location.reload(); }
        catch (error) { alert(error.message); }
      }});
      google.accounts.id.renderButton(holder, {theme: "outline", size: gate ? "large" : "medium", text: "signin_with", shape: "pill"});
    };
    document.head.appendChild(script);
  }
  async function deleteData() {
    if (!confirm("Xóa tài khoản Pods, tiến độ và mọi phương án đã lưu? Không khôi phục được.")) return;
    try { await post("/api/me", "DELETE"); location.href = "/"; }
    catch (error) { alert(error.message); }
  }
  async function load() {
    if (!box) return state;
    try {
      const [cfg, me] = await Promise.all([fetch("/api/config", {cache: "no-store"}).then((r) => r.json()),
        fetch("/api/me", {cache: "no-store"}).then((r) => r.json())]);
      state = me;
      config = cfg;
      box.replaceChildren();
      if (me.logged_in) {
        const email = document.createElement("span");
        email.className = "account-email";
        email.textContent = me.email;
        email.title = "Tiến độ và phương án được lưu theo tài khoản này";
        box.append(email, button("Đăng xuất", async () => { await post("/api/auth/logout"); location.href = "/"; }),
          button("Xóa dữ liệu", deleteData, "quiet-button danger"));
      } else if (cfg.google_client_id) {
        loadGoogle(config.google_client_id);
      }
    } catch (_) { /* không có tài khoản thì vẫn dùng phiên tạm */ }
    listeners.forEach((fn) => fn(state));
    return state;
  }
  const ready = load();
  return {ready, post, onChange: (fn) => listeners.push(fn), get state() { return state; }, get config() { return config; }};
})();
