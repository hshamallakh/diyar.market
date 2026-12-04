/* Diyar.market — small progressive enhancements (works without JS too). */
(function(){
  const $ = (s, r=document) => r.querySelector(s), $$ = (s, r=document) => [...r.querySelectorAll(s)];
  const csrf = () => (document.cookie.match(/csrftoken=([^;]+)/)||[])[1] || ($('[name=csrfmiddlewaretoken]')||{}).value || '';
  document.body.addEventListener('htmx:configRequest', e => { e.detail.headers['X-CSRFToken'] = csrf(); });

  /* theme: auto → light → dark */
  const root = document.documentElement;
  function applyTheme(t){ if(t==='auto') root.removeAttribute('data-theme'); else root.dataset.theme = t; const b = $('#themeBtn'); if(b && !b.classList.contains('mrow')) b.textContent = t==='dark' ? '🌙' : t==='light' ? '☀️' : '🌓'; }
  let theme = root.dataset.userTheme || (()=>{ try{ return localStorage.getItem('pms.theme') || 'auto'; }catch(e){ return 'auto'; } })();
  applyTheme(theme);
  const tb = $('#themeBtn');
  if(tb) tb.addEventListener('click', () => {
    theme = theme==='auto' ? 'light' : theme==='light' ? 'dark' : 'auto'; applyTheme(theme);
    try{ localStorage.setItem('pms.theme', theme); }catch(e){}
    if(root.dataset.auth==='1') fetch(tb.dataset.url, {method:'POST', headers:{'X-CSRFToken':csrf(), 'Content-Type':'application/x-www-form-urlencoded'}, body:'theme='+theme});
  });

  /* truncate overflowing labels with ".." */
  function clip(){ $$('.clip').forEach(el => { if(!el.clientWidth) return; const full = el.dataset.full ?? el.textContent; el.dataset.full = full; el.textContent = full;
    if(el.scrollWidth <= el.clientWidth + 1){ el.removeAttribute('title'); return; } el.title = full; let lo = 0, hi = full.length;
    while(lo < hi){ const m = (lo+hi+1)>>1; el.textContent = full.slice(0,m).trimEnd()+'..'; if(el.scrollWidth <= el.clientWidth + 1) lo = m; else hi = m-1; }
    el.textContent = full.slice(0,lo).trimEnd()+'..'; }); }
  window.addEventListener('load', clip); let rz; window.addEventListener('resize', () => { clearTimeout(rz); rz = setTimeout(()=>{ clip(); drawCharts(); }, 150); });
  document.body.addEventListener('htmx:afterSwap', clip);

  /* confirm buttons */
  document.addEventListener('click', e => { const b = e.target.closest('[data-confirm]'); if(b && !confirm(b.dataset.confirm)) { e.preventDefault(); e.stopPropagation(); } }, true);
  /* select-all checkboxes */
  document.addEventListener('change', e => { const a = e.target.closest('[data-selall]'); if(a) $$(a.dataset.selall).forEach(c => { c.checked = a.checked; }); });
  /* auto-submit selects */
  document.addEventListener('change', e => { if(e.target.matches('[data-autosubmit]')) e.target.form.submit(); });
  /* label table cells for mobile card layout */
  $$('table.cards').forEach(t => { const hs = $$('thead th', t).map(th => th.textContent.trim()); $$('tr.item', t).forEach(tr => [...tr.children].forEach((td,i) => { if(!td.dataset.l) td.dataset.l = hs[i]||''; })); });
  /* show/hide dependent fields */
  function deps(){ $$('[data-show-if]').forEach(el => { const [name, val] = el.dataset.showIf.split('='); let src = $(`[name="${name}"]`); if(!src) return;
    if(src.type==='radio') src = $(`[name="${name}"]:checked`) || {value:''};
    const v = src.type==='checkbox' ? (src.checked ? 'on' : '') : src.value; el.style.display = (val==='*' ? !!v : val.split('|').includes(v)) ? '' : 'none'; }); }
  document.addEventListener('change', deps); deps();

  /* stacked bar chart (outstanding / all payments by year) */
  function drawCharts(){ $$('[data-chart]').forEach(el => {
    const cfg = JSON.parse($('#'+el.dataset.chart).textContent), cur = el.dataset.cur, rate = +el.dataset.rate || 1, sym = el.dataset.sym || '';
    const years = cfg.years.map(String), all = el.dataset.mode === 'all', ser = cfg.series;
    if(!years.length){ el.innerHTML = `<div class="muted" style="padding:30px;text-align:center">${el.dataset.empty||''}</div>`; return; }
    const W = Math.max(300, el.clientWidth || 640), H = 250, m = {l:50,r:8,t:16,b:24};
    const tot = y => ser.reduce((a,s)=>{ const v = (cfg.data[y]||{})[s.id]; return a + (v ? v.paid + v.due : 0); }, 0) / rate;
    const max = Math.max(...years.map(tot)) || 1, p10 = Math.pow(10, Math.floor(Math.log10(max/4))), n = max/4/p10, step = (n<=1?1:n<=2?2:n<=2.5?2.5:n<=5?5:10)*p10, top = Math.ceil(max/step)*step;
    const iw = W-m.l-m.r, ih = H-m.t-m.b, gap = iw/years.length, bw = Math.min(42, gap*.66), yS = v => m.t + ih - v/top*ih;
    const cmp = v => v>=1e6 ? (v/1e6).toFixed(v>=1e7?0:1).replace(/\.0$/,'')+'M' : v>=1e3 ? Math.round(v/1e3)+'k' : Math.round(v)+'';
    let s = `<svg width="100%" viewBox="0 0 ${W} ${H}" style="direction:ltr">`;
    for(let v=0; v<=top+1e-9; v+=step) s += `<line x1="${m.l}" x2="${W-m.r}" y1="${yS(v)}" y2="${yS(v)}" stroke="var(--grid)"/><text x="${m.l-6}" y="${yS(v)+4}" text-anchor="end" font-size="11" fill="var(--muted)">${sym}${cmp(v)}</text>`;
    const cy = String(new Date().getFullYear());
    years.forEach((y,i) => { const x = m.l + gap*i + (gap-bw)/2; let acc = 0; const segs = [];
      ser.forEach(se => { const v = (cfg.data[y]||{})[se.id]; if(!v) return; if(v.paid) segs.push([se, v.paid/rate, 1]); if(v.due) segs.push([se, v.due/rate, all ? .38 : 1]); });
      segs.forEach(([se,v,op],k) => { const y1 = yS(acc+v), h = Math.max(0, yS(acc)-y1-(k>0?2:0)); s += `<rect x="${x}" y="${y1}" width="${bw}" height="${h}" rx="${k===segs.length-1?3:0}" fill="var(--s${((se.color||1)-1)%8+1})" fill-opacity="${op}"><title>${se.name} · ${y}: ${sym}${Math.round(v).toLocaleString()}</title></rect>`; acc += v; });
      s += `<text x="${x+bw/2}" y="${H-6}" text-anchor="middle" font-size="11" fill="${y===cy?'var(--text)':'var(--muted)'}" font-weight="${y===cy?700:400}">${years.length>16?"'"+y.slice(2):y}</text>`;
    });
    el.innerHTML = s + '</svg>';
  }); }
  drawCharts();

  /* "send a new code" buttons wait 60 seconds: data-countdown="<seconds>" */
  $$('[data-countdown]').forEach(b => { let left = +b.dataset.countdown || 0; if(left <= 0) return;
    const fmt = n => `${Math.floor(n/60)}:${String(n%60).padStart(2,'0')}`;
    const tick = () => { if(left <= 0){ b.disabled = false; b.textContent = b.dataset.label; return; }
      b.disabled = true; b.textContent = b.dataset.wait.replace('%s', fmt(left)); left--; setTimeout(tick, 1000); };
    tick(); });

  /* two-factor page: switch between authenticator code and recovery code */
  const mb = $('#mfaBox');
  if(mb){ const inp = $('#mfaCode');
    const setMode = m => { mb.dataset.mode = m; inp.placeholder = m === 'app' ? inp.dataset.appPh : inp.dataset.recPh;
      inp.inputMode = m === 'app' ? 'numeric' : 'text'; inp.value = ''; inp.focus(); };
    mb.addEventListener('click', e => { const b = e.target.closest('[data-mode-set]'); if(b) setMode(b.dataset.modeSet); });
    setMode(mb.dataset.mode);
    /* smart: a code with letters must be a recovery code */
    inp.addEventListener('input', () => { if(mb.dataset.mode === 'app' && /[a-z]/i.test(inp.value)){ mb.dataset.mode = 'recovery'; inp.inputMode = 'text'; } });
  }

  /* dialogs: [data-dialog=id] opens, [data-close] or backdrop click closes */
  document.addEventListener('click', e => {
    const o = e.target.closest('[data-dialog]'); if(o){ const d = document.getElementById(o.dataset.dialog); if(d && d.showModal) d.showModal(); return; }
    if(e.target.closest('[data-close]')){ const d = e.target.closest('dialog'); if(d) d.close(); return; }
    if(e.target.tagName === 'DIALOG') e.target.close();
  });

  /* dashboard: reorder property cards (drag & drop, or arrows on touch screens) */
  const grid = $('#props'), rb = $('#reorderBtn');
  if(grid && rb){
    const cards = () => $$('.prop[data-id]', grid);
    const save = () => { const body = new URLSearchParams(); cards().forEach(c => body.append('ids', c.dataset.id));
      fetch(grid.dataset.url, {method:'POST', headers:{'X-CSRFToken':csrf()}, body}); };
    const setMode = on => { grid.classList.toggle('creorder', on); cards().forEach(c => { c.draggable = on; });
      rb.textContent = on ? rb.dataset.on : rb.dataset.off; rb.classList.toggle('primary', on); $('#reorderHint').hidden = !on; };
    rb.addEventListener('click', () => setMode(!grid.classList.contains('creorder')));
    let drag = null;
    grid.addEventListener('dragstart', e => { drag = e.target.closest('.prop'); if(drag){ drag.classList.add('dragging'); e.dataTransfer.effectAllowed = 'move'; } });
    grid.addEventListener('dragend', () => { if(drag){ drag.classList.remove('dragging'); drag = null; save(); } });
    grid.addEventListener('dragover', e => { if(!drag) return; e.preventDefault();
      const over = e.target.closest('.prop[data-id]'); if(!over || over === drag) return;
      const r = over.getBoundingClientRect(), after = (e.clientY - r.top) / r.height > .5 || (e.clientX - r.left) / r.width > .6;
      over.parentNode.insertBefore(drag, after ? over.nextSibling : over); });
    grid.addEventListener('click', e => { const b = e.target.closest('[data-move]'); if(!b) return;
      const c = b.closest('.prop'), list = cards(), i = list.indexOf(c), j = i + (+b.dataset.move);
      if(j < 0 || j >= list.length) return;
      if(+b.dataset.move > 0) grid.insertBefore(list[j], c); else grid.insertBefore(c, list[j]);
      c.scrollIntoView({block:'nearest', behavior:'smooth'}); save(); });
  }
})();

