"use strict";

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

// ---------------------------------------------------------------- periféricos
function setRing(svgEl, fraction) {
  const arc = svgEl.querySelector(".arc");
  const f = fraction == null ? 0 : Math.max(0, Math.min(1, fraction));
  arc.style.strokeDasharray = `${RING_LEN}`;
  arc.style.strokeDashoffset = `${RING_LEN * (1 - f)}`;
}

function renderDevices(devices, low) {
  const box = $("#devices");
  const visible = devices.filter((d) => !d.hidden);
  if (!visible.length) {
    box.innerHTML = `<div class="empty">${state.ghub.connected ? "Nenhum periférico com bateria no G HUB." : "Esperando o G HUB abrir…"}</div>`;
    return;
  }
  const seen = new Set();
  for (const d of visible) {
    seen.add(d.id);
    let card = box.querySelector(`[data-id="${CSS.escape(d.id)}"]`);
    if (!card) {
      card = $("#tpl-device").content.firstElementChild.cloneNode(true);
      card.dataset.id = d.id;
      $(".hide-btn", card).innerHTML = svg("eyeOff");
      $(".hide-btn", card).addEventListener("click", () => call("hide_device", d.id, true));
      box.querySelector(".empty")?.remove();
      box.appendChild(card);
    }
    $(".glyph", card).innerHTML = svg(d.kind in ICON ? d.kind : "other");
    $(".name", card).textContent = d.name;
    $(".name", card).title = d.name;
    const known = d.online && d.percentage != null;
    $(".pct", card).innerHTML = known ? `${d.percentage}<small>%</small>` : "—";
    $(".state", card).textContent = !d.online
      ? "Desligado ou dormindo"
      : d.charging
      ? d.percentage >= 100 ? "Carregado" : "Carregando"
      : d.percentage == null ? (d.no_battery ? "Conectado · o aparelho não informa a bateria" : "Lendo a bateria…") : d.percentage <= low ? "Bateria baixa" : "Em uso";
    $(".state", card).classList.toggle("nobat", !!d.no_battery && d.percentage == null);
    if (d.detail) $(".state", card).textContent += ` · ${d.detail}`;
    if (d.online && !d.charging && d.hours_left) $(".state", card).textContent += ` · ≈ ${fmtHours(d.hours_left)} restantes`;
    if (d.online && d.dpi) $(".state", card).textContent += ` · ${d.dpi} DPI`;
    card.classList.toggle("offline", !d.online);
    card.classList.toggle("charging", d.online && d.charging);
    card.classList.toggle("low", known && !d.charging && d.percentage <= low);
    card.classList.toggle("mid", known && !d.charging && d.percentage > low && d.percentage < 50);
    setRing($(".ring", card), known ? d.percentage / 100 : 0);
    let sp = $(".spark-box", card);
    if (!sp) {
      sp = document.createElement("div");
      sp.className = "spark-box";
      $(".info", card).appendChild(sp);
    }
    sp.innerHTML = sparkline((state.sparks || {})["bat:" + d.id], 120, 22, 100, 0);
  }
  box.querySelectorAll(".device").forEach((c) => !seen.has(c.dataset.id) && c.remove());
}

function sparkline(values, w = 120, h = 22, max = null, min = null) {
  if (!values || values.length < 2) return "";
  const hi = max ?? Math.max(...values);
  const lo = min ?? Math.min(...values);
  const span = hi - lo || 1;
  const step = w / (values.length - 1);
  const pts = values.map((v, i) => `${(i * step).toFixed(1)},${(h - 2 - ((v - lo) / span) * (h - 4)).toFixed(1)}`);
  return `<svg class="spark" viewBox="0 0 ${w} ${h}" preserveAspectRatio="none"><path class="line" d="M${pts.join("L")}"/></svg>`;
}

function fmtHours(h) {
  if (h >= 24 * 30) return "30+ dias";
  if (h >= 48) return `${Math.round(h / 24)} dias`;
  if (h >= 1) return `${Math.round(h)} h`;
  return `${Math.max(1, Math.round(h * 60))} min`;
}

