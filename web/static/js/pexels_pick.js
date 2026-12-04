/* Photos tab → "Find photos on Pexels": search through our server, tick up to 12, add them to this property. */
(function () {
  const box = document.getElementById("px"); if (!box) return;
  const D = box.dataset, grid = document.getElementById("pxGrid"), msg = document.getElementById("pxMsg"),
        q = document.getElementById("pxQ"), more = document.getElementById("pxMore"), add = document.getElementById("pxAdd"),
        count = document.getElementById("pxCount"), MAX = 12;
  let page = 1, last = "", loaded = false;
  const esc = s => String(s == null ? "" : s).replace(/[&<>"']/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}[c]));
  function upd() {
    const n = grid.querySelectorAll("input:checked").length;
    add.disabled = !n; count.textContent = n ? count.dataset.tpl.replace("%s", n) : "";
    grid.querySelectorAll("input:not(:checked)").forEach(i => { i.disabled = n >= MAX; });
  }
  function search(text, append) {
    text = (text || "").trim(); if (!text) return;
    if (!append) { page = 1; grid.innerHTML = ""; } last = text;
    msg.textContent = D.loading; more.hidden = true;
    fetch(`${D.url}?q=${encodeURIComponent(text)}&page=${page}`, {credentials: "same-origin"})
      .then(r => r.json().then(j => ({ok: r.ok, j})))
      .then(({ok, j}) => {
        if (!ok) { msg.textContent = `${D.err} ${j.error || ""}`; return; }
        msg.textContent = (!j.items.length && !append) ? D.none : "";
        grid.insertAdjacentHTML("beforeend", j.items.map(p =>
          `<label class="pxit" title="${esc(p.alt)}"><input type="checkbox" name="pexels" value="${p.id}"><img src="${esc(p.thumb)}" alt="${esc(p.alt)}" loading="lazy">`
          + `<span>📷 ${esc(p.credit)}</span></label>`).join(""));
        more.hidden = !j.more; upd();
      })
      .catch(() => { msg.textContent = D.err; });
  }
  grid.addEventListener("change", upd);
  document.getElementById("pxSearch").addEventListener("submit", e => { e.preventDefault(); search(q.value); });
  box.querySelectorAll("[data-pxq]").forEach(b => b.addEventListener("click", () => { q.value = b.dataset.pxq; search(q.value); }));
  more.addEventListener("click", () => { page += 1; search(last, true); });
  document.getElementById("pxForm").addEventListener("submit", () => { add.disabled = true; add.textContent = "…"; });
  document.querySelectorAll('[data-dialog="pxDlg"]').forEach(b => b.addEventListener("click", () => { if (!loaded) { loaded = true; search(q.value); } }));
})();