/* v3.7 sign-in: show/hide password and strength meter */
document.addEventListener("click", (e) => {
  const b = e.target.closest(".pw-eye"); if (!b) return;
  const i = b.parentElement.querySelector("input"); const show = i.type === "password";
  i.type = show ? "text" : "password"; b.textContent = show ? "🙈" : "👁";
});
document.addEventListener("input", (e) => {
  const i = e.target; if (!i.matches("input[data-strength]")) return;
  const m = i.closest(".field").querySelector(".pw-meter i"); if (!m) return;
  const v = i.value; let s = 0;
  if (v.length >= 10) s++; if (v.length >= 14) s++; if (/[A-Z]/.test(v) && /[a-z]/.test(v)) s++; if (/\d/.test(v)) s++; if (/[^A-Za-z0-9]/.test(v)) s++;
  const pct = v ? Math.max(12, s * 20) : 0;
  m.style.width = pct + "%"; m.style.background = s <= 1 ? "#e5534b" : s <= 3 ? "#e3a93a" : "#2ea36a";
});

/* v3.9 Aqar theme: header turns solid on scroll, full-screen menu */
(function () {
  const top = document.querySelector("header.top");
  if (top && document.documentElement.dataset.skin === "aqar") {
    const f = () => top.classList.toggle("solid", window.scrollY > 40);
    window.addEventListener("scroll", f, { passive: true }); f();
  }
  const mm = document.getElementById("aqMM");
  if (mm) {
    document.addEventListener("click", (e) => {
      if (e.target.closest("#aqBurger")) mm.classList.add("open");
      else if (e.target.closest("#aqMMClose")) mm.classList.remove("open");
    });
  }
})();

