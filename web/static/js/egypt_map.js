/* Interactive map of Egypt — governorates, city zones (official districts) and homes for sale. No inline code (CSP). */
(function () {
  const box = document.querySelector("[data-emap]"); if (!box || !window.L) return;
  const D = box.dataset, AR = D.lang === "ar";
  const pts = JSON.parse(document.getElementById(D.points).textContent || "[]");
  const esc = s => String(s == null ? "" : s).replace(/[&<>"']/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}[c]));
  const name = p => (AR && p.ar) ? p.ar : p.en;
  const nHomes = n => n === 1 ? `1 ${D.tOne}` : `${n} ${D.tHomes}`;

  const street = L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {maxZoom: 19, referrerPolicy: "strict-origin-when-cross-origin", attribution: "© OpenStreetMap contributors"});
  const sat = L.tileLayer("https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}", {maxZoom: 19, attribution: "Imagery © Esri"});
  const map = L.map(box.querySelector(".emap-map"), {layers: [street], scrollWheelZoom: false, zoomSnap: 0.5, minZoom: 5}).setView([26.8, 30.8], 6);
  map.on("focus click", () => map.scrollWheelZoom.enable());

  /* ---- point in polygon (works on GeoJSON MultiPolygon, [lon, lat]) ---- */
  function inRing(x, y, r) { let c = false; for (let i = 0, j = r.length - 1; i < r.length; j = i++) { const [xi, yi] = r[i], [xj, yj] = r[j]; if ((yi > y) !== (yj > y) && x < (xj - xi) * (y - yi) / (yj - yi) + xi) c = !c; } return c; }
  function inGeom(p, g) { return g.coordinates.some(poly => inRing(p.lon, p.lat, poly[0]) && !poly.slice(1).some(h => inRing(p.lon, p.lat, h))); }
  function homesIn(f) { return pts.filter(p => inGeom(p, f.geometry)); }

  /* ---- colours: more homes = deeper colour ---- */
  const css = getComputedStyle(document.documentElement);
  const ACC = (css.getPropertyValue("--accent") || "").trim() || "#0b6b5c";
  const fill = n => n === 0 ? 0.04 : n < 3 ? 0.22 : n < 10 ? 0.38 : 0.55;

  /* ---- homes ---- */
  const pinLayer = L.layerGroup().addTo(map);
  pts.forEach(p => L.marker([p.lat, p.lon], {icon: L.divIcon({className: "pin-price" + (p.f ? " feat" : ""), html: esc(p.p), iconSize: null}), riseOnHover: true})
    .bindPopup(`<a href="${esc(p.u)}" class="pop">${p.img ? `<img src="${esc(p.img)}" alt="">` : ""}<b>${esc(p.t)}</b><span>${esc(p.where)}</span><strong>${esc(p.p)}</strong></a>`)
    .addTo(pinLayer));

  /* ---- side panel ---- */
  const info = box.querySelector(".emap-info"), list = box.querySelector(".emap-list");
  const defaultInfo = info.innerHTML;
  function card(p) { return `<a class="emap-it" href="${esc(p.u)}">${p.img ? `<img src="${esc(p.img)}" alt="" loading="lazy">` : "<i></i>"}<span><b>${esc(p.t)}</b><small>${esc(p.where)}</small><strong>${esc(p.p)}</strong>${p.f ? `<em>★ ${esc(D.tFeatured)}</em>` : ""}</span></a>`; }
  function showList(title, items) { list.innerHTML = (title ? `<div class="emap-h">${esc(title)}</div>` : "") + items.slice(0, 30).map(card).join(""); }
  function inView() {
    const b = map.getBounds(), items = pts.filter(p => b.contains([p.lat, p.lon]));
    showList(`${D.tInview}: ${nHomes(items.length)}`, items);
  }
  map.on("moveend", () => { if (!box.dataset.pinned) inView(); });

  function hoverInfo(props, n) {
    info.innerHTML = `<b class="emap-name">${esc(name(props))}</b>${props.gov ? `<span class="muted"> · ${esc(AR && props.gov_ar ? props.gov_ar : props.gov)}</span>` : ""}<div>${esc(nHomes(n))}</div>`;
  }
  function zonePopup(props, items) {
    const head = `<b>${esc(name(props))}</b><div class="small">${esc(nHomes(items.length))}</div>`;
    const ask = `<a class="small" href="${esc(D.wanted)}?area=${encodeURIComponent(name(props))}">📣 ${esc(D.tAsk)}</a>`;
    return head + (items.length ? "" : `<div class="small muted">${esc(D.tNone)}</div>`) + ask;
  }

  /* ---- governorates ---- */
  let govLayer, zoneLayer, zonesLoaded = false;
  const govStyle = n => ({color: ACC, weight: 1, opacity: 0.55, fillColor: ACC, fillOpacity: fill(n)});
  fetch(D.gov).then(r => r.json()).then(gj => {
    govLayer = L.geoJSON(gj, {
      style: f => govStyle(f._n = homesIn(f).length),
      onEachFeature: (f, layer) => {
        layer.bindTooltip(`${esc(name(f.properties))} · ${f._n}`, {sticky: true, direction: "top", className: "emap-tip"});
        layer.on({
          mouseover: () => { layer.setStyle({weight: 2.5, opacity: 1}); hoverInfo(f.properties, f._n); },
          mouseout: () => { govLayer.resetStyle(layer); layer.setStyle(govStyle(f._n)); if (!box.dataset.pinned) info.innerHTML = defaultInfo; },
          click: () => { box.dataset.pinned = ""; delete box.dataset.pinned; map.fitBounds(layer.getBounds(), {padding: [20, 20], maxZoom: 11}); hoverInfo(f.properties, f._n); },
        });
      },
    }).addTo(map);
    pinLayer.eachLayer(m => m.bringToFront && m.bringToFront());
    ctl.addOverlay(govLayer, D.tGov);
  }).catch(() => {});

  /* ---- city zones: loaded the first time you zoom into a city ---- */
  const zoneStyle = n => ({color: ACC, weight: 1.2, opacity: 0.9, dashArray: n ? null : "3 3", fillColor: ACC, fillOpacity: fill(n) + 0.03});
  function loadZones() {
    if (zonesLoaded) return; zonesLoaded = true;
    fetch(D.zones).then(r => r.json()).then(gj => {
      zoneLayer = L.geoJSON(gj, {
        style: f => zoneStyle(f._n = (f._items = homesIn(f)).length),
        onEachFeature: (f, layer) => {
          layer.bindTooltip(esc(name(f.properties)) + (f._n ? ` · ${f._n}` : ""), {sticky: true, direction: "top", className: "emap-tip"});
          layer.bindPopup(() => zonePopup(f.properties, f._items), {maxWidth: 240});
          layer.on({
            mouseover: () => { layer.setStyle({weight: 3, fillOpacity: fill(f._n) + 0.15}); hoverInfo(f.properties, f._n); },
            mouseout: () => layer.setStyle(zoneStyle(f._n)),
            click: () => { box.dataset.pinned = "1"; hoverInfo(f.properties, f._n); showList(name(f.properties) + " — " + nHomes(f._n), f._items); },
          });
        },
      });
      ctl.addOverlay(zoneLayer, D.tZones);
      syncZones();
    }).catch(() => {});
  }
  function syncZones() {
    const z = map.getZoom();
    if (z >= 8.5) { loadZones(); if (zoneLayer && !map.hasLayer(zoneLayer)) { zoneLayer.addTo(map); pinLayer.eachLayer(m => m.setZIndexOffset && m.setZIndexOffset(1000)); } if (govLayer) govLayer.setStyle(f => ({...govStyle(f._n), fillOpacity: 0, opacity: 0.35, weight: 2.5})); }
    else { if (zoneLayer && map.hasLayer(zoneLayer)) map.removeLayer(zoneLayer); if (govLayer) govLayer.setStyle(f => govStyle(f._n)); }
  }
  map.on("zoomend", () => { syncZones(); delete box.dataset.pinned; });

  const ctl = L.control.layers({[D.tStreet]: street, [D.tSat]: sat}, {[D.tPins]: pinLayer}, {collapsed: true}).addTo(map);

  /* ---- quick jumps ---- */
  box.querySelectorAll("[data-go]").forEach(b => b.addEventListener("click", () => {
    const [la, lo, z] = b.dataset.go.split(",").map(Number); delete box.dataset.pinned; map.flyTo([la, lo], z, {duration: 0.8});
  }));

  if (pts.length && new URLSearchParams(location.search).get("region")) map.fitBounds(L.featureGroup(pinLayer.getLayers()).getBounds(), {padding: [30, 30], maxZoom: 12});
  inView();
})();