// ---------------------------------------------------------------- sistema
function fmtVal(r) {
  if (r.value == null) return "—";
  return esc(r.text);
}

function pinButton(r) {
  return `<button class="icon-btn pin-btn ${r.pinned ? "on" : ""}" data-pin="${esc(r.id)}" title="${r.pinned ? "Desafixar da bandeja" : "Fixar perto do relógio"}">${svg("pin")}</button>`;
}

function metricRow(r) {
  const showBar = r.value != null && (r.unit === "%" || r.unit === "°C" || r.unit === "GB");
  const pct = r.value == null ? 0 : Math.max(0, Math.min(100, (100 * r.value) / (r.max || 100)));
  const lvl = r.level === "warn" || r.level === "crit" ? r.level : "";
  return `<div class="metric ${lvl}">
      <span class="lbl">${esc(r.label)}${r.detail ? `<small>${esc(r.detail)}</small>` : ""}</span>
      <span class="v">${fmtVal(r)}</span>
      ${pinButton(r)}
      ${showBar ? `<span class="bar"><i style="width:${pct.toFixed(1)}%"></i></span>` : ""}
    </div>`;
}

function heroBlock(r) {
  const unit = r.unit === "%" ? "%" : r.unit;
  const num = r.value == null ? "—" : Math.round(r.value);
  const frac = r.value == null ? 0 : r.value / (r.max || 100);
  const lvl = r.level === "warn" || r.level === "crit" ? r.level : "";
  const off = RING_LEN * (1 - Math.max(0, Math.min(1, frac)));
  return `<div class="hero ${lvl}">
      <div class="ring-wrap"><svg class="ring" viewBox="0 0 100 100"><circle class="track" cx="50" cy="50" r="44"/>
        <circle class="arc" cx="50" cy="50" r="44" style="stroke-dasharray:${RING_LEN};stroke-dashoffset:${off}"/></svg>
        <span class="val">${num}<small>${r.value == null ? "" : esc(unit)}</small></span></div>
      <div class="cap"><b>${esc(r.label)}</b>${r.detail ? esc(r.detail) : ""}${sparkline((state.sparks || {})[r.id], 150, 26, r.unit === "%" ? 100 : null, r.unit === "%" ? 0 : null)}</div>
      ${pinButton(r)}
    </div>`;
}

function renderSummary(sensors) {
  const by = Object.fromEntries(sensors.map((r) => [r.id, r]));
  const pick = (...ids) => ids.map((i) => by[i]).find((r) => r && r.value != null);
  const disk = sensors.find((r) => r.group === "disk" && r.unit === "%" && r.value != null);
  const cpu = pick("cpu.temp", "cpu.load");
  const gpu = pick("gpu.temp", "gpu.load");
  const tiles = [
    ["cpu", cpu && (cpu.unit === "°C" ? "CPU · temperatura" : "CPU · uso"), cpu],
    ["gpu", gpu && (gpu.unit === "°C" ? "Placa de vídeo · temperatura" : "Placa de vídeo · uso"), gpu],
    ["ram", "Memória em uso", pick("ram.load")],
    ["net", "Rede · download", pick("net.down")],
    ["disk", disk && `${disk.label} usado`, disk],
  ].filter(([, , r]) => r);
  $("#summary").innerHTML = tiles
    .map(([icon, label, r]) => `<div class="kpi ${r.level === "warn" || r.level === "crit" ? r.level : ""}">
      <span class="ki">${svg(icon)}</span><span><div class="kv">${fmtVal(r)}</div><div class="kl">${esc(label)}</div></span></div>`)
    .join("");
}