/* v3.11 property cards: show / hide the extra details */
document.addEventListener("click", (e) => {
  const b = e.target.closest(".pc-toggle"); if (!b) return;
  const more = b.closest(".pc-body").querySelector(".pc-more"); const open = more.hidden;
  more.hidden = !open; b.setAttribute("aria-expanded", open ? "true" : "false");
});

/* v3.14: "add another row" buttons (no inline script) */
document.addEventListener("click", (e) => {
  const b = e.target.closest("[data-addrow]"); if (!b) return;
  const [tot, box, tpl] = b.dataset.addrow.split("|"); const t = document.getElementById(tot), n = +t.value;
  document.getElementById(box).insertAdjacentHTML("beforeend", document.getElementById(tpl).innerHTML.replaceAll("__prefix__", n)); t.value = n + 1;
});

/* v3.16: copy-link button */
document.addEventListener("click", (e) => {
  const b = e.target.closest("[data-copy]"); if (!b) return;
  const done = () => { const t = b.textContent; b.textContent = b.dataset.done || "✓"; setTimeout(() => { b.textContent = t; }, 1600); };
  if (navigator.clipboard) navigator.clipboard.writeText(b.dataset.copy).then(done, () => {}); else { window.prompt("", b.dataset.copy); }
});

/* v3.18: the side menu closes when you click outside it or press Esc */
document.addEventListener("click", (e) => {
  const mm = document.getElementById("aqMM");
  if (mm && mm.classList.contains("open") && !e.target.closest("#aqMM") && !e.target.closest("#aqBurger")) mm.classList.remove("open");
});
document.addEventListener("keydown", (e) => { if (e.key === "Escape") { const mm = document.getElementById("aqMM"); if (mm) mm.classList.remove("open"); } });

