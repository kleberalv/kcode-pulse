"use strict";
// Aba Configurações: opções, desenhos, o que vai para a bandeja, fontes e atualizações.

// ---------------------------------------------------------------- configurações
function renderSettings(s) {
  const ut = $("#set-ui_theme");
  if (document.activeElement !== ut) ut.value = s.settings.ui_theme || "auto";
  if ((s.settings.ui_theme || "auto") !== uiTheme) applyTheme(s.settings.ui_theme);
  for (const key of ["theme", "badge_corner"]) {
    const el = $(`#set-${key}`);
    if (document.activeElement !== el) el.value = s.settings[key];
  }
  for (const key of ["notify_low", "notify_full", "auto_pawnio", "check_updates", "always_admin", "show_ring", "show_number", "round_full"]) $(`#set-${key}`).checked = !!s.settings[key];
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
  const kinds = s.kinds || [];
  const rows = s.devices.map((d) => {
    const opts = (catalog[d.kind] || catalog.other || [])
      .map((o) => `<button class="glyph-opt ${o.id === d.glyph ? "on" : ""}" title="${esc(o.name)}" data-glyph="${esc(o.id)}" data-dev="${esc(d.id)}">
        <img alt="" src="data:image/png;base64,${o.png}"></button>`)
      .join("");
    const auto = kinds.find((k) => k.id === d.kind_auto);
    const kindOpts = [`<option value="auto" ${d.kind === d.kind_auto ? "selected" : ""}>Automático (${esc(auto ? auto.name : d.kind_auto)})</option>`]
      .concat(kinds.map((k) => `<option value="${esc(k.id)}" ${d.kind !== d.kind_auto && k.id === d.kind ? "selected" : ""}>${esc(k.name)}</option>`))
      .join("");
    const custom = d.name !== d.original_name;
    return `<div class="glyph-row" data-row="${esc(d.id)}">
      <span class="gedit">
        <input class="gname-in" id="nm-${esc(d.id)}" data-name-dev="${esc(d.id)}" maxlength="40" value="${esc(custom ? d.name : "")}"
          placeholder="${esc(d.original_name)}" title="Nome no KCode Pulse (vazio = ${esc(d.original_name)})">
        <select class="gkind" data-kind-dev="${esc(d.id)}" title="Tipo do aparelho">${kindOpts}</select>
      </span>
      <span class="glyph-opts">${opts}</span></div>`;
  });
  const html = rows.join("") || `<p class="card-note">Nenhum periférico encontrado ainda.</p>`;
  // não redesenha enquanto a pessoa digita um nome (perderia o que está sendo escrito)
  if (box.contains(document.activeElement) && document.activeElement.matches(".gname-in")) return;
  if (box.dataset.html !== html) {
    box.innerHTML = html;
    box.dataset.html = html;
  }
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

// abre Configurações já no nome do aparelho (botão de lápis no card)
function editDevice(id) {
  showTab("settings");
  const input = document.getElementById(`nm-${id}`);
  if (!input) return;
  input.closest(".glyph-row").scrollIntoView({ block: "center", behavior: "smooth" });
  input.focus();
  input.select();
}

function saveName(input) {
  const dev = input.dataset.nameDev;
  if (input.dataset.saved === input.value) return;
  input.dataset.saved = input.value;
  call("set_name", dev, input.value);
}
