"use strict";
// Base: ícones, utilidades, estado compartilhado, abas e tema.

// Ícones no estilo Lucide (ISC), traço de 2 px num quadro 24 x 24.
const ICON = {
  headset: '<path d="M3 14h3a2 2 0 0 1 2 2v3a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-7a9 9 0 0 1 18 0v7a2 2 0 0 1-2 2h-1a2 2 0 0 1-2-2v-3a2 2 0 0 1 2-2h3"/>',
  mouse: '<rect x="5" y="2" width="14" height="20" rx="7"/><path d="M12 6v4"/>',
  keyboard: '<rect width="20" height="16" x="2" y="4" rx="2"/><path d="M6 8h.01M10 8h.01M14 8h.01M18 8h.01M8 12h.01M12 12h.01M16 12h.01M7 16h10"/>',
  other: '<rect width="16" height="10" x="2" y="7" rx="2"/><path d="M22 11v2M6 11v2"/>',
  cpu: '<rect width="16" height="16" x="4" y="4" rx="2"/><rect width="6" height="6" x="9" y="9" rx="1"/><path d="M15 2v2M15 20v2M2 15h2M2 9h2M20 15h2M20 9h2M9 2v2M9 20v2"/>',
  gpu: '<path d="M2 21V3M2 5h18a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H2.26M7 17v3a1 1 0 0 0 1 1h5a1 1 0 0 0 1-1v-3"/><circle cx="16" cy="11" r="2"/><circle cx="8" cy="11" r="2"/>',
  ram: '<path d="M6 19v-3M10 19v-3M14 19v-3M18 19v-3M8 11V9M16 11V9M12 11V9M2 15h20M2 7a2 2 0 0 1 2-2h16a2 2 0 0 1 2 2v1.1a2 2 0 0 0 0 3.837V17a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2v-5.1a2 2 0 0 0 0-3.837Z"/>',
  fan: '<path d="M10.827 16.379a6.082 6.082 0 0 1-8.618-7.002l5.412 1.45a6.082 6.082 0 0 1 7.002-8.618l-1.45 5.412a6.082 6.082 0 0 1 8.618 7.002l-5.412-1.45a6.082 6.082 0 0 1-7.002 8.618l1.45-5.412Z"/><path d="M12 12v.01"/>',
  disk: '<path d="M22 12H2"/><path d="M5.45 5.11 2 12v6a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2v-6l-3.45-6.89A2 2 0 0 0 16.76 4H7.24a2 2 0 0 0-1.79 1.11z"/><path d="M6 16h.01M10 16h.01"/>',
  net: '<path d="M12 20h.01"/><path d="M2 8.82a15 15 0 0 1 20 0"/><path d="M5 12.859a10 10 0 0 1 14 0"/><path d="M8.5 16.429a5 5 0 0 1 7 0"/>',
  board: '<rect width="18" height="18" x="3" y="3" rx="2"/><path d="M11 9h4a2 2 0 0 0 2-2V3"/><circle cx="9" cy="9" r="2"/><path d="M7 21v-4a2 2 0 0 1 2-2h4"/><circle cx="15" cy="15" r="2"/>',
  sys: '<circle cx="12" cy="12" r="10"/><path d="M12 6v6l4 2"/>',
  pin: '<path d="M12 17v5"/><path d="M9 10.76a2 2 0 0 1-1.11 1.79l-1.78.9A2 2 0 0 0 5 15.24V16a1 1 0 0 0 1 1h12a1 1 0 0 0 1-1v-.76a2 2 0 0 0-1.11-1.79l-1.78-.9A2 2 0 0 1 15 10.76V7a1 1 0 0 1 1-1 2 2 0 0 0 0-4H8a2 2 0 0 0 0 4 1 1 0 0 1 1 1z"/>',
  pencil: '<path d="M21.174 6.812a1 1 0 0 0-3.986-3.987L3.842 16.174a2 2 0 0 0-.5.83l-1.321 4.352a.5.5 0 0 0 .623.622l4.353-1.32a2 2 0 0 0 .83-.497z"/><path d="m15 5 4 4"/>',
  eyeOff: '<path d="M10.733 5.076a10.744 10.744 0 0 1 11.205 6.575 1 1 0 0 1 0 .696 10.747 10.747 0 0 1-1.444 2.49M14.084 14.158a3 3 0 0 1-4.242-4.242M17.479 17.499a10.75 10.75 0 0 1-15.417-5.151 1 1 0 0 1 0-.696 10.75 10.75 0 0 1 4.446-5.143M2 2l20 20"/>',
};
const svg = (name, extra = "") =>
  `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" ${extra}>${ICON[name]}</svg>`;
document.documentElement.style.setProperty(
  "--pin-mask",
  `url("data:image/svg+xml;utf8,${encodeURIComponent(svg("pin").replace('stroke="currentColor"', 'stroke="black"'))}")`
);

const GROUPS = [
  { key: "cpu", title: "Processador", icon: "cpu", hero: ["cpu.temp", "cpu.load"] },
  { key: "gpu", title: "Placa de vídeo", icon: "gpu", hero: ["gpu.temp", "gpu.load"] },
  { key: "ram", title: "Memória", icon: "ram", hero: ["ram.load"] },
  { key: "fan", title: "Fans", icon: "fan", hero: [] },
  { key: "board", title: "Placa-mãe", icon: "board", hero: [] },
  { key: "disk", title: "Armazenamento", icon: "disk", hero: [] },
  { key: "net", title: "Rede", icon: "net", hero: [] },
  { key: "sys", title: "Sistema", icon: "sys", hero: [] },
];
const GROUP_TITLE = Object.fromEntries(GROUPS.map((g) => [g.key, g.title]));
const RING_LEN = 2 * Math.PI * 44;
const $ = (sel, root = document) => root.querySelector(sel);
const esc = (s) => String(s ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));

let state = null;
let api = null;

// ---------------------------------------------------------------- abas
function showTab(name) {
  const btn = document.querySelector(`.tab[data-tab="${name}"]`);
  if (!btn) return;
  document.querySelectorAll(".tab").forEach((b) => {
    b.classList.toggle("active", b === btn);
    b.setAttribute("aria-selected", b === btn);
  });
  document.querySelectorAll(".view").forEach((v) => v.classList.toggle("hidden", v.id !== `tab-${name}`));
  window.scrollTo(0, 0);
  if (name === "history") {
    if (!histKey && state && state.devices.length) histKey = "bat:" + state.devices[0].id;
    if (state) renderHistList(state);
    drawHistory();
  }
}
window.kpShowTab = showTab; // o Python chama ao abrir pelo menu "Abrir configurações"
document.querySelectorAll(".tab").forEach((btn) => btn.addEventListener("click", () => showTab(btn.dataset.tab)));

// ---------------------------------------------------------------- tema
const darkQuery = window.matchMedia("(prefers-color-scheme: dark)");
let uiTheme = "auto";
try { uiTheme = localStorage.getItem("ui_theme") || "auto"; } catch (e) { /* sem armazenamento */ }
function applyTheme(choice) {
  uiTheme = choice || "auto";
  const light = uiTheme === "light" || (uiTheme === "auto" && !darkQuery.matches);
  document.documentElement.dataset.theme = light ? "light" : "dark";
  try { localStorage.setItem("ui_theme", uiTheme); } catch (e) { /* sem armazenamento */ }
}
applyTheme(uiTheme);
darkQuery.addEventListener("change", () => applyTheme(uiTheme));
