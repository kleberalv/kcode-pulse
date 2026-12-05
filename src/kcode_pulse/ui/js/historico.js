"use strict";
// Aba Histórico: lista de séries e o gráfico grande.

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
