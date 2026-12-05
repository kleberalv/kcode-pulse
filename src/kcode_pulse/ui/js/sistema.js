"use strict";
// Sensores do PC: resumo no topo e cards por grupo (CPU, placa de vídeo, memória...).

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
