/* Console → Map zones: pick, rename, reshape, hide, reset, add or delete governorates and city zones. */
(function () {
  const box = document.getElementById("ze"); if (!box || !window.L) return;
  const D = box.dataset, AR = D.lang === "ar", $ = id => document.getElementById(id);
  const csrf = (document.cookie.match(/csrftoken=([^;]+)/) || [])[1] || (document.querySelector("[name=csrfmiddlewaretoken]") || {}).value || "";
  const esc = s => String(s == null ? "" : s).replace(/[&<>"']/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}[c]));
  const show = (id, on) => { $(id).style.display = on ? "" : "none"; };
  const nm = p => (AR && p.ar) ? p.ar : p.en;

  const street = L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {maxZoom: 19, referrerPolicy: "strict-origin-when-cross-origin", attribution: "© OpenStreetMap contributors"});
  const sat = L.tileLayer("https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}", {maxZoom: 19, attribution: "Imagery © Esri"});
  const map = L.map("zeMap", {layers: [street]}).setView([30.05, 31.3], 9);
  L.control.layers({"Map": street, "Satellite": sat}).addTo(map);
  map.pm.setGlobalOptions({allowSelfIntersection: false, snappable: true, snapDistance: 12});
  try { map.pm.setLang(AR ? "ar" : "en"); } catch (e) { /* language not bundled */ }

  let feats = [], current = null, layer = null, dirty = false, drawing = false;
  const context = L.layerGroup().addTo(map);           // the other zones, as outlines
  const ACC = "#0b6b5c", HI = "#d9774a";

  function load() { return fetch(D.data, {credentials: "same-origin"}).then(r => r.json()).then(j => { feats = j.features; renderList(); drawContext(); fitContext(); }); }

  /* ---- list ---- */
  function filtered() {
    const lev = $("zeLevel").value, gov = $("zeGov").value, q = $("zeQ").value.trim().toLowerCase(), ch = $("zeChanged").checked;
    return feats.filter(f => { const p = f.properties;
      return p.level === lev && (!gov || p.gov === gov || (lev === "gov" && p.en === gov)) && (!q || (p.en + " " + p.ar).toLowerCase().includes(q))
        && (!ch || p.changed || p.custom || p.hidden); });
  }
  function renderList() {
    const items = filtered();
    $("zeList").innerHTML = items.map(f => { const p = f.properties;
      return `<button type="button" class="ze-it${current && current.properties.id === p.id ? " on" : ""}" data-id="${p.id}"><b>${esc(nm(p))}</b>`
        + `<small>${esc(p.level === "zone" ? (AR && p.gov_ar ? p.gov_ar : p.gov) : "")}${p.custom ? " · ＋" : ""}${p.changed ? " · ✏" : ""}${p.hidden ? " · 🙈" : ""}</small></button>`; }).join("")
      || `<p class="small muted">${esc(D.tNone)}</p>`;
  }
  $("zeList").addEventListener("click", e => { const b = e.target.closest("[data-id]"); if (b) select(+b.dataset.id, true); });
  function fitContext() { const ls = context.getLayers(); if (ls.length) map.fitBounds(L.featureGroup(ls).getBounds(), {padding: [20, 20]}); }
  ["zeLevel", "zeGov", "zeChanged"].forEach(id => $(id).addEventListener("change", () => { renderList(); drawContext(); if (!current) fitContext(); }));
  $("zeQ").addEventListener("input", renderList);

  /* ---- context outlines (click one to select it) ---- */
  function drawContext() {
    context.clearLayers();
    filtered().forEach(f => {
      if (current && f.properties.id === current.properties.id) return;
      L.geoJSON(f, {style: {color: f.properties.hidden ? "#999" : ACC, weight: 1, fillOpacity: f.properties.hidden ? 0.02 : 0.08, dashArray: f.properties.hidden ? "4 4" : null}})
        .bindTooltip(esc(nm(f.properties)), {sticky: true}).on("click", () => { if (!drawing && !(layer && layer.pm && layer.pm.enabled())) select(f.properties.id, false); }).addTo(context);
    });
  }

  /* ---- select & edit ---- */
  function clearSel() { if (layer) { layer.pm && layer.pm.disable(); map.removeLayer(layer); } layer = null; current = null; dirty = false; $("zeForm").hidden = true; $("zeHint").textContent = ""; }
  function confirmLeave() { return !dirty || confirm(D.tUnsaved); }
  function select(id, fit) {
    if (!confirmLeave()) return;
    if (drawing) { map.pm.disableDraw(); drawing = false; }
    clearSel();
    current = feats.find(f => f.properties.id === id); if (!current) return;
    layer = L.geoJSON(current, {style: {color: HI, weight: 3, fillColor: HI, fillOpacity: 0.18}}).getLayers()[0].addTo(map);
    layer.on("pm:edit pm:vertexadded pm:vertexremoved pm:markerdragend", () => { dirty = true; });
    if (fit) map.fitBounds(layer.getBounds(), {padding: [30, 30], maxZoom: 14});
    fillForm(current.properties); renderList(); drawContext();
  }
  function fillForm(p) {
    $("zeForm").hidden = false; $("zeTitle").textContent = p.id ? nm(p) : D.tNew; $("zeEn").value = p.en || ""; $("zeAr").value = p.ar || "";
    $("zeHidden").checked = !!p.hidden; show("zeGovWrap", p.level !== "gov");
    if (p.gov) $("zeGovSel").value = p.gov; else if ($("zeGov").value) $("zeGovSel").value = $("zeGov").value;
    $("zeMeta").textContent = p.updated ? `${p.updated}${p.by ? " · " + p.by : ""}` : "";
    show("zeReset", p.id && !p.custom); show("zeDel", p.id && p.custom); $("zeMsg").textContent = "";
    $("zeEdit").textContent = "✏ " + $("zeEdit").textContent.replace(/^✏ /, "");
  }
  ["zeEn", "zeAr", "zeHidden", "zeGovSel"].forEach(id => $(id).addEventListener("input", () => { dirty = true; }));
  $("zeEdit").addEventListener("click", () => {
    if (!layer) return;
    if (layer.pm.enabled()) { layer.pm.disable(); $("zeHint").textContent = ""; }
    else { layer.pm.enable({allowSelfIntersection: false}); $("zeHint").textContent = D.tEdit; }
  });
  $("zeCancel").addEventListener("click", () => { dirty = false; const id = current && current.properties.id; clearSel(); if (id) select(id, false); else { renderList(); drawContext(); } });

  /* ---- new zone ---- */
  $("zeNew").addEventListener("click", () => {
    if (!confirmLeave()) return; clearSel(); drawing = true;
    map.pm.enableDraw("Polygon", {snappable: true, templineStyle: {color: HI}, hintlineStyle: {color: HI, dashArray: [5, 5]}, pathOptions: {color: HI, fillOpacity: 0.18}});
    $("zeHint").textContent = D.tDraw;
  });
  map.on("pm:create", e => {
    drawing = false; layer = e.layer; layer.setStyle({color: HI, weight: 3, fillColor: HI, fillOpacity: 0.18});
    current = {type: "Feature", properties: {id: null, level: $("zeLevel").value, en: "", ar: "", gov: $("zeGov").value, hidden: false, custom: true}};
    dirty = true; fillForm(current.properties); $("zeHint").textContent = ""; $("zeEn").focus();
    layer.on("pm:edit", () => { dirty = true; });
  });

  /* ---- save / reset / delete ---- */
  function post(body) {
    $("zeMsg").textContent = "…";
    return fetch(D.save, {method: "POST", credentials: "same-origin", headers: {"Content-Type": "application/json", "X-CSRFToken": csrf}, body: JSON.stringify(body)})
      .then(r => r.json()).then(j => {
        if (!j.ok) { $("zeMsg").textContent = `⚠ ${D.tErr} ${j.error || ""}`; return null; }
        dirty = false; $("zeMsg").textContent = "✓ " + D.tSaved; return j;
      }).catch(() => { $("zeMsg").textContent = `⚠ ${D.tErr}`; return null; });
  }
  function payload(action) {
    const geom = layer.toGeoJSON().geometry;
    return {action, id: current.properties.id, level: current.properties.level, en: $("zeEn").value, ar: $("zeAr").value,
            gov_en: $("zeGovSel").value, hidden: $("zeHidden").checked, geometry: geom};
  }
  function apply(j) {
    if (!j) return;
    const f = j.feature, i = feats.findIndex(x => x.properties.id === f.properties.id);
    if (i >= 0) feats[i] = f; else feats.push(f);
    dirty = false; const id = f.properties.id; clearSel(); select(id, false); $("zeMsg").textContent = "✓ " + D.tSaved;
  }
  $("zeForm").addEventListener("submit", e => { e.preventDefault(); if (!layer) return; if (layer.pm) layer.pm.disable(); post(payload(current.properties.id ? "save" : "add")).then(apply); });
  $("zeReset").addEventListener("click", () => { if (current && confirm(D.tReset)) post({action: "reset", id: current.properties.id}).then(apply); });
  $("zeDel").addEventListener("click", () => {
    if (!current || !confirm(D.tDel)) return;
    post({action: "delete", id: current.properties.id}).then(j => { if (!j) return; feats = feats.filter(f => f.properties.id !== current.properties.id); dirty = false; clearSel(); renderList(); drawContext(); });
  });
  window.addEventListener("beforeunload", e => { if (dirty) { e.preventDefault(); e.returnValue = ""; } });

  $("zeGov").value = "Cairo";
  load();
})();
