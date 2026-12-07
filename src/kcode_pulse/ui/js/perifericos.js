"use strict";
// Cards dos periféricos (bateria, círculo colorido, tempo restante) e mini gráficos.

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
      $(".edit-btn", card).innerHTML = svg("pencil");
      $(".edit-btn", card).addEventListener("click", () => editDevice(d.id));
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
