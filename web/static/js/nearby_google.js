/* Location tab with Google Maps only (Maps JavaScript API): Google's map, satellite and Street View,
   and "Show nearby" from Google Places through our server. Used when the admin selected Google and saved a key. */
window.gm_authFailure = function(){
  const e = document.getElementById('nbErr'), m = document.getElementById('map');
  if(e){ e.textContent = '⚠ ' + (m ? m.dataset.gauth : 'Google Maps key refused'); e.hidden = false; }
};
window.pmsGoogleMap = function(){
  const el = document.getElementById('map'); if(!el || !window.google) return;
  const G = google.maps, lat = +el.dataset.lat, lon = +el.dataset.lon, home = {lat, lng:lon};
  const map = new G.Map(el, {center:home, zoom:14, mapTypeId:'roadmap', mapTypeControl:true, streetViewControl:true, fullscreenControl:true,
    gestureHandling:'cooperative', clickableIcons:false});
  const pin = (emoji, size) => ({url:'data:image/svg+xml;charset=UTF-8,' + encodeURIComponent(
      `<svg xmlns="http://www.w3.org/2000/svg" width="${size}" height="${size}"><circle cx="${size/2}" cy="${size/2}" r="${size/2-1}" fill="#fff" stroke="#173436" stroke-width="1.5"/><text x="50%" y="54%" font-size="${size*.56}" text-anchor="middle" dominant-baseline="middle">${emoji}</text></svg>`),
    scaledSize:new G.Size(size, size), anchor:new G.Point(size/2, size/2)});
  const info = new G.InfoWindow();
  const hm = new G.Marker({position:home, map, icon:pin('🏠', 40), zIndex:1000, title:el.dataset.name});
  hm.addListener('click', () => { info.setContent('<b>' + esc(el.dataset.name) + '</b>'); info.open({map, anchor:hm}); });

  const $ = s => document.querySelector(s), $$ = s => [...document.querySelectorAll(s)];
  const list = $('#nbList'), err = $('#nbErr'), src = $('#nbSrc'), slider = $('#nbRadius'), lab = $('#nbRadiusLabel'), unitBtn = $('#nbUnit');
  const radii = JSON.parse(slider.dataset.radii);
  let unit = (() => { try { return localStorage.getItem('pms.unit') || el.dataset.unit; } catch(e){ return el.dataset.unit; } })();
  const radius = () => radii[+slider.value];
  const fmtD = d => unit === 'mi' ? (d/1609.344 < .1 ? Math.round(d*1.09361)+' yd' : (d/1609.344).toFixed(d < 16093 ? 1 : 0)+' mi')
                                 : (d < 1000 ? d+' m' : (d/1000).toFixed(d < 10000 ? 1 : 0)+' km');
  const showRadius = () => { lab.textContent = fmtD(radius()); unitBtn.textContent = unit === 'mi' ? 'mi → km' : 'km → mi'; };
  const circle = new G.Circle({map, center:home, radius:radius(), strokeColor:'#D9774A', strokeWeight:1.5, fillColor:'#D9774A', fillOpacity:.06, clickable:false});
  const fit = () => map.fitBounds(circle.getBounds(), 10);
  fit();

  const layers = {}, cache = {};
  function esc(s){ return (s||'').replace(/[&<>"]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c])); }
  const icon = k => $(`.nb-t[data-cat="${k}"]`).dataset.icon;
  async function load(k, r, refresh){
    const res = await fetch(el.dataset.url.replace('CAT', k) + '?r=' + r + (refresh ? '&refresh=1' : ''));
    const j = await res.json();
    if(src) src.textContent = el.dataset.srcg;
    if(!j.ok) throw new Error(j.note || el.dataset.fail);
    return j.items;
  }
  function clear(k){ if(layers[k]){ layers[k].markers.forEach(m => m.setMap(null)); delete layers[k]; } }
  function draw(k){
    clear(k);
    const items = cache[k+'@'+radius()] || [];
    const markers = items.map(p => { const m = new G.Marker({position:{lat:p.lat, lng:p.lon}, map, icon:pin(icon(k), 30), title:p.name});
      m.addListener('click', () => { info.setContent(`<b>${esc(p.name)||'—'}</b><br>${fmtD(p.d)}<br><a target="_blank" rel="noopener" href="https://www.google.com/maps/dir/?api=1&origin=${lat},${lon}&destination=${p.lat},${p.lon}">↗ route</a> · <a target="_blank" rel="noopener" href="https://www.google.com/maps/search/?api=1&query=${encodeURIComponent(p.name)}%20${p.lat},${p.lon}">Google Maps</a>`); info.open({map, anchor:m}); });
      return m; });
    layers[k] = {markers, items};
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
    map.panTo(m.getPosition()); if(map.getZoom() < 16) map.setZoom(16); G.event.trigger(m, 'click'); el.scrollIntoView({block:'nearest', behavior:'smooth'}); });
  $$('.nb-t input').forEach(cb => cb.addEventListener('change', () => {
    const t = cb.closest('.nb-t'), k = cb.value; t.classList.toggle('on', cb.checked);
    if(cb.checked) activate(k); else { clear(k); t.querySelector('.nb-n').textContent = ''; renderList(); }
  }));
  let tm;
  slider.addEventListener('input', () => { showRadius(); circle.setRadius(radius()); clearTimeout(tm);
    tm = setTimeout(() => { fit(); active().forEach(k => activate(k)); }, 450); });
  unitBtn.addEventListener('click', () => { unit = unit === 'mi' ? 'km' : 'mi'; try{ localStorage.setItem('pms.unit', unit); }catch(e){}
    showRadius(); Object.keys(layers).forEach(draw); renderList(); });
  $('#nbRefresh').addEventListener('click', () => active().forEach(k => activate(k, true)));
  showRadius();
};