function renderSystem(sensors, providers) {
  const box = $("#system");
  const byGroup = {};
  for (const r of sensors) (byGroup[r.group] ||= []).push(r);
  const html = [];
  for (const g of GROUPS) {
    const list = byGroup[g.key] || [];
    if (!list.length) continue;
    const hero = g.hero.map((id) => list.find((r) => r.id === id)).find((r) => r && r.value != null);
    const rest = list.filter((r) => r !== hero);
    const source = list.find((r) => r.source)?.source || "";
    html.push(`<article class="card sys" data-group="${g.key}">
      <div class="sys-head"><span class="gicon">${svg(g.icon)}</span><div><h3>${g.title}</h3>${source ? `<p title="${esc(source)}">${esc(source)}</p>` : ""}</div></div>
      ${hero ? heroBlock(hero) : ""}
      ${rest.map(metricRow).join("")}
    </article>`);
  }
  box.innerHTML = html.join("") || `<div class="empty">Lendo os sensores…</div>`;
  renderSummary(sensors);

  const notes = [];
  const pw = state.pawnio || {};
  const lhm = providers.find((p) => p.name === "LibreHardwareMonitor");
  if (lhm && (!lhm.ok || lhm.message)) {
    const needPawn = !pw.installed;
    const needAdmin = lhm.hint === "admin";
    if (lhm.hint === "install") {
      notes.push(`<div class="notice"><span><b>Falta o componente de sensores.</b> Rode o <b>instalar.bat</b> de novo e reabra o app.</span></div>`);
    } else if (needPawn || needAdmin) {
      const what = needPawn && needAdmin ? "instale o driver PawnIO e abra como administrador"
        : needPawn ? "falta instalar o driver gratuito PawnIO" : "abra o KCode Pulse como administrador";
      const busy = pw.state === "installing";
      notes.push(`<div class="notice"><span><b>Temperatura da CPU, tensões e fans:</b> ${what}.${pw.message ? ` <i>${esc(pw.message)}</i>` : ""}</span>
        <span class="actions">${needPawn ? `<button class="primary" data-action="pawnio" ${busy ? "disabled" : ""}>${busy ? "Instalando…" : "Instalar PawnIO"}</button>` : ""}
        ${needAdmin ? `<button class="${needPawn ? "ghost" : "primary"}" data-action="admin">Abrir como administrador</button>` : ""}</span></div>`);
    }
  }
  $("#notices").innerHTML = notes.join("");
}

// ---------------------------------------------------------------- configurações
function renderSettings(s) {
  const ut = $("#set-ui_theme");
  if (document.activeElement !== ut) ut.value = s.settings.ui_theme || "auto";
  if ((s.settings.ui_theme || "auto") !== uiTheme) applyTheme(s.settings.ui_theme);
  for (const key of ["theme", "badge_corner"]) {
    const el = $(`#set-${key}`);
    if (document.activeElement !== el) el.value = s.settings[key];
  }
  for (const key of ["notify_low", "notify_full", "auto_pawnio", "check_updates", "always_admin", "show_ring", "show_number"]) $(`#set-${key}`).checked = !!s.settings[key];
  $("#row-corner").style.display = s.settings.show_number ? "" : "none";
  const hk = $("#set-hotkey");
  if (hk.options.length !== s.hotkey.choices.length) {
    hk.innerHTML = s.hotkey.choices.map((c) => `<option value="${esc(c)}">${c ? esc(c) : "Desligado"}</option>`).join("");
  }
  if (document.activeElement !== hk) hk.value = s.settings.hotkey;
  $("#hotkey-note").textContent = s.settings.hotkey && !s.hotkey.ok
    ? "Esse atalho já está em uso por outro programa; escolha outro."
    : "Abre esta janela de qualquer lugar.";
  renderGlyphs(s);
  const low = $("#set-low_threshold");
  if (document.activeElement !== low) low.value = s.settings.low_threshold;
  $("#out-low").textContent = `${low.value}%`;
  $("#startup").checked = !!s.startup.enabled;
  $("#startup-note").textContent = s.startup.enabled
    ? s.startup.elevated ? "Liga como administrador (com temperatura da CPU e fans)." : "Liga junto com o Windows."
    : "Os ícones aparecem perto do relógio assim que o computador liga.";
  $("#admin-note").textContent = s.admin
    ? "Aberto como administrador: lendo todos os sensores."
    : "Necessário para a temperatura da CPU e a velocidade das fans.";
  $("#btn-admin").style.display = s.admin ? "none" : "";
  renderTrayList(s);
  renderSources(s);
  const pw = s.pawnio || {};
  const pbtn = $("#btn-pawnio");
  pbtn.style.display = pw.installed ? "none" : "";
  pbtn.disabled = pw.state === "installing";
  pbtn.textContent = pw.state === "installing" ? "Instalando…" : "Instalar";
  $("#pawnio-note").textContent = pw.installed
    ? "Instalado."
    : pw.message || "Necessário para a temperatura da CPU, tensões e fans. Instala pelo winget, com um clique.";
  const ta = $("#set-temp_alert");
  if (document.activeElement !== ta) ta.value = s.settings.temp_alert;
  $("#out-temp").textContent = Number(ta.value) ? `${ta.value} °C` : "desligado";
  $("#providers").innerHTML = s.providers
    .map((p) => `<div class="prov ${p.ok ? "ok" : ""}"><span class="dot"></span><span><b>${esc(p.name)}</b> — ${esc(p.ok ? p.message || "funcionando" : p.message)}</span></div>`)
    .join("");
}

