/* Interactive map of Egypt drawn with Google Maps (used when the admin chose Google and saved a key):
   governorates, city zones (official districts) and homes for sale. Same behaviour as egypt_map.js (Leaflet). */
window.gm_authFailure = function () {
  const i = document.querySelector("[data-emap] .emap-info"); if (i) i.textContent = "⚠ Google Maps refused the key (check its website restriction and that Maps JavaScript API is enabled).";
};
window.pmsEgyptMap = function () {
  const box = document.querySelector("[data-emap]"); if (!box || !window.google) return;
  const G = google.maps, D = box.dataset, AR = D.lang === "ar";
  const pts = JSON.parse(document.getElementById(D.points).textContent || "[]");
  const esc = s => String(s == null ? "" : s).replace(/[&<>"']/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}[c]));
  const name = p => (AR && p.ar) ? p.ar : p.en;
  const nHomes = n => n === 1 ? `1 ${D.tOne}` : `${n} ${D.tHomes}`;
  const ACC = (getComputedStyle(document.documentElement).getPropertyValue("--accent") || "").trim() || "#0b6b5c";
  const fill = n => n === 0 ? 0.04 : n < 3 ? 0.22 : n < 10 ? 0.38 : 0.55;

  const el = box.querySelector(".emap-map");
  const map = new G.Map(el, {center: {lat: 26.8, lng: 30.8}, zoom: 6, minZoom: 5, mapTypeControl: true,
    mapTypeControlOptions: {mapTypeIds: ["roadmap", "hybrid"]}, streetViewControl: false, fullscreenControl: true,
    gestureHandling: "cooperative", clickableIcons: false});
  const info = new G.InfoWindow();

  /* floating name tag that follows the mouse over a governorate / zone */
  const tip = document.createElement("div"); tip.className = "emap-gtip"; tip.hidden = true; el.appendChild(tip);
  function showTip(e, html) {
    if (!e.domEvent || e.domEvent.clientX == null) return;
    const r = el.getBoundingClientRect(); tip.innerHTML = html; tip.hidden = false;
    tip.style.left = (e.domEvent.clientX - r.left) + "px"; tip.style.top = (e.domEvent.clientY - r.top - 14) + "px";
  }

  /* ---- point in polygon on raw GeoJSON ---- */
  function inRing(x, y, r) { let c = false; for (let i = 0, j = r.length - 1; i < r.length; j = i++) { const [xi, yi] = r[i], [xj, yj] = r[j]; if ((yi > y) !== (yj > y) && x < (xj - xi) * (y - yi) / (yj - yi) + xi) c = !c; } return c; }
  function inGeom(p, g) { return g.coordinates.some(poly => inRing(p.lon, p.lat, poly[0]) && !poly.slice(1).some(h => inRing(p.lon, p.lat, h))); }
  function count(gj) { gj.features.forEach(f => { const items = pts.filter(p => inGeom(p, f.geometry)); f.properties.n = items.length; f.properties.items = items.map(p => pts.indexOf(p)); }); return gj; }
  function boundsOf(feature) { const b = new G.LatLngBounds(); feature.getGeometry().forEachLatLng(ll => b.extend(ll)); return b; }

  /* ---- homes: price pins ---- */
  function pricePin(text, featured) {
    const w = Math.max(44, 8 + text.length * 7.2), bg = featured ? "#c9932b" : ACC;
    const svg = `<svg xmlns="http://www.w3.org/2000/svg" width="${w}" height="26"><rect x="1" y="1" width="${w - 2}" height="22" rx="11" fill="${bg}" stroke="#fff" stroke-width="2"/><text x="50%" y="13" font-family="system-ui,Arial" font-size="11" font-weight="700" fill="#fff" text-anchor="middle" dominant-baseline="middle">${esc(text)}</text></svg>`;
    return {url: "data:image/svg+xml;charset=UTF-8," + encodeURIComponent(svg), scaledSize: new G.Size(w, 26), anchor: new G.Point(w / 2, 13)};
  }
  const pop = p => `<a href="${esc(p.u)}" class="pop">${p.img ? `<img src="${esc(p.img)}" alt="">` : ""}<b>${esc(p.t)}</b><span>${esc(p.where)}</span><strong>${esc(p.p)}</strong></a>`;
  const markers = pts.map(p => {
    const m = new G.Marker({position: {lat: p.lat, lng: p.lon}, map, icon: pricePin(p.p, p.f), title: p.t, zIndex: p.f ? 1001 : 1000});
    m.addListener("click", () => { info.setContent(pop(p)); info.open({map, anchor: m}); });
    return m;
  });

  /* ---- side panel ---- */
  const infoBox = box.querySelector(".emap-info"), list = box.querySelector(".emap-list"), defaultInfo = infoBox.innerHTML;
  let pinned = false;
  const card = p => `<a class="emap-it" href="${esc(p.u)}">${p.img ? `<img src="${esc(p.img)}" alt="" loading="lazy">` : "<i></i>"}<span><b>${esc(p.t)}</b><small>${esc(p.where)}</small><strong>${esc(p.p)}</strong>${p.f ? `<em>★ ${esc(D.tFeatured)}</em>` : ""}</span></a>`;
  const showList = (title, items) => { list.innerHTML = `<div class="emap-h">${esc(title)}</div>` + items.slice(0, 30).map(card).join(""); };
  function inView() { const b = map.getBounds(); if (!b) return; const items = pts.filter(p => b.contains({lat: p.lat, lng: p.lon})); showList(`${D.tInview}: ${nHomes(items.length)}`, items); }
  const hoverInfo = (pr) => { infoBox.innerHTML = `<b class="emap-name">${esc(name(pr))}</b>${pr.gov ? `<span class="muted"> · ${esc(AR && pr.gov_ar ? pr.gov_ar : pr.gov)}</span>` : ""}<div>${esc(nHomes(pr.n))}</div>`; };
  const P = f => ({en: f.getProperty("en"), ar: f.getProperty("ar"), gov: f.getProperty("gov"), gov_ar: f.getProperty("gov_ar"), n: f.getProperty("n") || 0});

  /* ---- governorates ---- */
  const gov = new G.Data({map});
  let zoomedIn = false;
  const govStyle = f => ({fillColor: ACC, fillOpacity: zoomedIn ? 0 : fill(f.getProperty("n") || 0), strokeColor: ACC,
                      strokeOpacity: zoomedIn ? 0.35 : 0.6, strokeWeight: zoomedIn ? 2.5 : 1, zIndex: 1, clickable: !zoomedIn});
  gov.setStyle(govStyle);
  gov.addListener("mouseover", e => { gov.overrideStyle(e.feature, {strokeWeight: 2.5, strokeOpacity: 1}); hoverInfo(P(e.feature)); });
  gov.addListener("mousemove", e => showTip(e, `${esc(name(P(e.feature)))} · ${P(e.feature).n}`));
  gov.addListener("mouseout", e => { gov.revertStyle(e.feature); tip.hidden = true; if (!pinned) infoBox.innerHTML = defaultInfo; });
  gov.addListener("click", e => { pinned = false; map.fitBounds(boundsOf(e.feature), 20); hoverInfo(P(e.feature)); });
  fetch(D.gov).then(r => r.json()).then(gj => gov.addGeoJson(count(gj))).catch(() => {});

  /* ---- city zones (loaded the first time you zoom into a city) ---- */
  const zones = new G.Data(); let zonesLoaded = false;
  zones.setStyle(f => { const n = f.getProperty("n") || 0; return {fillColor: ACC, fillOpacity: fill(n) + 0.03, strokeColor: ACC, strokeWeight: 1.2, strokeOpacity: n ? 0.95 : 0.6, zIndex: 2}; });
  zones.addListener("mouseover", e => { zones.overrideStyle(e.feature, {strokeWeight: 3, fillOpacity: fill(P(e.feature).n) + 0.18}); hoverInfo(P(e.feature)); });
  zones.addListener("mousemove", e => showTip(e, esc(name(P(e.feature))) + (P(e.feature).n ? ` · ${P(e.feature).n}` : "")));
  zones.addListener("mouseout", e => { zones.revertStyle(e.feature); tip.hidden = true; });
  zones.addListener("click", e => {
    const pr = P(e.feature), items = (e.feature.getProperty("items") || []).map(i => pts[i]);
    pinned = true; hoverInfo(pr); showList(name(pr) + " — " + nHomes(pr.n), items);
    info.setContent(`<b>${esc(name(pr))}</b><div class="small">${esc(nHomes(pr.n))}</div>${pr.n ? "" : `<div class="small muted">${esc(D.tNone)}</div>`}<a class="small" href="${esc(D.wanted)}?area=${encodeURIComponent(name(pr))}">📣 ${esc(D.tAsk)}</a>`);
    info.setPosition(e.latLng); info.open({map});
  });
  function sync() {
    const z = map.getZoom(), want = z >= 9;
    if (want && !zonesLoaded) { zonesLoaded = true; fetch(D.zones).then(r => r.json()).then(gj => { zones.addGeoJson(count(gj)); }).catch(() => {}); }
    zones.setMap(want ? map : null);
    if (want !== zoomedIn) { zoomedIn = want; gov.setStyle(govStyle); }
  }
  map.addListener("zoom_changed", () => { pinned = false; sync(); });
  map.addListener("idle", () => { if (!pinned) inView(); });

  /* ---- quick jumps ---- */
  box.querySelectorAll("[data-go]").forEach(b => b.addEventListener("click", () => {
    const [la, lo, z] = b.dataset.go.split(",").map(Number); pinned = false; info.close(); map.panTo({lat: la, lng: lo}); map.setZoom(Math.round(z));
  }));
  if (pts.length && new URLSearchParams(location.search).get("region")) {
    const b = new G.LatLngBounds(); markers.forEach(m => b.extend(m.getPosition())); map.fitBounds(b, 40);
    G.event.addListenerOnce(map, "idle", () => { if (map.getZoom() > 13) map.setZoom(13); });
  }
};
