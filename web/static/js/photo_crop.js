/* Console → Appearance: crop a photo to the shape of the place it is used in (Cropper.js). */
(function () {
  const dlg = document.getElementById("cropDlg"), img = document.getElementById("cropImg"), box = document.getElementById("crop");
  if (!dlg || !window.Cropper) return;
  const aspects = JSON.parse(box.dataset.aspects || "{}");
  let cropper = null, mode = null, slot = "hero", recropAction = "", startData = null, objectUrl = null;

  function setRatio(r) {
    box.querySelectorAll("[data-ratio]").forEach(b => b.classList.toggle("primary", b.dataset.ratio === r));
    cropper && cropper.setAspectRatio(r === "free" ? NaN : r === "slot" ? (aspects[slot] || 1.6) : +r);
  }
  function open(src, s, data) {
    slot = s; startData = data;
    if (cropper) { cropper.destroy(); cropper = null; }
    img.onload = () => {
      cropper = new Cropper(img, {viewMode: 1, autoCropArea: 1, aspectRatio: aspects[slot] || 1.6, background: false, responsive: true,
        ready() { if (startData && startData.w) cropper.setData({x: startData.x, y: startData.y, width: startData.w, height: startData.h}); }});
      box.querySelectorAll("[data-ratio]").forEach(b => b.classList.toggle("primary", b.dataset.ratio === "slot"));
    };
    img.src = src;
    dlg.showModal();
  }
  function data() { const d = cropper.getData(true); return JSON.stringify({x: d.x, y: d.y, w: d.width, h: d.height}); }

  /* new upload: open the tool as soon as a file is chosen */
  const up = document.getElementById("upForm"), file = document.getElementById("upFile"), crop = document.getElementById("upCrop");
  if (up) {
    file.addEventListener("change", () => {
      crop.value = "";
      if (!file.files[0]) return;
      if (objectUrl) URL.revokeObjectURL(objectUrl);
      objectUrl = URL.createObjectURL(file.files[0]);
      mode = "upload"; open(objectUrl, document.getElementById("upSlot").value, null);
    });
    up.addEventListener("submit", e => {
      if (file.files[0] && !crop.value && mode !== "sent") { e.preventDefault(); mode = "upload"; open(objectUrl || URL.createObjectURL(file.files[0]), document.getElementById("upSlot").value, null); }
    });
  }
  /* existing photo: change its crop */
  document.addEventListener("click", e => {
    const b = e.target.closest("[data-recrop]"); if (!b) return;
    let d = null; try { d = JSON.parse(b.dataset.crop || "null"); } catch (err) { d = null; }
    mode = "recrop"; recropAction = b.dataset.action; open(b.dataset.src, b.dataset.slot, d && d.w ? d : null);
  });

  box.querySelectorAll("[data-ratio]").forEach(b => b.addEventListener("click", () => setRatio(b.dataset.ratio)));
  box.querySelectorAll("[data-zoom]").forEach(b => b.addEventListener("click", () => cropper && cropper.zoom(+b.dataset.zoom)));
  box.querySelector("[data-crop-reset]").addEventListener("click", () => cropper && cropper.reset());

  function finish(whole) {
    if (mode === "upload") {
      crop.value = whole ? "" : data(); mode = "sent"; dlg.close(); up.requestSubmit ? up.requestSubmit() : up.submit();
    } else if (mode === "recrop") {
      const f = document.getElementById("recropForm"); f.action = recropAction;
      document.getElementById("recropData").value = whole ? "" : data();
      document.getElementById("recropReset").value = whole ? "1" : "";
      dlg.close(); f.submit();
    }
  }
  document.getElementById("cropOk").addEventListener("click", () => finish(false));
  document.getElementById("cropNone").addEventListener("click", () => finish(true));
  dlg.addEventListener("close", () => { if (mode === "upload") mode = null; });
})();