let catalog = null;
async function renderGlyphs(s) {
  if (!catalog) {
    catalog = await api.glyph_catalog();
  }
  const box = $("#glyph-list");
  const rows = s.devices.map((d) => {
    const opts = (catalog[d.kind] || catalog.other || [])
      .map((o) => `<button class="glyph-opt ${o.id === d.glyph ? "on" : ""}" title="${esc(o.name)}" data-glyph="${esc(o.id)}" data-dev="${esc(d.id)}">
        <img alt="" src="data:image/png;base64,${o.png}"></button>`)
      .join("");
    return `<div class="glyph-row"><span class="gname">${esc(d.name)}</span><span class="glyph-opts">${opts}</span></div>`;
  });
  const html = rows.join("") || `<p class="card-note">Nenhum periférico encontrado ainda.</p>`;
  if (box.dataset.html !== html) {
    box.innerHTML = html;
    box.dataset.html = html;
  }
}

// ---------------------------------------------------------------- histórico
let histKey = null;
let histRange = null;
const RANGES = {
  bat: [["24 h", 86400], ["7 dias", 604800]],
  sensor: [["15 min", 900], ["1 h", 3600], ["2 h", 7200]],
};

function renderHistList(s) {
  const items = [`<div class="hg">Periféricos</div>`];
  for (const d of s.devices) {
    const k = "bat:" + d.id;
    items.push(`<button class="hist-item ${k === histKey ? "on" : ""}" data-hist="${esc(k)}"><span>${esc(d.name)}</span><span>${d.percentage ?? "—"}${d.percentage != null ? "%" : ""}</span></button>`);
  }
  let last = "";
  for (const r of s.sensors) {
    if (r.group !== last) {
      items.push(`<div class="hg">${esc(GROUP_TITLE[r.group] || r.group)}</div>`);
      last = r.group;
    }
    items.push(`<button class="hist-item ${r.id === histKey ? "on" : ""}" data-hist="${esc(r.id)}"><span>${esc(r.label)}</span><span>${fmtVal(r)}</span></button>`);
  }
  const html = items.join("");
  const box = $("#hist-list");
  if (box.dataset.html !== html) {
    const top = box.scrollTop;
    box.innerHTML = html;
    box.dataset.html = html;
    box.scrollTop = top;
  }
}