/* v3.24: fold the top menu into ☰ when it doesn't fit on one line (bigger text, more links) */
(function () {
  const root = document.documentElement, w = document.querySelector(".top .wrap");
  if (!w || root.classList.contains("m") || !document.getElementById("aqBurger")) return;
  function fit() { root.classList.remove("navfold"); if (w.scrollWidth > w.clientWidth + 2) root.classList.add("navfold"); }
  let t; window.addEventListener("resize", () => { clearTimeout(t); t = setTimeout(fit, 80); });
  if (document.fonts && document.fonts.ready) document.fonts.ready.then(fit);
  fit();
})();


/* v3.30: one-time codes — fill in automatically from the SMS (Android Web OTP; iOS offers it above the keyboard
   through autocomplete="one-time-code"), and accept pasted codes with spaces */
(function () {
  const box = document.querySelector('input[autocomplete="one-time-code"]');
  if (!box) return;
  box.addEventListener("input", () => { const v = box.value.replace(/\s+/g, ""); if (v !== box.value) box.value = v; });
  if (!("OTPCredential" in window) || !box.form) return;
  const ac = new AbortController();
  box.form.addEventListener("submit", () => ac.abort());
  navigator.credentials.get({otp: {transport: ["sms"]}, signal: ac.signal})
    .then(otp => { if (otp && otp.code) { box.value = otp.code; box.form.requestSubmit ? box.form.requestSubmit() : box.form.submit(); } })
    .catch(() => {});
})();


/* v3.30: photo viewer for a property's photos (opened by clicking the big photo or "See all photos") */
(function () {
  function setup(dlg) {
    const thumbs = [...dlg.querySelectorAll("[data-gv-i]")], img = dlg.querySelector("[data-gv-img]"),
          cap = dlg.querySelector("[data-gv-cap]"), n = dlg.querySelector("[data-gv-n]"), full = dlg.querySelector("[data-gv-full]");
    let i = 0;
    function show(k) {
      if (!thumbs.length) return;
      i = (k + thumbs.length) % thumbs.length;
      const t = thumbs[i];
      img.src = t.dataset.src; full.href = t.dataset.src; cap.textContent = t.dataset.cap || "";
      n.textContent = `${i + 1} / ${thumbs.length}`;
      thumbs.forEach((b, j) => b.classList.toggle("on", j === i));
      t.scrollIntoView({block: "nearest", inline: "center"});
    }
    dlg.addEventListener("click", e => {
      const s = e.target.closest("[data-gv-step]"); if (s) { show(i + +s.dataset.gvStep); return; }
      const t = e.target.closest("[data-gv-i]"); if (t) { show(+t.dataset.gvI); return; }
      if (e.target === dlg) dlg.close();
    });
    dlg.addEventListener("keydown", e => {
      const rtl = document.documentElement.dir === "rtl";
      if (e.key === "ArrowRight") show(i + (rtl ? -1 : 1));
      if (e.key === "ArrowLeft") show(i + (rtl ? 1 : -1));
    });
    let x0 = null;
    img.addEventListener("touchstart", e => { x0 = e.touches[0].clientX; }, {passive: true});
    img.addEventListener("touchend", e => { if (x0 === null) return; const dx = e.changedTouches[0].clientX - x0; if (Math.abs(dx) > 40) show(i + (dx < 0 ? 1 : -1)); x0 = null; });
    return show;
  }
  const shows = {};
  document.addEventListener("click", e => {
    const o = e.target.closest("[data-gallery-open]"); if (!o) return;
    const dlg = document.getElementById(o.dataset.galleryOpen); if (!dlg) return;
    e.preventDefault();
    shows[dlg.id] = shows[dlg.id] || setup(dlg);
    dlg.showModal(); shows[dlg.id](+(o.dataset.galleryIndex || 0));
  });
})();
