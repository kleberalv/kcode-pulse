"use strict";
// Liga tudo: desenha o estado, chama o Python e trata os cliques.

// ---------------------------------------------------------------- dados
function render(s) {
  state = s;
  $("#version").textContent = `versão ${s.app.version}`;
  if (!$("#logo").innerHTML) $("#logo").innerHTML = s.app.logo;
  const chip = $("#ghub-chip");
  chip.classList.toggle("on", s.ghub.connected);
  chip.classList.toggle("off", !s.ghub.connected);
  const prof = (s.ghub.profile || {}).name;
  $("#ghub-text").textContent = s.ghub.connected ? (prof ? `Perfil: ${prof}` : "G HUB conectado") : "G HUB desconectado";
  chip.title = [s.ghub.status, (s.ghub.profile || {}).app].filter(Boolean).join(" · ");
  renderDevices(s.devices, s.settings.low_threshold);
  renderSystem(s.sensors, s.providers);
  renderSettings(s);
  renderHistList(s);
  renderUpdate(s);
}

async function call(method, ...args) {
  if (!api) return;
  try {
    const res = await api[method](...args);
    if (res && res.app) render(res);
    return res;
  } catch (e) {
    console.error(method, e);
  }
}

async function tick() {
  await call("state");
}

document.addEventListener("click", (e) => {
  const pin = e.target.closest("[data-pin]");
  if (pin) return call("pin", pin.dataset.pin, !pin.classList.contains("on"));
  const un = e.target.closest("[data-unhide]");
  if (un) return call("hide_device", un.dataset.unhide, false);
  const act = e.target.closest("[data-action]");
  if (act?.dataset.action === "admin") return call("restart_as_admin");
  if (act?.dataset.action === "pawnio") return call("install_pawnio");
  const g = e.target.closest("[data-glyph]");
  if (g) return call("set_glyph", g.dataset.dev, g.dataset.glyph);
  const h = e.target.closest("[data-hist]");
  if (h) {
    histKey = h.dataset.hist;
    document.querySelectorAll(".hist-item").forEach((b) => b.classList.toggle("on", b === h));
    return drawHistory();
  }
  const rg = e.target.closest("[data-range]");
  if (rg) {
    histRange = Number(rg.dataset.range);
    return drawHistory();
  }
  const upd = e.target.closest("[data-upd]");
  if (upd) return call(upd.dataset.upd === "install" ? "install_update" : "check_updates");
  const u = e.target.closest("[data-url]");
  if (u) return call("open_url", u.dataset.url);
  const tray = e.target.closest("[data-tray]");
  if (tray && e.target.matches("input")) {
    const [kind, id] = [tray.dataset.tray, tray.dataset.id];
    const on = e.target.checked;
    return kind === "device" ? call("hide_device", id, !on) : call("pin", id, on);
  }
  const src = e.target.closest("[data-source]");
  if (src && e.target.matches("input")) return call("set_source", src.dataset.source, e.target.checked);
});
$("#btn-refresh").addEventListener("click", () => call("refresh"));
$("#btn-admin").addEventListener("click", () => call("restart_as_admin"));
$("#btn-log").addEventListener("click", () => call("open_log"));
$("#btn-config").addEventListener("click", () => call("open_config"));
$("#set-ui_theme").addEventListener("change", (e) => {
  applyTheme(e.target.value);
  call("set_setting", "ui_theme", e.target.value);
});
for (const key of ["theme", "badge_corner", "hotkey"]) $(`#set-${key}`).addEventListener("change", (e) => call("set_setting", key, e.target.value));
$("#btn-quit").addEventListener("click", () => call("quit"));
for (const key of ["notify_low", "notify_full", "auto_pawnio", "check_updates", "always_admin", "show_ring", "show_number", "round_full"]) $(`#set-${key}`).addEventListener("change", (e) => call("set_setting", key, e.target.checked));
$("#set-low_threshold").addEventListener("input", (e) => ($("#out-low").textContent = `${e.target.value}%`));
$("#set-low_threshold").addEventListener("change", (e) => call("set_setting", "low_threshold", Number(e.target.value)));
$("#startup").addEventListener("change", (e) => call("set_startup", e.target.checked));
$("#btn-pawnio").addEventListener("click", () => call("install_pawnio"));
$("#set-temp_alert").addEventListener("input", (e) => ($("#out-temp").textContent = Number(e.target.value) ? `${e.target.value} °C` : "desligado"));
$("#set-temp_alert").addEventListener("change", (e) => call("set_setting", "temp_alert", Number(e.target.value)));

function start() {
  api = window.pywebview.api;
  tick();
  setInterval(tick, 1500);
  setInterval(() => {
    if (!$("#tab-history").classList.contains("hidden")) drawHistory();
  }, 10000);
}
if (window.pywebview && window.pywebview.api) start();
else window.addEventListener("pywebviewready", start);

// nome e tipo dos periféricos (Configurações → Seus periféricos)
document.addEventListener("keydown", (e) => {
  const input = e.target.closest?.(".gname-in");
  if (!input) return;
  if (e.key === "Enter") input.blur();
  if (e.key === "Escape") { input.value = input.dataset.saved ?? input.defaultValue; input.blur(); }
});
document.addEventListener("focusout", (e) => {
  const input = e.target.closest?.(".gname-in");
  if (input) saveName(input);
});
document.addEventListener("change", (e) => {
  const sel = e.target.closest?.("[data-kind-dev]");
  if (sel) call("set_kind", sel.dataset.kindDev, sel.value);
});