function histMeta(key) {
  if (!state) return null;
  if (key.startsWith("bat:")) {
    const d = state.devices.find((x) => "bat:" + x.id === key);
    return d ? { title: d.name, sub: "Bateria", unit: "%", min: 0, max: 100, kind: "bat" } : null;
  }
  const r = state.sensors.find((x) => x.id === key);
  if (!r) return null;
  const pct = r.unit === "%";
  return { title: `${GROUP_TITLE[r.group] || ""} · ${r.label}`, sub: r.source || "", unit: r.unit, min: pct ? 0 : null, max: pct ? 100 : null, kind: "sensor" };
}

async function drawHistory() {
  if (!histKey) return;
  const meta = histMeta(histKey);
  if (!meta) return;
  const ranges = RANGES[meta.kind];
  if (!ranges.some(([, sec]) => sec === histRange)) histRange = ranges[0][1];
  $("#hist-title").textContent = meta.title;
  $("#hist-sub").textContent = meta.sub;
  $("#hist-range").innerHTML = ranges.map(([l, sec]) => `<button class="${sec === histRange ? "on" : ""}" data-range="${sec}">${l}</button>`).join("");
  const res = await api.history(histKey, histRange);
  const pts = res.points || [];
  const box = $("#hist-chart");
  if (pts.length < 2) {
    box.innerHTML = `<div class="hist-empty">Ainda juntando dados${meta.kind === "bat" ? " (um ponto a cada 5 min ou quando a bateria muda)" : " (um ponto a cada 10 s)"}.</div>`;
    return;
  }
  const W = 800, H = 340, L = 44, R = 10, T = 10, B = 26;
  const now = Date.now() / 1000;
  const t0 = now - histRange;
  const vals = pts.map((p) => p[1]);
  let lo = meta.min ?? Math.min(...vals);
  let hi = meta.max ?? Math.max(...vals);
  if (meta.min == null) { const pad = (hi - lo) * 0.15 || 1; lo = Math.max(0, lo - pad); hi += pad; }
  const x = (t) => L + ((t - t0) / histRange) * (W - L - R);
  const y = (v) => T + (1 - (v - lo) / (hi - lo || 1)) * (H - T - B);
  const line = pts.map((p, i) => `${i ? "L" : "M"}${x(p[0]).toFixed(1)},${y(p[1]).toFixed(1)}`).join("");
  const area = `${line}L${x(pts[pts.length - 1][0]).toFixed(1)},${H - B}L${x(pts[0][0]).toFixed(1)},${H - B}Z`;
  const grid = [];
  for (let i = 0; i <= 4; i++) {
    const v = lo + ((hi - lo) * i) / 4;
    const yy = y(v);
    grid.push(`<line x1="${L}" x2="${W - R}" y1="${yy}" y2="${yy}"/><text x="${L - 6}" y="${yy + 4}" text-anchor="end">${v >= 100 ? Math.round(v) : +v.toFixed(v < 10 ? 1 : 0)}</text>`);
  }
  for (let i = 0; i <= 4; i++) {
    const t = t0 + (histRange * i) / 4;
    const d = new Date(t * 1000);
    const label = histRange > 86400 ? d.toLocaleDateString("pt-BR", { day: "2-digit", month: "2-digit" }) : d.toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit" });
    grid.push(`<text x="${x(t)}" y="${H - 6}" text-anchor="${i === 0 ? "start" : i === 4 ? "end" : "middle"}">${label}</text>`);
  }
  box.innerHTML = `<svg viewBox="0 0 ${W} ${H}" preserveAspectRatio="none">
    <defs><linearGradient id="hist-fill" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#00c2ff" stop-opacity=".28"/><stop offset="1" stop-color="#00c2ff" stop-opacity="0"/></linearGradient></defs>
    <g class="grid">${grid.join("")}</g><path class="area" d="${area}"/><path class="line" d="${line}"/></svg>`;
}

