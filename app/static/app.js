(function () {
  "use strict";

  var state = {
    city: "all",
    leads: [],
    selectedId: null,
    selectedLead: null,
    pitches: null,
    pitchMode: "photo",
    frameMode: "desktop",
  };

  var VERTICAL_LABELS = {
    autopartes: "Autopartes y Repuestos",
    ferreteria: "Ferretería",
    restaurante: "Restaurante / Café",
    servicios: "Servicios / Taller / Salud",
    comercio: "Comercio Local",
  };

  var STYLE_LABELS = {
    editorial_poster: "Editorial Poster",
    gallery_split: "Galería Split",
    noir_atelier: "Noir Atelier",
    daylight_press: "Daylight Press",
  };

  var STATUS_OPTIONS = [
    ["nuevo", "Nuevo"],
    ["demo_lista", "Demo lista"],
    ["captura_lista", "Captura lista"],
    ["contactado", "Contactado"],
    ["respondio", "Respondió"],
    ["cerrado", "Cerrado"],
    ["descartado", "Descartado"],
  ];

  function $(id) {
    return document.getElementById(id);
  }

  function showToast(msg) {
    var el = $("crm-toast");
    if (!el) return;
    el.textContent = msg;
    el.hidden = false;
    window.clearTimeout(showToast._t);
    showToast._t = window.setTimeout(function () { el.hidden = true; }, 4500);
  }

  async function api(url, opts) {
    var resp = await fetch(url, opts || {});
    var data = await resp.json().catch(function () { return {}; });
    if (!resp.ok) {
      throw new Error(data.detail || "Error HTTP " + resp.status);
    }
    return data;
  }

  function renderStats(stats) {
    if (!stats) return;
    $("kpi-total").textContent = String(stats.total || 0);
    $("kpi-hot").textContent = String(stats.hot_prospects || 0);
    $("kpi-demos").textContent = String(stats.demos_ready || 0);
    $("kpi-vercel").textContent = String(stats.deployed_vercel || 0);
    $("kpi-pipeline").textContent = (stats.contacted || 0) + " / " + (stats.closed || 0);
    var agPill = $("ag-queue-pill");
    if (agPill) {
      agPill.textContent = "Cola Antigravity: " + String(stats.antigravity_queued || 0);
    }
  }

  function formatPhoneBadge(lead) {
    if (lead.whatsapp_e164 && lead.is_mobile_whatsapp) {
      var p = lead.whatsapp_e164;
      return { text: "WhatsApp +58 " + p.slice(2, 5) + "-" + p.slice(5), isWa: true };
    }
    if (lead.phone_raw) {
      return { text: "Fijo / Tel: " + lead.phone_raw, isWa: false };
    }
    return { text: "Sin teléfono", isWa: false };
  }

  function formatStyleLabel(lead) {
    if (!lead.design_style) return "Sin diseño";
    return STYLE_LABELS[lead.design_style] || lead.design_style;
  }

  function setIframeUrl(url) {
    var box = $("insp-live-preview");
    var frame = $("insp-live-frame");
    if (!box || !frame) return;
    if (!url) {
      box.hidden = true;
      frame.src = "about:blank";
      return;
    }
    box.hidden = false;
    var sep = url.indexOf("?") === -1 ? "?" : "&";
    frame.src = url + sep + "_ts=" + Date.now();
  }

  function renderLeads() {
    var container = $("leads-list");
    container.innerHTML = "";

    if (!state.leads.length) {
      var empty = document.createElement("div");
      empty.className = "inspector-empty";
      empty.innerHTML = "<h2>Sin negocios en este filtro</h2><p>Usa <strong>Buscar Negocios Reales</strong> o pulsa <strong>Cargar 3 Ejemplos</strong> para probar el flujo completo.</p>";
      container.appendChild(empty);
      return;
    }

    state.leads.forEach(function (lead) {
      var card = document.createElement("article");
      card.className = "lead-card" + (lead.id === state.selectedId ? " is-selected" : "");
      card.setAttribute("data-lead-id", String(lead.id));

      var top = document.createElement("div");
      top.className = "lead-top";

      var info = document.createElement("div");
      var title = document.createElement("h3");
      title.className = "lead-name";
      title.textContent = lead.name;
      var sub = document.createElement("p");
      sub.className = "lead-sub";
      sub.textContent = lead.city_label + " · " + (lead.address || "Dirección por completar");
      info.appendChild(title);
      info.appendChild(sub);

      var badges = document.createElement("div");
      badges.className = "badge-row";

      var bVert = document.createElement("span");
      bVert.className = "badge";
      bVert.textContent = VERTICAL_LABELS[lead.vertical] || lead.vertical;
      badges.appendChild(bVert);

      if (lead.build_mode === "antigravity_bespoke") {
        var bAg = document.createElement("span");
        bAg.className = "badge badge-wa";
        bAg.textContent = "Hecha por Antigravity";
        badges.appendChild(bAg);
      } else if (lead.build_mode === "antigravity_queued") {
        var bQ = document.createElement("span");
        bQ.className = "badge badge-queue";
        bQ.textContent = "En Cola Antigravity";
        badges.appendChild(bQ);
      } else if (lead.design_version > 0) {
        var bVer = document.createElement("span");
        bVer.className = "badge";
        bVer.textContent = "v" + lead.design_version + " · " + formatStyleLabel(lead);
        badges.appendChild(bVer);
      }

      var ph = formatPhoneBadge(lead);
      var bPhone = document.createElement("span");
      bPhone.className = "badge" + (ph.isWa ? " badge-wa" : "");
      bPhone.textContent = ph.text;
      badges.appendChild(bPhone);

      if (lead.vercel_url) {
        var bVercel = document.createElement("span");
        bVercel.className = "badge badge-wa";
        bVercel.textContent = "Vercel OK";
        badges.appendChild(bVercel);
      }

      top.appendChild(info);
      top.appendChild(badges);

      var bottom = document.createElement("div");
      bottom.className = "lead-bottom";

      var statusSel = document.createElement("select");
      statusSel.className = "status-select";
      statusSel.setAttribute("aria-label", "Etapa de " + lead.name);
      STATUS_OPTIONS.forEach(function (pair) {
        var opt = document.createElement("option");
        opt.value = pair[0];
        opt.textContent = pair[1];
        if (lead.status === pair[0]) opt.selected = true;
        statusSel.appendChild(opt);
      });
      statusSel.addEventListener("click", function (ev) { ev.stopPropagation(); });
      statusSel.addEventListener("change", async function () {
        try {
          var res = await api("/api/leads/" + lead.id, {
            method: "PATCH",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ status: statusSel.value }),
          });
          renderStats(res.stats);
          await loadLeads(lead.id);
          showToast("Estado actualizado.");
        } catch (err) {
          showToast(err.message);
        }
      });

      var actions = document.createElement("div");
      actions.className = "lead-actions";

      var genBtn = document.createElement("button");
      genBtn.type = "button";
      genBtn.className = "btn-primary";
      genBtn.textContent = lead.demo_local_url ? "Regenerar Web" : "Generar Web";
      genBtn.addEventListener("click", function (ev) {
        ev.stopPropagation();
        triggerGenerateDemo(lead.id, genBtn);
      });
      actions.appendChild(genBtn);

      if (lead.demo_local_url) {
        var openA = document.createElement("a");
        openA.className = "btn-secondary";
        openA.href = lead.demo_local_url;
        openA.target = "_blank";
        openA.rel = "noopener noreferrer";
        openA.textContent = "Ver Demo";
        openA.addEventListener("click", function (ev) { ev.stopPropagation(); });
        actions.appendChild(openA);
      }

      bottom.appendChild(statusSel);
      bottom.appendChild(actions);

      card.appendChild(top);
      card.appendChild(bottom);
      card.addEventListener("click", function () {
        selectLead(lead.id);
      });

      container.appendChild(card);
    });
  }

  function updateWhatsAppLinks() {
    var lead = state.selectedLead;
    if (!lead) return;
    var pitchMsg = $("insp-pitch-text").value || "";
    var pitchBtn = $("open-wa-pitch-btn");
    if (lead.whatsapp_e164 && lead.is_mobile_whatsapp) {
      pitchBtn.href = "https://wa.me/" + encodeURIComponent(lead.whatsapp_e164) + "?text=" + encodeURIComponent(pitchMsg);
      pitchBtn.classList.remove("is-disabled");
      pitchBtn.removeAttribute("aria-disabled");
    } else {
      pitchBtn.href = "#";
      pitchBtn.setAttribute("aria-disabled", "true");
    }

    var replyMsg = $("copilot-reply-text").value || "";
    var replyBtn = $("open-wa-reply-btn");
    if (lead.whatsapp_e164 && lead.is_mobile_whatsapp) {
      replyBtn.href = "https://wa.me/" + encodeURIComponent(lead.whatsapp_e164) + "?text=" + encodeURIComponent(replyMsg);
    } else {
      replyBtn.href = "#";
    }
  }

  function renderInspector(lead, pitches) {
    if (!lead) {
      $("inspector-empty").hidden = false;
      $("inspector-content").hidden = true;
      return;
    }

    state.selectedLead = lead;
    state.pitches = pitches;
    $("inspector-empty").hidden = true;
    $("inspector-content").hidden = false;

    $("insp-name").textContent = lead.name;
    $("insp-address").textContent = lead.city_label + " · " + (lead.address || "Sin dirección detallada");

    var badges = $("insp-badges");
    badges.innerHTML = "";
    [
      VERTICAL_LABELS[lead.vertical] || lead.vertical,
      lead.sub_category || "Local",
      "Fuente: " + lead.source,
    ].forEach(function (txt) {
      var sp = document.createElement("span");
      sp.className = "badge";
      sp.textContent = txt;
      badges.appendChild(sp);
    });

    $("insp-phone-input").value = lead.phone_raw || "";
    $("insp-version-badge").textContent = "v" + String(lead.design_version || 0);
    $("insp-style-badge").textContent = formatStyleLabel(lead);
    $("insp-demo-status").textContent = lead.demo_local_url ? "Demo lista" : "Sin generar";

    var buildBadge = $("insp-build-badge");
    buildBadge.className = "tag-subtle";
    if (lead.build_mode === "antigravity_bespoke") {
      buildBadge.textContent = "Hecha por Antigravity";
      buildBadge.className = "badge badge-wa";
    } else if (lead.build_mode === "antigravity_queued") {
      buildBadge.textContent = "En Cola Antigravity";
      buildBadge.className = "badge badge-queue";
    } else if (lead.build_mode === "instant") {
      buildBadge.textContent = "Demo Instantáneo";
    } else {
      buildBadge.textContent = "Sin diseño";
    }

    $("ag-brief-input").value = lead.design_brief || "";
    if (lead.build_mode === "antigravity_queued") {
      $("ag-command-box").hidden = false;
      $("ag-command-text").value =
        "Construye la web artesanal pendiente en web-agency-studio/data/antigravity_design_queue.json " +
        "para #" + lead.id + " (" + lead.name + ") usando /design-taste-frontend /ui-styling /ui-ux-pro-max " +
        "/agency-ui-designer y publícala en /api/leads/" + lead.id + "/mark-antigravity-ready";
    } else {
      $("ag-command-box").hidden = true;
    }

    var openDemoLink = $("insp-open-demo-link");
    if (lead.demo_local_url) {
      openDemoLink.href = lead.demo_local_url;
      openDemoLink.hidden = false;
      setIframeUrl(lead.demo_local_url);
    } else {
      openDemoLink.hidden = true;
      setIframeUrl(null);
    }

    var vercelBox = $("insp-vercel-box");
    vercelBox.innerHTML = "";
    if (lead.vercel_url && /^https?:\/\//i.test(lead.vercel_url)) {
      vercelBox.hidden = false;
      vercelBox.appendChild(document.createTextNode("URL Pública Vercel: "));
      var vLink = document.createElement("a");
      vLink.href = lead.vercel_url;
      vLink.target = "_blank";
      vLink.rel = "noopener noreferrer";
      vLink.textContent = lead.vercel_url;
      vercelBox.appendChild(vLink);
    } else {
      vercelBox.hidden = true;
    }

    var thumbs = $("insp-thumbs");
    if (lead.screenshot_desktop && lead.screenshot_mobile) {
      thumbs.hidden = false;
      var ts = "?v=" + Date.now();
      $("thumb-desktop-img").src = lead.screenshot_desktop + ts;
      $("thumb-desktop-link").href = lead.screenshot_desktop;
      $("thumb-mobile-img").src = lead.screenshot_mobile + ts;
      $("thumb-mobile-link").href = lead.screenshot_mobile;
    } else {
      thumbs.hidden = true;
    }

    var roleMap = {
      DUENO: "Dueño / Decisor",
      ENCARGADO: "Encargado / Admin",
      EMPLEADO: "Empleado / Atención",
      DESCONOCIDO: "Por Confirmar",
    };
    $("insp-role-badge").textContent = roleMap[lead.detected_role] || "Por Confirmar";

    if (pitches) {
      $("insp-pitch-text").value = state.pitchMode === "link"
        ? pitches.direct_link_pitch_es
        : pitches.recommended_with_photo_es;
    }
    updateWhatsAppLinks();
  }

  async function selectLead(leadId) {
    state.selectedId = leadId;
    renderLeads();
    try {
      var price = Number($("insp-price-input").value || 35);
      var data = await api("/api/leads/" + leadId + "?offer_price_usd=" + price);
      $("copilot-result-box").hidden = true;
      renderInspector(data.lead, data.pitches);
    } catch (err) {
      showToast(err.message);
    }
  }

  async function loadLeads(keepSelectionId) {
    var params = new URLSearchParams();
    params.set("city", state.city);
    params.set("vertical", $("filter-vertical").value);
    params.set("status", $("filter-status").value);
    params.set("only_whatsapp", String($("filter-only-wa").checked));
    params.set("q", $("filter-search").value || "");

    var data = await api("/api/leads?" + params.toString());
    state.leads = data.leads || [];
    renderStats(data.stats);
    renderLeads();

    var targetId = keepSelectionId || state.selectedId;
    if (targetId && state.leads.some(function (x) { return x.id === targetId; })) {
      await selectLead(targetId);
    } else if (state.leads.length && !state.selectedId) {
      await selectLead(state.leads[0].id);
    }
  }

  async function triggerGenerateDemo(leadId, sourceBtn) {
    var inspBtn = $("insp-generate-btn");
    var origText = sourceBtn ? sourceBtn.textContent : "";
    if (sourceBtn) {
      sourceBtn.disabled = true;
      sourceBtn.textContent = "Regenerando...";
    }
    if (inspBtn && inspBtn !== sourceBtn) {
      inspBtn.disabled = true;
    }

    try {
      var price = Number($("insp-price-input").value || 35);
      var stylePreset = ($("insp-style-select") || {}).value || "auto";
      var res = await api("/api/leads/" + leadId + "/generate-demo", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          offer_price_usd: price,
          style_preset: stylePreset,
          rotate_style: stylePreset === "auto",
        }),
      });
      renderStats(res.stats);
      state.selectedId = leadId;
      await loadLeads(leadId);
      renderInspector(res.lead, res.pitches);
      showToast(
        "Diseño v" + res.design_version + " (" + res.design_style_label + ") generado en vivo."
      );
    } catch (err) {
      showToast(err.message);
    } finally {
      if (sourceBtn) {
        sourceBtn.disabled = false;
        sourceBtn.textContent = origText;
      }
      if (inspBtn) {
        inspBtn.disabled = false;
        inspBtn.textContent = "Generar / Regenerar Nuevo Diseño";
      }
    }
  }

  async function loadHealth() {
    try {
      var data = await api("/api/health");
      renderStats(data.stats);
      var pill = $("vercel-status-pill");
      if (data.vercel && data.vercel.ready) {
        pill.textContent = "Vercel: Conectado (" + data.vercel.mode + ")";
      } else {
        pill.textContent = "Vercel: Pendiente Sign-in";
      }
    } catch (e) {}
  }

  // Event Wiring
  $("theme-toggle").addEventListener("click", function () {
    var root = document.documentElement;
    var next = root.classList.contains("dark") ? "light" : "dark";
    root.classList.remove("dark", "light");
    root.classList.add(next);
    try { localStorage.setItem("studio_crm_theme", next); } catch (e) {}
  });

  $("preview-desktop-btn").addEventListener("click", function () {
    state.frameMode = "desktop";
    $("preview-desktop-btn").classList.add("is-active");
    $("preview-mobile-btn").classList.remove("is-active");
    $("insp-iframe-stage").classList.remove("is-mobile");
  });

  $("preview-mobile-btn").addEventListener("click", function () {
    state.frameMode = "mobile";
    $("preview-mobile-btn").classList.add("is-active");
    $("preview-desktop-btn").classList.remove("is-active");
    $("insp-iframe-stage").classList.add("is-mobile");
  });

  document.querySelectorAll(".city-pill").forEach(function (btn) {
    btn.addEventListener("click", function () {
      state.city = btn.getAttribute("data-city") || "all";
      document.querySelectorAll(".city-pill").forEach(function (b) { b.classList.remove("is-active"); });
      btn.classList.add("is-active");
      if (state.city !== "all") {
        $("prospect-city").value = state.city;
      }
      loadLeads();
    });
  });

  $("prospect-form").addEventListener("submit", async function (ev) {
    ev.preventDefault();
    var btn = $("run-prospect-btn");
    var banner = $("prospect-feedback");
    btn.disabled = true;
    banner.hidden = false;
    banner.textContent = "Consultando directorios abiertos en Venezuela...";

    try {
      var res = await api("/api/prospect/search", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          city: $("prospect-city").value,
          vertical: $("prospect-vertical").value,
          only_without_website: $("prospect-no-web").checked,
          limit: 40,
        }),
      });
      banner.textContent =
        "Encontrados " + res.found + " negocios (" + res.inserted + " nuevos, " +
        res.with_whatsapp + " con WhatsApp +58, " + res.skipped_with_website +
        " omitidos por tener web). Fuentes: " + (res.sources_used.join(", ") || "ninguna") +
        (res.warnings.length ? " | Avisos: " + res.warnings.slice(0, 2).join("; ") : "");
      await loadLeads(res.leads && res.leads[0] ? res.leads[0].id : null);
    } catch (err) {
      banner.textContent = "Error buscando negocios: " + err.message;
    } finally {
      btn.disabled = false;
    }
  });

  $("seed-examples-btn").addEventListener("click", async function () {
    try {
      var res = await api("/api/prospect/seed-examples", { method: "POST" });
      renderStats(res.stats);
      await loadLeads(res.leads && res.leads[0] ? res.leads[0].id : null);
      showToast("Cargados 3 ejemplos listos (Maracaibo, Valencia, Ciudad Bolívar).");
    } catch (err) {
      showToast(err.message);
    }
  });

  ["filter-vertical", "filter-status", "filter-only-wa"].forEach(function (id) {
    $(id).addEventListener("change", function () { loadLeads(); });
  });
  $("filter-search").addEventListener("input", function () { loadLeads(); });

  $("insp-generate-btn").addEventListener("click", function () {
    if (state.selectedId) triggerGenerateDemo(state.selectedId, $("insp-generate-btn"));
  });

  $("ag-request-btn").addEventListener("click", async function () {
    if (!state.selectedId) return;
    var btn = $("ag-request-btn");
    btn.disabled = true;
    try {
      var res = await api("/api/leads/" + state.selectedId + "/request-antigravity", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          design_brief: $("ag-brief-input").value || "",
          offer_price_usd: Number($("insp-price-input").value || 35),
        }),
      });
      renderStats(res.stats);
      $("ag-command-box").hidden = false;
      $("ag-command-text").value = res.antigravity_command;
      await loadLeads(state.selectedId);
      showToast("Lead enviado a la Cola de Antigravity. Pega el comando en el chat.");
    } catch (err) {
      showToast(err.message);
    } finally {
      btn.disabled = false;
    }
  });

  $("copy-ag-cmd-btn").addEventListener("click", function () {
    navigator.clipboard.writeText($("ag-command-text").value || "").then(function () {
      showToast("Comando copiado. Pégalo aquí en el chat con Antigravity.");
    });
  });

  $("insp-save-phone-btn").addEventListener("click", async function () {
    if (!state.selectedId) return;
    try {
      var res = await api("/api/leads/" + state.selectedId + "?offer_price_usd=" + Number($("insp-price-input").value || 35), {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ phone_raw: $("insp-phone-input").value }),
      });
      renderStats(res.stats);
      renderInspector(res.lead, res.pitches);
      await loadLeads(state.selectedId);
      showToast("Teléfono venezolano normalizado y guardado.");
    } catch (err) {
      showToast(err.message);
    }
  });

  $("insp-capture-btn").addEventListener("click", async function () {
    if (!state.selectedId) return;
    var btn = $("insp-capture-btn");
    btn.disabled = true;
    btn.textContent = "Capturando...";
    try {
      var res = await api("/api/leads/" + state.selectedId + "/capture", { method: "POST" });
      if (res.ok && res.lead) {
        renderInspector(res.lead, state.pitches);
        await loadLeads(state.selectedId);
      }
      showToast(res.message);
    } catch (err) {
      showToast(err.message);
    } finally {
      btn.disabled = false;
      btn.textContent = "Capturar Fotos";
    }
  });

  $("insp-deploy-btn").addEventListener("click", async function () {
    if (!state.selectedId) return;
    var btn = $("insp-deploy-btn");
    btn.disabled = true;
    btn.textContent = "Publicando...";
    try {
      var res = await api("/api/leads/" + state.selectedId + "/deploy", { method: "POST" });
      var box = $("insp-vercel-box");
      box.hidden = false;
      box.innerHTML = "";
      if (res.ok && res.vercel_url && /^https?:\/\//i.test(res.vercel_url)) {
        box.appendChild(document.createTextNode("Publicado en Vercel: "));
        var vLink = document.createElement("a");
        vLink.href = res.vercel_url;
        vLink.target = "_blank";
        vLink.rel = "noopener noreferrer";
        vLink.textContent = res.vercel_url;
        box.appendChild(vLink);
        if (res.lead) await loadLeads(res.lead.id);
      } else {
        box.textContent = res.message;
      }
      showToast(res.message);
    } catch (err) {
      showToast(err.message);
    } finally {
      btn.disabled = false;
      btn.textContent = "Publicar en Vercel";
    }
  });

  $("pitch-mode-photo").addEventListener("click", function () {
    state.pitchMode = "photo";
    $("pitch-mode-photo").classList.add("is-active");
    $("pitch-mode-link").classList.remove("is-active");
    if (state.pitches) $("insp-pitch-text").value = state.pitches.recommended_with_photo_es;
    updateWhatsAppLinks();
  });

  $("pitch-mode-link").addEventListener("click", function () {
    state.pitchMode = "link";
    $("pitch-mode-link").classList.add("is-active");
    $("pitch-mode-photo").classList.remove("is-active");
    if (state.pitches) $("insp-pitch-text").value = state.pitches.direct_link_pitch_es;
    updateWhatsAppLinks();
  });

  $("insp-pitch-text").addEventListener("input", updateWhatsAppLinks);
  $("copilot-reply-text").addEventListener("input", updateWhatsAppLinks);

  $("copy-pitch-btn").addEventListener("click", function () {
    navigator.clipboard.writeText($("insp-pitch-text").value || "").then(function () {
      showToast("Mensaje inicial copiado al portapapeles.");
    });
  });

  $("copy-reply-btn").addEventListener("click", function () {
    navigator.clipboard.writeText($("copilot-reply-text").value || "").then(function () {
      showToast("Respuesta copiada al portapapeles.");
    });
  });

  $("mark-contacted-btn").addEventListener("click", async function () {
    if (!state.selectedId) return;
    try {
      var res = await api("/api/leads/" + state.selectedId, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          status: "contactado",
          last_pitch_es: $("insp-pitch-text").value,
        }),
      });
      renderStats(res.stats);
      await loadLeads(state.selectedId);
      showToast("Lead marcado como contactado.");
    } catch (err) {
      showToast(err.message);
    }
  });

  $("analyze-reply-btn").addEventListener("click", async function () {
    if (!state.selectedId) return;
    var text = ($("reply-input-text").value || "").trim();
    if (!text) {
      showToast("Pega primero la respuesta que te envió el negocio por WhatsApp.");
      return;
    }
    try {
      var res = await api("/api/copilot/analyze-reply", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          lead_id: state.selectedId,
          reply_text: text,
          offer_price_usd: Number($("insp-price-input").value || 35),
        }),
      });
      $("copilot-result-box").hidden = false;
      $("copilot-role-label").textContent = "Rol detectado: " + res.role_label_es;
      $("copilot-confidence").textContent = "Confianza " + Math.round(res.confidence * 100) + "%";
      $("copilot-tip").textContent = "Estrategia: " + res.strategy_tip_es;
      $("copilot-next").textContent = "Siguiente paso: " + res.next_step_es;
      $("copilot-reply-text").value = res.recommended_reply_es;
      $("insp-role-badge").textContent = res.role_label_es;
      updateWhatsAppLinks();
      await loadLeads(state.selectedId);
    } catch (err) {
      showToast(err.message);
    }
  });

  $("export-brief-btn").addEventListener("click", async function () {
    if (!state.selectedId) return;
    try {
      var res = await api("/api/copilot/export-brief", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          lead_id: state.selectedId,
          offer_price_usd: Number($("insp-price-input").value || 35),
          extra_notes: $("reply-input-text").value || "",
        }),
      });
      showToast("Brief exportado: " + res.path);
    } catch (err) {
      showToast(err.message);
    }
  });

  $("insp-delete-btn").addEventListener("click", async function () {
    if (!state.selectedId) return;
    try {
      await api("/api/leads/" + state.selectedId, { method: "DELETE" });
      state.selectedId = null;
      state.selectedLead = null;
      renderInspector(null, null);
      await loadLeads();
      showToast("Negocio eliminado.");
    } catch (err) {
      showToast(err.message);
    }
  });

  function wireModal(openId, modalId, closeId) {
    var m = $(modalId);
    $(openId).addEventListener("click", function () { m.hidden = false; });
    $(closeId).addEventListener("click", function () { m.hidden = true; });
    m.addEventListener("click", function (ev) { if (ev.target === m) m.hidden = true; });
  }
  wireModal("open-manual-modal", "manual-modal", "close-manual-modal");
  wireModal("open-import-modal", "import-modal", "close-import-modal");

  document.addEventListener("keydown", function (ev) {
    if (ev.key === "Escape") {
      $("manual-modal").hidden = true;
      $("import-modal").hidden = true;
    }
  });

  $("manual-lead-form").addEventListener("submit", async function (ev) {
    ev.preventDefault();
    try {
      var v = $("m-vertical").value;
      var res = await api("/api/leads", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          name: $("m-name").value,
          city: $("m-city").value,
          vertical: v || null,
          phone_raw: $("m-phone").value,
          address: $("m-address").value,
          offer_price_usd: Number($("insp-price-input").value || 35),
        }),
      });
      $("manual-modal").hidden = true;
      $("manual-lead-form").reset();
      await loadLeads(res.lead.id);
      showToast("Lead agregado.");
    } catch (err) {
      showToast(err.message);
    }
  });

  $("import-lead-form").addEventListener("submit", async function (ev) {
    ev.preventDefault();
    try {
      var res = await api("/api/leads/import", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          default_city: $("imp-default-city").value,
          raw_lines: $("imp-raw-lines").value,
        }),
      });
      $("import-modal").hidden = true;
      $("import-lead-form").reset();
      await loadLeads();
      showToast("Importados " + res.inserted + " nuevos (" + res.updated + " actualizados).");
    } catch (err) {
      showToast(err.message);
    }
  });

  loadHealth();
  loadLeads();
})();
