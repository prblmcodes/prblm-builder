/* prblm-builder — the page canvas (PRBLM_BUILDER_PAGE_CANVAS, 2.1): for page types without
   a StreamField, the editor's first tab shows the whole page and a click on a part of it
   opens the fields it shows.

   The page is rendered by the server from the editor's unsaved form (POSTed as is, like
   Wagtail's preview panel), with the places that show a field marked `data-prblm-part`.
   It's re-rendered whenever the form changes. Every field stays inside Wagtail's edit
   form (the sidebar's Page list; the dialog borrows a panel while it's open), so Save
   draft / Publish save the page exactly as Wagtail would. */
(function () {
  "use strict";
  var root = document.querySelector(".pc-root");
  if (!root || root.dataset.pcBound) return;
  root.dataset.pcBound = "1";
  var CFG = {};
  try { CFG = JSON.parse(document.getElementById("pc-config").textContent) || {}; } catch (e) {}
  var CANVAS_W = parseInt(CFG.canvasWidth, 10) || 1280;
  var form = root.closest("form") || document.querySelector("form[data-edit-form]");
  var wrap = root.querySelector(".pb-wrap");
  var host = root.querySelector("[data-pc-page]");
  var loading = root.querySelector("[data-pc-loading]");
  var statusEl = root.querySelector("[data-pc-status]");
  var note = root.querySelector("[data-pc-note]");
  var modal = root.querySelector("[data-pb-modal]");
  var dialog = root.querySelector("#pc-edit");
  var body = root.querySelector("[data-pc-edit-body]");
  var title = root.querySelector("[data-pb-edit-title]");
  var frame = null;
  if (!form) return;

  /* ---------- the form, as Wagtail's preview sends it (files left out) ---------- */
  function serialize() {
    var out = new URLSearchParams();
    new FormData(form).forEach(function (v, k) { if (typeof v === "string") out.append(k, v); });
    return out.toString();
  }

  /* ---------- rendering ---------- */
  var busy = false, again = false, lastSent = null;
  function render() {
    if (busy) { again = true; return; }
    busy = true; again = false;
    var data = serialize();
    lastSent = data;
    fetch(CFG.render, {
      method: "POST", body: data, credentials: "same-origin",
      headers: { "Content-Type": "application/x-www-form-urlencoded", "X-Requested-With": "XMLHttpRequest" }
    })
      .then(function (r) { return r.json(); })
      .then(function (res) {
        if (res.ok) { failed(null); problem(""); show(res.html); }
        else if (res.invalid) problem(res.error || "");
        else failed(res.error || "unknown error");
      })
      .catch(function (e) { failed(String(e && e.message || e)); })
      .then(function () { busy = false; if (again) render(); });
  }
  function problem(msg) {
    statusEl.hidden = !msg;
    statusEl.textContent = msg ? "The page isn't updated while a field can't be used: " + msg : "";
  }
  function failed(error) {
    root.classList.toggle("pc-failed", !!error);
    note.hidden = !error;
    if (error) note.querySelector("[data-pc-error]").textContent = error;
  }

  // A new frame loads behind the current one and replaces it when ready, at the same
  // scroll position, so typing doesn't make the page flash or jump.
  function show(html) {
    var next = document.createElement("iframe");
    next.className = "pc-frame pc-frame-next";
    next.title = "The page";
    next.setAttribute("tabindex", "-1");
    var y = 0;
    try { y = frame ? frame.contentWindow.scrollY : 0; } catch (e) {}
    next.addEventListener("load", function () {
      if (!next.srcdoc) return;
      size(next);
      try { next.contentWindow.scrollTo(0, y); } catch (e) {}
      wire(next);
      if (frame && frame !== next) frame.remove();
      frame = next;
      next.classList.remove("pc-frame-next");
      if (loading) { loading.remove(); loading = null; }
    });
    host.appendChild(next);
    size(next);
    next.srcdoc = html;
  }
  // Rendered at a desktop width (PRBLM_BUILDER_CANVAS_WIDTH), scaled to fit, as tall as
  // the canvas: the page scrolls inside it, like a browser window.
  function size(f) {
    f = f || frame;
    if (!f || !host.clientWidth) return;
    var s = host.clientWidth / CANVAS_W;
    f.style.width = CANVAS_W + "px";
    f.style.height = Math.round(host.clientHeight / s) + "px";
    f.style.transform = "scale(" + s + ")";
    f._pcScale = s;
  }

  /* ---------- in the page: outline on hover, click to edit, nothing navigates ---------- */
  var MARK = "[data-prblm-part]";
  function rectOf(el) {
    var win = el.ownerDocument.defaultView;
    if (win.getComputedStyle(el).display === "contents") {
      var r = el.ownerDocument.createRange();
      r.selectNodeContents(el);
      return r.getBoundingClientRect();
    }
    return el.getBoundingClientRect();
  }
  function wire(f) {
    var d = f.contentDocument;
    if (!d || !d.body) return;
    var st = d.createElement("style");
    var s = f._pcScale || 1;
    st.textContent = MARK + "{cursor:pointer}" +
      "#pc-mark{position:fixed;z-index:2147483647;pointer-events:none;display:none;box-sizing:border-box;" +
      "border:" + Math.max(2, Math.round(2 / s)) + "px solid #2e6bd9;border-radius:3px;background:rgba(46,107,217,.06)}" +
      "#pc-mark span{position:absolute;left:-2px;bottom:100%;margin-bottom:2px;background:#2e6bd9;color:#fff;" +
      "font:600 " + Math.round(12 / s) + "px/1.5 system-ui,sans-serif;padding:1px " + Math.round(7 / s) + "px;" +
      "border-radius:3px;white-space:nowrap;letter-spacing:normal;text-transform:none}" +
      "#pc-mark.pc-below span{bottom:auto;top:100%;margin:2px 0 0}";
    (d.head || d.documentElement).appendChild(st);
    var mark = d.createElement("div");
    mark.id = "pc-mark";
    mark.innerHTML = "<span></span>";
    d.body.appendChild(mark);
    var current = null;
    function place() {
      if (!current || !current.isConnected) { mark.style.display = "none"; return; }
      var r = rectOf(current);
      if (!r.width && !r.height) { mark.style.display = "none"; return; }
      mark.style.display = "block";
      mark.style.left = (r.left - 3) + "px"; mark.style.top = (r.top - 3) + "px";
      mark.style.width = (r.width + 6) + "px"; mark.style.height = (r.height + 6) + "px";
      mark.classList.toggle("pc-below", r.top < 30 / s);
    }
    d.addEventListener("mousemove", function (e) {
      var el = e.target && e.target.closest ? e.target.closest(MARK) : null;
      if (el === current) return;
      current = el;
      if (el) mark.firstChild.textContent = el.getAttribute("data-prblm-label") || CFG.parts[el.getAttribute("data-prblm-part")] || "";
      place();
    }, true);
    d.addEventListener("mouseleave", function () { current = null; place(); });
    d.defaultView.addEventListener("scroll", place, { passive: true });
    d.addEventListener("click", function (e) {
      e.preventDefault(); e.stopPropagation();
      var el = e.target && e.target.closest ? e.target.closest(MARK) : null;
      if (el) open(el.getAttribute("data-prblm-part"));
    }, true);
    d.addEventListener("auxclick", function (e) { e.preventDefault(); }, true);
    d.addEventListener("submit", function (e) { e.preventDefault(); e.stopPropagation(); }, true);
  }

  /* ---------- the dialog: borrows the part's panel from the sidebar ---------- */
  var openPart = null, spot = null, lastFocus = null;
  function open(id) {
    var part = root.querySelector('.pc-part[data-part="' + String(id).replace(/"/g, "") + '"]');
    if (!part) return;
    if (openPart) close(true);
    lastFocus = document.activeElement;
    if (root.classList.contains("pb-sheet-open")) sidebar.close();
    spot = document.createComment("pc-part");
    part.parentNode.insertBefore(spot, part);
    body.appendChild(part);
    openPart = part;
    title.textContent = (CFG.parts || {})[id] || part.dataset.label || "Edit";
    modal.hidden = false;
    document.documentElement.classList.add("pb-modal-open");
    wrap.setAttribute("inert", "");
    // The first field gets the focus — unless it's a date / time field, whose picker
    // would pop open over the dialog.
    var first = part.querySelector("input:not([type=hidden]), textarea, select, [contenteditable=true]");
    if (first && first.closest('[class*="w-field--date"], [class*="w-field--time"]')) first = null;
    try { (first || dialog).focus({ preventScroll: true }); } catch (e) {}
  }
  function close(switching) {
    if (!openPart) return;
    spot.parentNode.insertBefore(openPart, spot);
    spot.remove();
    openPart = null; spot = null;
    if (switching) return;
    modal.hidden = true;
    document.documentElement.classList.remove("pb-modal-open");
    wrap.removeAttribute("inert");
    try { (lastFocus || root).focus({ preventScroll: true }); } catch (e) {}
    lastFocus = null;
    check();
  }
  dialog.querySelectorAll("[data-pb-close]").forEach(function (b) {
    b.addEventListener("click", function () { close(); });
  });
  var backdrop = modal.querySelector("[data-pb-backdrop]"), downOnBackdrop = false;
  backdrop.addEventListener("mousedown", function () { downOnBackdrop = true; });
  document.addEventListener("mouseup", function (e) {
    if (downOnBackdrop && e.target === backdrop) close();
    downOnBackdrop = false;
  });
  document.addEventListener("keydown", function (e) {
    if (e.key === "Escape" && openPart && !e.defaultPrevented) close();
  });

  /* ---------- re-render when the form changes (any widget: polled, like Wagtail's preview) */
  var timer = null;
  function check() {
    var now = serialize();
    if (now === lastSent) return;
    clearTimeout(timer);
    timer = setTimeout(render, 350);
  }
  setInterval(check, 600);

  /* ---------- sidebar width (shared with the builder) ---------- */
  var W_KEY = "prblm-builder:width", width = 300;
  try { var saved = JSON.parse(window.localStorage.getItem(W_KEY) || "{}"); if (saved.list) width = saved.list; } catch (e) {}
  function applyWidth() { wrap.style.setProperty("--pb-pal", width + "px"); }
  applyWidth();
  var divider = root.querySelector(".pb-divider"), dragging = false;
  divider.addEventListener("pointerdown", function (e) {
    dragging = true; root.classList.add("pb-dragging");
    try { divider.setPointerCapture(e.pointerId); } catch (x) {}
    e.preventDefault();
  });
  window.addEventListener("pointermove", function (e) {
    if (!dragging) return;
    width = Math.round(Math.max(200, Math.min(700, e.clientX - wrap.getBoundingClientRect().left)));
    applyWidth(); size();
  });
  window.addEventListener("pointerup", function () {
    if (!dragging) return;
    dragging = false; root.classList.remove("pb-dragging");
    try { var all = JSON.parse(window.localStorage.getItem(W_KEY) || "{}"); all.list = width; window.localStorage.setItem(W_KEY, JSON.stringify(all)); } catch (e) {}
    size();
  });
  // Re-fit whenever the canvas area changes size, not only the window (Wagtail's preview /
  // comments panel, its menu, the sidebar hidden or shown).
  window.prblmOnResize(host, function () { size(); });
  // Hide / show the sidebar (remembered), a full-screen sheet on phones: sidebar.js.
  var sidebar = window.prblmSidebar(root);
  // The tab was hidden while the page loaded (e.g. the editor opened on Promote): re-fit.
  var tabPanel = root.closest('[role="tabpanel"]');
  if (tabPanel && window.MutationObserver) {
    new MutationObserver(function () { if (!tabPanel.hidden) setTimeout(function () { size(); }, 30); })
      .observe(tabPanel, { attributes: true, attributeFilter: ["hidden"] });
  }

  /* ---------- start ---------- */
  // A save that came back with errors: show the Page list (the fields are there).
  if (root.querySelector(".pc-fields .error-message, .pc-fields [aria-invalid='true']")) {
    var bad = root.querySelector(".pc-fields .error-message, .pc-fields [aria-invalid='true']");
    try { bad.scrollIntoView({ block: "center" }); } catch (e) {}
  }
  render();
})();