function updateButtons(u, big) {
  if (u.state === "downloading" || u.state === "installing")
    return `<span class="bar-dl"><i></i></span><small>${u.state === "downloading" ? "Baixando..." : "Instalando, o app vai fechar e abrir de novo..."}</small>`;
  if (u.available) {
    const main = u.installable
      ? `<button class="primary" data-upd="install">Atualizar agora</button>`
      : `<button class="primary" data-url="${esc(u.url)}">Baixar na página</button>`;
    return `${main}<button class="ghost" data-url="${esc(u.url)}">Ver novidades</button>`;
  }
  return big ? "" : `<button class="ghost" data-upd="check" ${u.state === "checking" ? "disabled" : ""}>${u.state === "checking" ? "Procurando..." : "Procurar agora"}</button>`;
}

function renderUpdate(s) {
  const u = s.update || {};
  const busy = u.state === "downloading" || u.state === "installing";
  $("#update-banner").innerHTML = u.available || busy
    ? `<div class="update"><span><b>Versão ${esc(u.version)} disponível.</b> Você está na ${esc(s.app.version)}.${u.error ? ` <span class="err">${esc(u.error)}</span>` : ""}</span>
       <span class="actions">${updateButtons(u, true)}</span></div>`
    : "";
  if (!u.enabled) {
    $("#upd-title").textContent = `Versão ${s.app.version}`;
    $("#upd-note").textContent = "Procura de atualizações desligada.";
    $("#upd-actions").innerHTML = "";
    return;
  }
  $("#upd-title").textContent = `Versão ${s.app.version}`;
  let note = "Procura nas Releases do GitHub.";
  if (u.error) note = u.error;
  else if (u.available) note = `A versão ${u.version} está disponível.` + (u.installable ? "" : " Nesta cópia (portátil), baixe pela página.");
  else if (u.checked) note = "Você está na versão mais nova.";
  $("#upd-note").textContent = note;
  $("#upd-actions").innerHTML = updateButtons(u, false);
}

function renderTrayList(s) {
  const box = $("#tray-list");
  const rows = [`<div class="tray-group">Periféricos</div>`];
  for (const d of s.devices) {
    rows.push(`<label class="tray-item" data-tray="device" data-id="${esc(d.id)}">
      <span class="ti">${svg(d.kind in ICON ? d.kind : "other")}</span>
      <span class="tn"><b>${esc(d.name)}</b><small>${d.online && d.percentage != null ? d.percentage + "%" : "desligado"}${d.source === "bluetooth" ? " · Bluetooth" : ""}</small></span>
      <input type="checkbox" class="switch" ${d.hidden ? "" : "checked"}></label>`);
  }
  if (!s.devices.length) rows.push(`<p class="card-note">Nenhum periférico encontrado ainda.</p>`);
  let last = "";
  for (const r of s.sensors) {
    if (r.group !== last) {
      rows.push(`<div class="tray-group">${esc(GROUP_TITLE[r.group] || r.group)}</div>`);
      last = r.group;
    }
    const icon = GROUPS.find((g) => g.key === r.group)?.icon || "sys";
    rows.push(`<label class="tray-item" data-tray="sensor" data-id="${esc(r.id)}">
      <span class="ti">${svg(icon)}</span>
      <span class="tn"><b>${esc(r.label)}</b><small>${fmtVal(r)}</small></span>
      <input type="checkbox" class="switch" ${r.pinned ? "checked" : ""}></label>`);
  }
  box.innerHTML = rows.join("");
}

function renderSources(s) {
  const box = $("#sources-list");
  box.innerHTML = (s.sources || [])
    .map((src) => `<label class="src" data-source="${esc(src.id)}"><span><b>${esc(src.name)}</b><small>${esc(src.desc)}</small>
      <span class="st ${src.enabled && src.ok ? "ok" : ""}"><i></i>${esc(src.status)}</span></span>
      <input type="checkbox" class="switch" ${src.enabled ? "checked" : ""}></label>`)
    .join("");
}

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
for (const key of ["notify_low", "notify_full", "auto_pawnio", "check_updates", "always_admin", "show_ring", "show_number"]) $(`#set-${key}`).addEventListener("change", (e) => call("set_setting", key, e.target.checked));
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
