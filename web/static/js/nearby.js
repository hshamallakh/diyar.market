/* Location tab: Leaflet map, "Show nearby" switches and a distance slider (OpenStreetMap data). */
(function(){
  const el = document.getElementById('map'); if(!el || !window.L) return;
  const lat = +el.dataset.lat, lon = +el.dataset.lon;
  const sat = L.tileLayer('https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}', {maxZoom:19, attribution:'Imagery © Esri'});
  /* OpenStreetMap's tile servers require the site address (Referer); the site hides it by default, so allow it for tiles */
  const street = L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {maxZoom:19, referrerPolicy:'strict-origin-when-cross-origin', attribution:'© OpenStreetMap contributors'});
  const map = L.map(el, {layers:[sat], scrollWheelZoom:false}).setView([lat, lon], 14);
  L.marker([lat, lon], {icon:L.divIcon({className:'pin-home', html:'🏠', iconSize:[34,34]}), zIndexOffset:1000}).addTo(map).bindPopup(el.dataset.name);
  map.on('focus', () => map.scrollWheelZoom.enable());
  L.control.layers({[el.dataset.sat]:sat, [el.dataset.street]:street}).addTo(map);

  const $ = s => document.querySelector(s), $$ = s => [...document.querySelectorAll(s)];
  const list = $('#nbList'), err = $('#nbErr'), slider = $('#nbRadius'), lab = $('#nbRadiusLabel'), unitBtn = $('#nbUnit');
  const radii = JSON.parse(slider.dataset.radii);
  let unit = (() => { try { return localStorage.getItem('pms.unit') || el.dataset.unit; } catch(e){ return el.dataset.unit; } })();
  const radius = () => radii[+slider.value];
  const fmtD = d => unit === 'mi' ? (d/1609.344 < .1 ? Math.round(d*1.09361)+' yd' : (d/1609.344).toFixed(d < 16093 ? 1 : 0)+' mi')
                                 : (d < 1000 ? d+' m' : (d/1000).toFixed(d < 10000 ? 1 : 0)+' km');
  const showRadius = () => { lab.textContent = fmtD(radius()); unitBtn.textContent = unit === 'mi' ? 'mi → km' : 'km → mi'; };
  const circle = L.circle([lat, lon], {radius:radius(), color:'#2a78d6', weight:1.5, fillOpacity:.06, dashArray:'5 5', interactive:false}).addTo(map);
  map.fitBounds(circle.getBounds(), {padding:[10,10]});

  const layers = {}, cache = {};
  const esc = s => (s||'').replace(/[&<>"]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
  const csrf = () => (document.cookie.match(/csrftoken=([^;]+)/)||[])[1] || '';
  const dist = (a,b,c,d) => { const r=6371000, p1=a*Math.PI/180, p2=c*Math.PI/180, dp=(c-a)*Math.PI/180, dl=(d-b)*Math.PI/180;
    const h = Math.sin(dp/2)**2 + Math.cos(p1)*Math.cos(p2)*Math.sin(dl/2)**2; return Math.round(2*r*Math.asin(Math.sqrt(h))); };
  const icon = k => $(`.nb-t[data-cat="${k}"]`).dataset.icon;

  /* Our server answers from saved results instantly. Otherwise the browser asks OpenStreetMap itself (one search at a time,
     30 s limit per server, so the page never freezes) and sends the result back to be saved for everyone. */
  let queue = Promise.resolve();
  const serial = fn => (queue = queue.then(fn, fn));
  async function osm(j){
    let last = '';
    for(const m of (j.mirrors||[])){
      const ctl = new AbortController(), t = setTimeout(() => ctl.abort(), 30000);
      try {
        const res = await fetch(m, {method:'POST', signal:ctl.signal, headers:{'Content-Type':'application/x-www-form-urlencoded'}, body:'data='+encodeURIComponent(j.query)});
        if(!res.ok){ last = m.split('/')[2]+': '+res.status; continue; }
        const o = await res.json();
        if(/error|timed out|out of memory/i.test(o.remark||'')){ last = m.split('/')[2]+': '+o.remark; continue; }
        return (o.elements||[]).map(e => { const tg = e.tags||{}, la = e.lat ?? (e.center||{}).lat, lo = e.lon ?? (e.center||{}).lon;
          return la == null ? null : {name:tg['name:en']||tg.name||tg.brand||tg.operator||tg['name:ar']||'', name_ar:tg['name:ar']||'', lat:la, lon:lo,
            phone:tg.phone||tg['contact:phone']||'', web:tg.website||tg['contact:website']||''}; }).filter(Boolean);
      } catch(e){ last = m.split('/')[2]+': '+(e.name === 'AbortError' ? 'too slow' : (e.message||e)); }
      finally { clearTimeout(t); }
    }
    throw new Error(el.dataset.fail + (last ? ' (' + last + ')' : ''));
  }
  async function load(k, r, refresh){
    const url = el.dataset.url.replace('CAT', k) + '?r=' + r;
    const j = await (await fetch(url + (refresh ? '&refresh=1' : ''))).json();
    const src = document.getElementById('nbSrc');
    if(src && j.src && !/^⚠/.test(src.textContent)) src.textContent = j.src === 'google' ? el.dataset.srcg : el.dataset.srco;
    if(j.note){ err.textContent = '⚠ ' + j.note; err.hidden = false; }
    if(j.ok) return j.items;
    const items = await serial(() => osm(j));
    try {
      const s = await fetch(url, {method:'POST', headers:{'X-CSRFToken':csrf(), 'Content-Type':'application/json'}, body:JSON.stringify(items)});
      if(s.ok) return (await s.json()).items;
    } catch(e){}
    return items.map(p => ({...p, d:dist(lat, lon, p.lat, p.lon)})).filter(p => p.d <= r).sort((a,b) => a.d-b.d);
  }

  function draw(k){
    if(layers[k]) map.removeLayer(layers[k].group);
    const items = cache[k+'@'+radius()] || [];
    const markers = items.map(p => L.marker([p.lat, p.lon], {icon:L.divIcon({className:'pin-nb', html:icon(k), iconSize:[28,28]})})
      .bindPopup(`<b>${esc(p.name)||'—'}</b>${p.name_ar && p.name_ar!==p.name ? '<br>'+esc(p.name_ar) : ''}<br>${fmtD(p.d)}${p.phone ? `<br><a href="tel:${esc(p.phone)}">${esc(p.phone)}</a>` : ''}${p.web ? `<br><a href="${esc(p.web)}" target="_blank" rel="noopener">website</a>` : ''}<br><a target="_blank" rel="noopener" href="https://www.google.com/maps/dir/?api=1&origin=${lat},${lon}&destination=${p.lat},${p.lon}">↗ route</a>`));
    layers[k] = {group:L.layerGroup(markers).addTo(map), markers, items};
    const n = $(`.nb-t[data-cat="${k}"] .nb-n`); n.textContent = items.length; n.classList.toggle('zero', !items.length);
  }
  function renderList(){
    const rows = [];
    Object.keys(layers).forEach(k => layers[k].items.forEach((p,i) => rows.push({k, i, p})));
    rows.sort((a,b) => a.p.d - b.p.d);
    const empty = Object.keys(layers).filter(k => !layers[k].items.length).map(k => $(`.nb-t[data-cat="${k}"]`).dataset.label);
    list.innerHTML = rows.slice(0, 120).map(r => `<button type="button" class="nb-row" data-k="${r.k}" data-i="${r.i}"><span>${icon(r.k)}</span><span class="clip" style="flex:1;min-width:0;text-align:start">${esc(r.p.name)||'<span class="muted">'+esc(el.dataset.noname)+'</span>'}</span><span class="muted num">${fmtD(r.p.d)}</span></button>`).join('')
      + (empty.length ? `<p class="small muted" style="margin:8px 4px">${esc(el.dataset.none)} ${esc(empty.join(', '))} — ${esc(el.dataset.wider)}</p>` : '');
  }
  async function activate(k, refresh){
    const r = radius(), key = k+'@'+r, n = $(`.nb-t[data-cat="${k}"] .nb-n`);
    if(!cache[key] || refresh){ n.innerHTML = '<span class="spin"></span>'; err.hidden = true;
      try { cache[key] = await load(k, r, refresh); }
      catch(e){ n.textContent = '!'; err.textContent = '⚠ ' + (e.message||e); err.hidden = false; return; } }
    if(!$(`.nb-t[data-cat="${k}"] input`).checked || radius() !== r) return;
    draw(k); renderList();
  }
  const active = () => $$('.nb-t input:checked').map(c => c.value);

  list.addEventListener('click', e => { const b = e.target.closest('.nb-row'); if(!b) return; const m = layers[b.dataset.k].markers[+b.dataset.i];
    map.setView(m.getLatLng(), Math.max(map.getZoom(), 16)); m.openPopup(); el.scrollIntoView({block:'nearest', behavior:'smooth'}); });
  $$('.nb-t input').forEach(cb => cb.addEventListener('change', () => {
    const t = cb.closest('.nb-t'), k = cb.value; t.classList.toggle('on', cb.checked);
    if(cb.checked) activate(k); else { if(layers[k]){ map.removeLayer(layers[k].group); delete layers[k]; } t.querySelector('.nb-n').textContent = ''; renderList(); }
  }));
  let tm;
  slider.addEventListener('input', () => { showRadius(); circle.setRadius(radius()); clearTimeout(tm);
    tm = setTimeout(() => { map.fitBounds(circle.getBounds(), {padding:[10,10]}); active().forEach(k => activate(k)); }, 450); });
  unitBtn.addEventListener('click', () => { unit = unit === 'mi' ? 'km' : 'mi'; try{ localStorage.setItem('pms.unit', unit); }catch(e){}
    showRadius(); Object.keys(layers).forEach(draw); renderList(); });
  $('#nbRefresh').addEventListener('click', () => active().forEach(k => activate(k, true)));
  showRadius();
})();
