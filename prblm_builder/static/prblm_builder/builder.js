/* prblm-builder — the page editor's Content tab: a drag-and-drop canvas over Wagtail's own
   StreamField form.

   Wagtail's StreamField form stays the single source of truth: adding, moving, duplicating
   and deleting sections call its JavaScript (insert / moveBlock / deleteBlock), and a
   section's fields are edited in that same form, shown one section at a time in the
   section dialog. Save draft / Publish save the page exactly as Wagtail would.

   Each section on the canvas is an iframe rendered from the section's current form values
   (POSTed to the preview view, shown with `srcdoc`), so it updates while you type. */
(function () {
  "use strict";
  var root = document.querySelector(".pb-root");
  if (!root || root.dataset.pbBound) return;
  root.dataset.pbBound = "1";
  var CFG = {};
  try { CFG = JSON.parse(document.getElementById("pb-config").textContent) || {}; } catch (e) {}
  var FIELD = CFG.field;
  var form = root.closest("form") || document.querySelector("form[data-edit-form]");
  var wrap = root.querySelector(".pb-wrap");
  var canvas = root.querySelector("#pb-canvas");
  var empty = root.querySelector("#pb-empty");
  var toast = root.querySelector("#pb-toast");
  var modal = root.querySelector("[data-pb-modal]");
  var editTab = root.querySelector("#pb-edit");             // the section dialog
  var editTabs = root.querySelector("[data-pb-edit-tabs]"); // its Content | Settings tabs
  var editTitle = root.querySelector("[data-pb-edit-title]");
  var settingsBox = root.querySelector("[data-pb-settings]");
  var LABELS = CFG.labels || {};
  var SETTINGS = CFG.settings || {};
  var CANVAS_W = parseInt(CFG.canvasWidth, 10) || 1280;   // PRBLM_BUILDER_CANVAS_WIDTH
  var CANVAS_H = parseInt(CFG.canvasHeight, 10) || 900;   // PRBLM_BUILDER_CANVAS_HEIGHT
  var OVERLAP = CFG.canvasOverlap !== false;               // PRBLM_BUILDER_CANVAS_OVERLAP
  var stream = null;                                       // Wagtail's StreamBlock object

  function uuid() {
    return (window.crypto && crypto.randomUUID && crypto.randomUUID()) ||
      "xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx".replace(/[xy]/g, function (c) {
        var r = (Math.random() * 16) | 0; return (c === "x" ? r : (r & 0x3) | 0x8).toString(16);
      });
  }
  function showToast(msg, ok) {
    toast.textContent = msg; toast.className = "pb-toast pb-show " + (ok === false ? "pb-err" : "pb-ok");
    clearTimeout(showToast.t);
    showToast.t = setTimeout(function () { toast.className = "pb-toast"; }, 3200);
  }

  /* ---------- what the save needs to know about new sections (forms.LayoutBuilderForm) ---------- */
  function hiddenJSON(name) {
    var input = form && form.querySelector('input[name="' + name + '"]');
    try { return JSON.parse((input && input.value) || "{}") || {}; } catch (e) { return {}; }
  }
  var SEEDED = hiddenJSON("_pb_seeded");      // {id: {hash, fields}}: added with demo content
  var COPIES = hiddenJSON("_pb_copies");      // {id: source id}: duplicated / pasted
  function writeHidden() {
    if (!form) return;
    [["_pb_seeded", SEEDED], ["_pb_copies", COPIES]].forEach(function (p) {
      var input = form.querySelector('input[name="' + p[0] + '"]');
      if (input) input.value = Object.keys(p[1]).length ? JSON.stringify(p[1]) : "";
    });
  }
  // Sections that still show demo content ("Not edited yet"), until their content changes.
  var UNEDITED = {};
  (CFG.unedited || []).forEach(function (id) { UNEDITED[id] = true; });
  Object.keys(SEEDED).forEach(function (id) { UNEDITED[id] = true; });
  var NEW = {};                                // added in this editing session (not saved yet)
  Object.keys(SEEDED).concat(Object.keys(COPIES)).forEach(function (id) { NEW[id] = true; });

  /* ---------- the StreamField ---------- */
  function children() { return stream ? stream.children : []; }
  function childById(id) {
    var list = children();
    for (var i = 0; i < list.length; i++) if (String(list[i].id) === String(id)) return list[i];
    return null;
  }
  function indexOfId(id) {
    var list = children();
    for (var i = 0; i < list.length; i++) if (String(list[i].id) === String(id)) return i;
    return -1;
  }
  // Tell Wagtail the form changed (unsaved-changes warning, auto-save in Wagtail 8.1+).
  function touched() {
    writeHidden();
    var count = form && form.querySelector('input[name="' + FIELD + '-count"]');
    try { (count || form).dispatchEvent(new Event("change", { bubbles: true })); } catch (e) {}
  }
  // A section's current form fields (by name; Wagtail names them "<field>-<n>-…").
  function sectionFields(child) {
    var prefix = child.prefix + "-", out = [];
    if (!form) return out;
    form.querySelectorAll('[name^="' + prefix + '"]').forEach(function (el) {
      if (el.disabled || !el.name) return;
      if ((el.type === "checkbox" || el.type === "radio") && !el.checked) return;
      if (el.tagName === "SELECT" && el.multiple) {
        Array.prototype.forEach.call(el.selectedOptions, function (o) { out.push([el.name, o.value]); });
      } else if (el.type !== "file") {
        out.push([el.name, el.value]);
      }
    });
    return out;
  }
  function signature(child) {
    var prefix = child.prefix + "-";
    return sectionFields(child).filter(function (p) {
      var rest = p[0].slice(prefix.length);
      return rest !== "order" && rest !== "deleted";
    }).map(function (p) { return p[0].slice(prefix.length) + "=" + p[1]; }).join("\n");
  }

  /* ---------- preview frames: fit, overlap, spacing (shared code: frames.js) ---------- */
  var measureFrame = window.prblmFrames.measureFrame;
  function setClear(frame, host, on, m, s, chrome) {
    var d = frame.contentDocument, st = d.getElementById("pb-clear");
    if (on && !frame._pbBg) frame._pbBg = window.prblmFrames.pageBackground(d);
    if (on && !st && d.head) {
      st = d.createElement("style"); st.id = "pb-clear";
      st.textContent = "html,body{background:transparent!important}";
      d.head.appendChild(st);
    }
    if (!on && st) st.remove();
    frame.classList.toggle("pb-frame-clear", on);
    if (!on) { host.style.background = ""; return; }
    if (chrome) { host.style.background = "transparent"; return; }
    var a = Math.round(m.above * s), b = Math.round((m.height - m.below) * s), bg = frame._pbBg;
    host.style.background = "linear-gradient(to bottom,transparent " + a + "px," + bg + " " + a + "px," +
                            bg + " " + b + "px,transparent " + b + "px)";
  }
  // Each frame renders at a fixed desktop width (the column is too narrow for the real one)
  // and is scaled to fit; it keeps at least CANVAS_H of viewport (for vh sizes) and is
  // shifted so only the measured part shows.
  function fitFrame(frame, chrome) {
    try {
      var host = frame.closest(".pb-sec") || frame.closest(".pb-chrome");
      var d = frame.contentDocument;
      if (!host || !d || !d.body || d.readyState === "loading") return;
      var around = host.classList.contains("pb-around");
      var s = (host.clientWidth || CANVAS_W) / CANVAS_W;
      frame.style.width = CANVAS_W + "px";
      var cur = parseFloat(frame.style.height) || 0;
      if (cur < CANVAS_H) { frame.style.height = CANVAS_H + "px"; cur = CANVAS_H; }
      var m = measureFrame(frame, chrome);
      if (chrome || around) {
        var blank = !m.height || (!(d.body.innerText || "").trim() &&
                                  !d.body.querySelector("img,svg,picture,video,iframe,canvas"));
        host.classList.toggle("pb-chrome-empty", blank);
        if (blank) { host.style.height = "0px"; return; }
      }
      var want = Math.max(CANVAS_H, m.top + m.height);
      if (want > cur && (frame._pbGrow = (frame._pbGrow || 0) + 1) > 3) want = cur;
      if (want !== cur) frame.style.height = want + "px";
      frame.style.transform = "scale(" + s + ")" + (m.top ? " translateY(" + (-m.top) + "px)" : "");
      host.style.height = Math.round(m.height * s) + "px";
      var overlay = OVERLAP && chrome && m.overlay && host.dataset.chrome === "header";
      var reach = OVERLAP && !chrome && !!(m.above || m.below);
      setClear(frame, host, overlay || reach, m, s, chrome);
      host.classList.toggle("pb-chrome-overlay", !!overlay);
      host.classList.toggle("pb-pokes-down", OVERLAP && !chrome && !!m.below);
      host._pbM = { mt: m.mt || 0, mb: m.mb || 0, collapse: !!m.collapse, s: s, pad: m.pad,
                    above: OVERLAP ? m.above || 0 : 0, below: OVERLAP ? m.below || 0 : 0, overlay: !!overlay };
      if (host.classList.contains("pb-selected")) drawSpace(host);
      queueGaps();
    } catch (e) {}
  }
  // Neighbouring sections' margins merge on a live page; each frame counts its own, so
  // overlap each section with the one before it by the smaller margin.
  var gapsQueued = false;
  function queueGaps() {
    if (gapsQueued) return; gapsQueued = true;
    requestAnimationFrame(function () { gapsQueued = false; applyGaps(); });
  }
  function applyGaps() {
    var hosts = [];
    function part(name) { return root.querySelector('.pb-chrome[data-chrome="' + name + '"]'); }
    function usable(h) { return h && !h.hidden && !h.classList.contains("pb-chrome-empty") && h._pbM; }
    if (usable(part("header"))) hosts.push(part("header"));
    if (usable(part("above"))) hosts.push(part("above"));
    Array.prototype.forEach.call(sections(), function (sec) { hosts.push(sec); });
    if (usable(part("below"))) hosts.push(part("below"));
    if (usable(part("footer"))) hosts.push(part("footer"));
    var prev = null;
    hosts.forEach(function (h) {
      var m = h._pbM, overlap = 0, p = prev && prev._pbM;
      if (p && m && p.overlay && (h.classList.contains("pb-sec") || h.dataset.chrome === "above")) {
        overlap = prev.offsetHeight;
      } else if (p && m) {
        if (m.collapse && p.collapse) overlap = Math.min(p.mb, m.mt) * m.s;
        overlap += (p.below || 0) * p.s + (m.above || 0) * m.s;
      }
      h.style.marginTop = overlap ? (-Math.round(overlap)) + "px" : "";
      prev = m ? h : null;
    });
  }
  function fit(frame) { fitFrame(frame, false); }
  function fitChrome(frame) { fitFrame(frame, true); }
  function refitAll() {
    canvas.querySelectorAll(".pb-frame").forEach(fit);
    root.querySelectorAll(".pb-chrome-frame").forEach(fitChrome);
    root.querySelectorAll(".pb-around-frame").forEach(fit);
  }
  // Re-fit until the height settles (fonts, late layout), then stop; capped at ~6s.
  function settle(frame, fn) {
    clearInterval(frame._pbSettle);
    var host = frame.closest(".pb-sec") || frame.closest(".pb-chrome") || frame.closest(".pb-thumb");
    var last = -1, stable = 0, n = 0;
    fn(frame);
    frame._pbSettle = setInterval(function () {
      fn(frame);
      var h = host ? host.offsetHeight : 0;
      if (h === last) { if (++stable >= 2) clearInterval(frame._pbSettle); } else { stable = 0; last = h; }
      if (++n > 24) clearInterval(frame._pbSettle);
    }, 250);
  }
  // Keep a frame fitted: size changes, images, web fonts, DOM changes (throttled).
  function watchFrame(frame, fn) {
    var d = frame.contentDocument, win = d && d.defaultView;
    if (!d || !win) return;
    var queued = false;
    function later() {
      if (queued) return; queued = true;
      win.requestAnimationFrame(function () { queued = false; fn(frame); });
    }
    try {
      if (window.ResizeObserver) {
        var ro = new ResizeObserver(later);
        ro.observe(d.documentElement); if (d.body) ro.observe(d.body);
        var start = d.querySelector("template[data-prblm-start]");
        if (start && start.parentElement) ro.observe(start.parentElement);
      }
      d.addEventListener("load", later, true);
      if (d.fonts && d.fonts.ready) d.fonts.ready.then(later);
      if (window.MutationObserver && d.body) {
        new MutationObserver(later).observe(d.body, { childList: true, subtree: true, attributes: true,
                                                      attributeFilter: ["class", "style", "hidden", "open"] });
      }
    } catch (e) {}
  }

  /* ---------- section previews: the section's current form values, POSTed ---------- */
  var csrf = form && form.querySelector('input[name="csrfmiddlewaretoken"]');
  function loadPreview(sec, force) {
    var child = childById(sec.dataset.id);
    if (!child) return;
    var sig = signature(child);
    if (!force && sec._pbSig === sig) return;
    sec._pbSig = sig;
    if (sec._pbFirstSig === undefined) sec._pbFirstSig = sig;
    markEdited(sec, sig !== sec._pbFirstSig);
    var body = new FormData(), prefix = child.prefix + "-", to = FIELD + "-0-";
    if (csrf) body.append("csrfmiddlewaretoken", csrf.value);
    body.append(FIELD + "-count", "1");
    sectionFields(child).forEach(function (p) {
      var rest = p[0].slice(prefix.length);
      body.append(to + rest, rest === "order" ? "0" : rest === "deleted" ? "" : p[1]);
    });
    var seq = sec._pbSeq = (sec._pbSeq || 0) + 1;
    fetch(CFG.preview + "?" + CFG.scope, { method: "POST", body: body, credentials: "same-origin" })
      .then(function (r) { return r.text(); })
      .then(function (html) {
        if (seq !== sec._pbSeq) return;
        sec.querySelector(".pb-frame").srcdoc = html;
      })
      .catch(function () {});
  }
  var io = ("IntersectionObserver" in window) ? new IntersectionObserver(function (es) {
    es.forEach(function (e) {
      if (!e.isIntersecting) return;
      var sec = e.target; io.unobserve(sec); sec._pbVisible = true; loadPreview(sec);
    });
  }, { rootMargin: "600px 0px" }) : null;
  function wirePreview(sec) {
    var frame = sec.querySelector(".pb-frame");
    frame.style.height = CANVAS_H + "px";
    frame.addEventListener("load", function () {
      if (!frame.srcdoc) return;
      frame._pbGrow = 0;
      settle(frame, fit);
      sec.classList.remove("pb-sec-loading");
      watchFrame(frame, fit);
    });
    if (io) io.observe(sec); else { sec._pbVisible = true; loadPreview(sec); }
  }

  /* ---------- sections on the canvas (one per StreamField child) ---------- */
  function svgIcon(inner) {
    return '<svg viewBox="0 0 24 24" width="17" height="17" fill="none" stroke="currentColor" stroke-width="2" ' +
           'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false">' + inner + "</svg>";
  }
  var ICON = {
    grab: svgIcon('<circle cx="9" cy="6" r="1.2"/><circle cx="15" cy="6" r="1.2"/><circle cx="9" cy="12" r="1.2"/>' +
                  '<circle cx="15" cy="12" r="1.2"/><circle cx="9" cy="18" r="1.2"/><circle cx="15" cy="18" r="1.2"/>'),
    up: svgIcon('<path d="M6 15l6-6 6 6"/>'),
    down: svgIcon('<path d="M6 9l6 6 6-6"/>'),
    edit: svgIcon('<path d="M12 20h9"/><path d="M16.5 3.5a2.1 2.1 0 0 1 3 3L7 19l-4 1 1-4z"/>'),
    copy: svgIcon('<rect x="9" y="9" width="11" height="11" rx="2"/><path d="M5 15V5a2 2 0 0 1 2-2h10"/>'),
    dup: svgIcon('<rect x="8" y="8" width="12" height="12" rx="2"/><path d="M4 16V6a2 2 0 0 1 2-2h10"/><path d="M14 11v6M11 14h6"/>'),
    del: svgIcon('<path d="M6 6l12 12M18 6L6 18"/>'),
  };
  function sections() { return canvas.querySelectorAll(".pb-sec"); }
  function sectionEl(id) { return canvas.querySelector('.pb-sec[data-id="' + String(id).replace(/"/g, "") + '"]'); }
  function labelFor(type) { return LABELS[type] || type; }

  function makeSection(child) {
    var el = document.createElement("section");
    var id = String(child.id);
    el.className = "pb-sec pb-sec-loading"; el.dataset.id = id; el.dataset.type = child.type;
    el.innerHTML =
      '<iframe class="pb-frame" title="' + labelFor(child.type).replace(/"/g, "&quot;") + ' preview" scrolling="no"></iframe>' +
      '<span class="pb-unedited" title="This section still has demo content — click ✎ to edit it">Not edited yet</span>' +
      '<div class="pb-sec-hit"></div>' +
      '<div class="pb-sec-bar">' +
        '<span class="pb-sec-name"></span>' +
        '<span class="pb-sec-ctrls">' +
          '<button type="button" class="pb-grab" data-act="grab" aria-label="Drag to move" data-tip="Drag to move this section">' + ICON.grab + "</button>" +
          '<button type="button" data-act="up" aria-label="Move up" data-tip="Move up">' + ICON.up + "</button>" +
          '<button type="button" data-act="down" aria-label="Move down" data-tip="Move down">' + ICON.down + "</button>" +
          '<button type="button" class="pb-edit-btn" data-act="edit" aria-label="Edit section" data-tip="Edit words, images and settings (or double-click)">' + ICON.edit + "</button>" +
          '<button type="button" data-act="copy" aria-label="Copy section" data-tip="Copy section (Ctrl/⌘+C)">' + ICON.copy + "</button>" +
          '<button type="button" data-act="dup" aria-label="Duplicate" data-tip="Duplicate (adds a copy right below)">' + ICON.dup + "</button>" +
          '<button type="button" class="pb-del" data-act="del" aria-label="Remove section" data-tip="Remove this section">' + ICON.del + "</button>" +
        "</span>" +
      "</div>";
    el.querySelector(".pb-sec-name").textContent = labelFor(child.type);
    el.querySelector(".pb-sec-name").insertAdjacentHTML("beforeend", NEW[id]
      ? ' <span class="pb-sec-tag pb-sec-tag-demo" title="Added since the last save">new</span>'
      : ' <span class="pb-sec-tag pb-sec-tag-live" title="Saved with the page">saved</span>');
    markEdited(el, false);
    wirePreview(el);
    return el;
  }
  function markEdited(sec, edited) {
    var show = !!UNEDITED[sec.dataset.id] && !edited;
    sec.classList.toggle("pb-is-unedited", show);
    updateFillHint();
  }

  // Bring the canvas in line with the StreamField: same sections, same order. Existing
  // section elements are kept (their previews too); only out-of-place ones are moved.
  function syncCanvas() {
    var list = children(), keep = {};
    list.forEach(function (child, i) {
      var id = String(child.id);
      keep[id] = true;
      var el = sectionEl(id) || makeSection(child);
      var at = canvas.querySelectorAll(".pb-sec")[i];
      if (at !== el) canvas.insertBefore(el, at || null);
      markStreamChild(child, i);
    });
    Array.prototype.slice.call(sections()).forEach(function (el) { if (!keep[el.dataset.id]) el.remove(); });
    canvas.querySelectorAll(".pb-sec-pending").forEach(function (el) { el.remove(); });
    refresh();
  }
  function refresh() {
    var secs = sections();
    empty.style.display = secs.length || canvas.querySelector(".pb-sec-pending") ? "none" : "";
    secs.forEach(function (c, i) {
      c.querySelector('[data-act="up"]').disabled = (i === 0);
      c.querySelector('[data-act="down"]').disabled = (i === secs.length - 1);
    });
    queueGaps();
    updateFillHint();
    paintMbar();
  }
  // Sections still holding demo text: a hint above the page that opens the first one.
  var fillHint = root.querySelector("#pb-fill-hint");
  function updateFillHint() {
    if (!fillHint) return;
    var left = canvas.querySelectorAll(".pb-sec.pb-is-unedited");
    fillHint.hidden = !left.length || !!editing;
    if (left.length) fillHint.querySelector("[data-pb-fill-text]").textContent =
      left.length + (left.length === 1 ? " section still has" : " sections still have") + " demo text.";
  }
  if (fillHint) fillHint.querySelector("[data-pb-fill]").addEventListener("click", function () {
    var first = canvas.querySelector(".pb-sec.pb-is-unedited");
    if (first) openEditor(first.dataset.id);
  });

  // Scroll the canvas (only the canvas) so a section is in view. The browser's own
  // "scroll into view" would also scroll the builder box and Wagtail's page sideways.
  function reveal(sec) {
    var stage = root.querySelector(".pb-stage");
    if (!sec || !stage) return;
    var s = stage.getBoundingClientRect(), r = sec.getBoundingClientRect();
    if (r.top < s.top + 10 || r.top > s.bottom - 80) stage.scrollBy({ top: r.top - s.top - 30, behavior: "smooth" });
  }
  function select(sec) {
    sections().forEach(function (s) { s.classList.toggle("pb-selected", s === sec); drawSpace(s); });
    paintMbar();
  }
  // Phones: the selected section's buttons sit in the bottom bar, not over the section.
  var mbarSec = root.querySelector("[data-pb-mbar-sec]");
  var MBAR = [["up", "Move up"], ["down", "Move down"], ["edit", "Edit section"], ["dup", "Duplicate"], ["del", "Remove section"]];
  if (mbarSec) {
    var mctrls = mbarSec.querySelector(".pb-mbar-ctrls");
    MBAR.forEach(function (it) {
      var b = document.createElement("button");
      b.type = "button"; b.dataset.mact = it[0]; b.setAttribute("aria-label", it[1]); b.title = it[1];
      b.innerHTML = ICON[it[0]];
      if (it[0] === "edit") b.className = "pb-edit-btn"; else if (it[0] === "del") b.className = "pb-del";
      mctrls.appendChild(b);
    });
    mctrls.addEventListener("click", function (e) {
      var b = e.target.closest("button[data-mact]"), sec = canvas.querySelector(".pb-sec.pb-selected");
      if (!b || !sec) return;
      act(sec, b.dataset.mact);
      if (b.dataset.mact === "up" || b.dataset.mact === "down") setTimeout(function () { reveal(sectionEl(sec.dataset.id)); }, 50);
    });
  }
  function paintMbar() {
    if (!mbarSec) return;
    var sec = canvas.querySelector(".pb-sec.pb-selected");
    mbarSec.hidden = !sec;
    if (!sec) return;
    var i = indexOfId(sec.dataset.id), n = children().length;
    mbarSec.querySelector("[data-pb-mbar-name]").textContent = labelFor(sec.dataset.type);
    mbarSec.querySelectorAll("button[data-mact]").forEach(function (b) {
      b.disabled = (b.dataset.mact === "up" && i <= 0) || (b.dataset.mact === "down" && i >= n - 1);
    });
  }
  // The selected section's spacing, like browser dev tools: margins (orange) and its outer
  // element's padding (green), as striped bands with their size.
  function band(sec, kind, side, top, px, s, title) {
    var b = document.createElement("div");
    b.className = "pb-space pb-space-" + kind + " pb-space-" + side;
    b.style.height = Math.max(2, Math.round(px * s)) + "px";
    b.style[side] = Math.round(top * s) + "px";
    b.innerHTML = '<span class="pb-space-label">' + (kind === "pad" ? "Padding" : "Space") + " · " +
                  Math.round(px) + "px</span>";
    b.title = title;
    sec.appendChild(b);
  }
  function drawSpace(sec) {
    Array.prototype.slice.call(sec.querySelectorAll(".pb-space")).forEach(function (b) { b.remove(); });
    var m = sec._pbM;
    if (!sec.classList.contains("pb-selected") || !m) return;
    var hint = "Next to another section, the larger of the two spaces is used.";
    if (m.mt >= 1) band(sec, "margin", "top", 0, m.mt, m.s, "Space above this section (its margin). " + hint);
    if (m.mb >= 1) band(sec, "margin", "bottom", 0, m.mb, m.s, "Space below this section (its margin). " + hint);
    var p = m.pad;
    if (p && p.top >= 1) band(sec, "pad", "top", Math.max(0, p.topAt), p.top, m.s,
                              "Space inside the top of this section (its padding).");
    if (p && p.bottom >= 1) band(sec, "pad", "bottom", Math.max(0, p.bottomAt), p.bottom, m.s,
                                 "Space inside the bottom of this section (its padding).");
  }

  /* ---------- the StreamField's own form, shown one section at a time ---------- */
  // Mark the StreamField's top-level parts so the CSS shows only the section being edited
  // (nested StreamFields inside a section keep their own controls).
  function markStreamChild(child, i) {
    if (child.element) child.element.classList.add("pb-top-child");
    var ins = stream.inserters && stream.inserters[i];
    if (ins && ins.element) ins.element.classList.add("pb-top-inserter");
  }
  function markStream() {
    if (stream.element) stream.element.classList.add("pb-stream");
    (stream.inserters || []).forEach(function (ins) { if (ins && ins.element) ins.element.classList.add("pb-top-inserter"); });
    children().forEach(markStreamChild);
  }
  function expand(child) {
    var section = child.element && child.element.querySelector(":scope > section, :scope > .w-panel");
    var content = section && section.querySelector(":scope > .w-panel__content");
    var toggle = child.toggleElement || (section && section.querySelector(":scope > .w-panel__header [data-panel-toggle]"));
    if (content && content.hidden && toggle) toggle.click();
  }

  var editing = null;          // id of the section open in the sidebar
  var moved = [];              // ⚙ setting fields shown under "Section settings": [el, parent, next]
  function fieldWrapper(child, name) {
    var b = child.block && child.block.childBlocks && child.block.childBlocks[name];
    var el = b && b.element;
    if (el && el.closest) return el.closest('[data-contentpath="' + name + '"]') || el;
    return child.element.querySelector('[data-contentpath="' + name + '"]');
  }
  function showSettings(child) {
    var meta = SETTINGS[child.type];
    if (!meta || !meta.names || !meta.names.length) return;
    meta.names.forEach(function (name) {
      var w = fieldWrapper(child, name);
      if (!w) return;
      moved.push([w, w.parentNode, w.nextSibling]);
      settingsBox.appendChild(w);
      var sw = meta.swatches && meta.swatches[name];
      var select = w.querySelector("select");
      if (sw && select && !w.querySelector(".pb-swatches")) addSwatches(w, select, sw);
    });
    // Wagtail 8.1's own settings area (BuilderSettingsMixin), now empty: hide it meanwhile.
    child.element.querySelectorAll("[data-block-settings]").forEach(function (area) {
      if (!area.querySelector("[data-contentpath]")) {
        var box = area.closest(".w-panel") && area.closest(".w-panel") !== child.element.querySelector(".w-panel") ? area.closest(".w-panel") : area;
        if (!box.hidden) { box.hidden = true; moved.push([box, null, null, "unhide"]); }
      }
    });
  }
  function restoreSettings() {
    moved.reverse().forEach(function (m) {
      if (m[3] === "unhide") { m[0].hidden = false; return; }
      if (m[1]) m[1].insertBefore(m[0], m[2] && m[2].parentNode === m[1] ? m[2] : null);
    });
    moved = [];
  }
  // The dialog's Content | Settings tabs: only for a section with settings.
  function showEditTab(name) {
    var has = moved.some(function (m) { return !m[3]; });
    editTabs.hidden = !has;
    if (!has) name = "content";
    editTabs.querySelectorAll("[data-edit-tab]").forEach(function (b) {
      b.setAttribute("aria-pressed", b.dataset.editTab === name ? "true" : "false");
    });
    editTab.querySelector(".pb-edit-body").hidden = name !== "content";
    settingsBox.hidden = name !== "settings";
    editTab.querySelector(".pb-edit-scroll").scrollTop = 0;
  }
  editTabs.querySelectorAll("[data-edit-tab]").forEach(function (b) {
    b.addEventListener("click", function () { showEditTab(b.dataset.editTab); });
  });
  // Background choices as colour swatches (the select stays, hidden, and holds the value).
  function addSwatches(wrapper, select, colors) {
    var box = document.createElement("div");
    box.className = "pb-swatches"; box.setAttribute("role", "radiogroup");
    var label = wrapper.querySelector("label");
    if (label) { label.id = label.id || select.id + "-label"; box.setAttribute("aria-labelledby", label.id); }
    Array.prototype.forEach.call(select.options, function (o) {
      if (!o.value) return;
      var b = document.createElement("button"); b.type = "button"; b.className = "pb-swatch";
      b.setAttribute("role", "radio"); b.dataset.value = o.value;
      var color = colors[o.value];
      b.innerHTML = (color ? '<span class="pb-swatch-chip" style="background:' + color + '"></span>' : "") + "<span></span>";
      b.lastChild.textContent = o.textContent;
      b.addEventListener("click", function () {
        select.value = o.value;
        select.dispatchEvent(new Event("change", { bubbles: true }));
        paint();
      });
      box.appendChild(b);
    });
    function paint() {
      box.querySelectorAll(".pb-swatch").forEach(function (b) {
        b.setAttribute("aria-checked", b.dataset.value === select.value ? "true" : "false");
      });
    }
    select.addEventListener("change", paint);
    paint();
    select.classList.add("pb-swatch-select");
    select.parentNode.insertBefore(box, select);
  }

  var lastFocus = null;
  function openEditor(id, tab) {
    var child = childById(id);
    if (!child) return;
    if (editing && editing !== String(id)) closeEditor(true);
    commitFields();
    if (!editing) lastFocus = document.activeElement;
    if (root.classList.contains("pb-sheet-open")) sidebar.close();
    editing = String(id);
    children().forEach(function (c) { if (c.element) c.element.classList.toggle("pb-active", c === child); });
    expand(child);
    editTitle.textContent = labelFor(child.type);
    showSettings(child);
    showEditTab(tab || "content");
    modal.hidden = false;
    document.documentElement.classList.add("pb-modal-open");
    wrap.setAttribute("inert", "");
    select(sectionEl(id));
    fieldBase = { id: editing, state: child.block.getState(), sig: signature(child) };
    lastSig = fieldBase.sig;
    clearInterval(pollTimer);
    pollTimer = setInterval(poll, 500);
    updateFillHint();
    var box = tab === "settings" ? settingsBox : editTab.querySelector(".pb-edit-body");
    var first = box.querySelector("input:not([type=hidden]), textarea, select:not(.pb-swatch-select), [contenteditable=true], .pb-swatch");
    try { (first || editTab).focus({ preventScroll: true }); } catch (e) {}
  }
  function closeEditor(switching) {
    if (!editing) return;
    poll();
    commitFields();
    clearInterval(pollTimer);
    restoreSettings();
    var sec = sectionEl(editing);
    editing = null;
    fieldBase = null;
    children().forEach(function (c) { if (c.element) c.element.classList.remove("pb-active"); });
    if (!switching) {
      modal.hidden = true;
      document.documentElement.classList.remove("pb-modal-open");
      wrap.removeAttribute("inert");
      // Show the result: scroll the canvas to the section and outline it for a moment.
      if (sec) {
        reveal(sec);
        sec.classList.remove("pb-flash"); void sec.offsetWidth; sec.classList.add("pb-flash");
        setTimeout(function () { sec.classList.remove("pb-flash"); }, 1600);
      }
      var back = sec && sec.querySelector('[data-act="edit"]');
      try { (back || lastFocus || root).focus({ preventScroll: true }); } catch (e) {}
      lastFocus = null;
    }
    updateFillHint();
  }
  // Done, ✕, or a click on the dimmed page (pressed and released there: not the end of a
  // text selection that started in a field).
  editTab.querySelectorAll("[data-pb-close]").forEach(function (b) {
    b.addEventListener("click", function () { closeEditor(); });
  });
  var backdrop = modal.querySelector("[data-pb-backdrop]"), downOnBackdrop = false;
  backdrop.addEventListener("mousedown", function () { downOnBackdrop = true; });
  document.addEventListener("mouseup", function (e) {
    if (downOnBackdrop && e.target === backdrop && editing) closeEditor();
    downOnBackdrop = false;
  });
  // The mouse wheel over the dimmed page scrolls what's under it (the canvas or the
  // sidebar; elsewhere the editor page), so you can look around without closing the dialog.
  // The builder is inert while the dialog is open, so the browser's hit testing skips it:
  // its scroll areas are matched by position instead.
  backdrop.addEventListener("wheel", function (e) {
    var target = null;
    wrap.querySelectorAll(".pb-stage, .pb-palette").forEach(function (el) {
      var r = el.getBoundingClientRect();
      if (!target && el.offsetParent && e.clientX >= r.left && e.clientX < r.right && e.clientY >= r.top && e.clientY < r.bottom) target = el;
    });
    target = target || document.scrollingElement || document.documentElement;
    var dy = e.deltaMode === 1 ? e.deltaY * 16 : e.deltaMode === 2 ? e.deltaY * target.clientHeight : e.deltaY;
    target.scrollBy({ top: dy, left: e.deltaX });
    e.preventDefault();
  }, { passive: false });

  /* ---------- moving and resizing the dialog ----------
     Drag the title bar to move it; drag any edge or corner to resize it. Where you put it
     lasts until the page reloads; the reset button or a double-click on the title bar puts
     it back in the centre at its normal size. */
  var placed = null;                      // {x, y, w, h} once moved or resized
  var MIN_W = 420, MIN_H = 300, MARGIN = 8;
  var resetBtn = editTab.querySelector("[data-pb-reset]");
  var editHead = editTab.querySelector(".pb-edit-head");
  function applyPlace() {
    editTab.classList.toggle("pb-placed", !!placed);
    if (resetBtn) resetBtn.hidden = !placed;
    if (!placed) { ["left", "top", "width", "height"].forEach(function (k) { editTab.style[k] = ""; }); return; }
    // Keep it on screen (the window may have shrunk since).
    var vw = window.innerWidth, vh = window.innerHeight;
    placed.w = Math.max(Math.min(MIN_W, vw - 2 * MARGIN), Math.min(placed.w, vw - 2 * MARGIN));
    placed.h = Math.max(Math.min(MIN_H, vh - 2 * MARGIN), Math.min(placed.h, vh - 2 * MARGIN));
    placed.x = Math.min(Math.max(MARGIN, placed.x), vw - MARGIN - placed.w);
    placed.y = Math.min(Math.max(MARGIN, placed.y), vh - MARGIN - placed.h);
    editTab.style.left = placed.x + "px"; editTab.style.top = placed.y + "px";
    editTab.style.width = placed.w + "px"; editTab.style.height = placed.h + "px";
  }
  function resetPlace() { placed = null; applyPlace(); }
  function startDrag(e, dir) {
    if (e.button !== 0 || root.classList.contains("pb-phone")) return;
    e.preventDefault();
    var r = editTab.getBoundingClientRect();
    var start = { x: e.clientX, y: e.clientY, l: r.left, t: r.top, w: r.width, h: r.height };
    var grip = e.currentTarget;
    try { grip.setPointerCapture(e.pointerId); } catch (err) {}
    document.documentElement.classList.add(dir ? "pb-resizing" : "pb-moving");
    function move(ev) {
      var dx = ev.clientX - start.x, dy = ev.clientY - start.y;
      var vw = window.innerWidth, vh = window.innerHeight;
      var l = start.l, t = start.t, w = start.w, h = start.h;
      if (!dir) {
        l = start.l + dx; t = start.t + dy;
      } else {
        var maxW = vw - 2 * MARGIN, maxH = vh - 2 * MARGIN;
        if (dir.indexOf("e") >= 0) w = Math.min(Math.max(MIN_W, start.w + dx), vw - MARGIN - start.l);
        if (dir.indexOf("s") >= 0) h = Math.min(Math.max(MIN_H, start.h + dy), vh - MARGIN - start.t);
        if (dir.indexOf("w") >= 0) { w = Math.min(Math.max(MIN_W, start.w - dx), start.l + start.w - MARGIN, maxW); l = start.l + start.w - w; }
        if (dir.indexOf("n") >= 0) { h = Math.min(Math.max(MIN_H, start.h - dy), start.t + start.h - MARGIN, maxH); t = start.t + start.h - h; }
      }
      placed = { x: l, y: t, w: w, h: h };
      applyPlace();
    }
    function up() {
      grip.removeEventListener("pointermove", move);
      grip.removeEventListener("pointerup", up);
      grip.removeEventListener("pointercancel", up);
      document.documentElement.classList.remove("pb-resizing", "pb-moving");
    }
    grip.addEventListener("pointermove", move);
    grip.addEventListener("pointerup", up);
    grip.addEventListener("pointercancel", up);
  }
  if (editHead) {
    editHead.addEventListener("pointerdown", function (e) {
      if (e.target.closest("button")) return;
      startDrag(e, null);
    });
    editHead.addEventListener("dblclick", function (e) { if (!e.target.closest("button")) resetPlace(); });
  }
  if (resetBtn) resetBtn.addEventListener("click", resetPlace);
  ["n", "e", "s", "w", "ne", "nw", "se", "sw"].forEach(function (dir) {
    var g = document.createElement("div");
    g.className = "pb-grip pb-grip-" + dir;
    g.setAttribute("aria-hidden", "true");
    g.addEventListener("pointerdown", function (e) { startDrag(e, dir); });
    editTab.appendChild(g);
  });
  window.addEventListener("resize", function () { if (placed) applyPlace(); });

  /* ---------- live preview + undo steps while a section is open ---------- */
  var pollTimer = null, lastSig = null, changedAt = 0, fieldBase = null, previewTimer = null;
  function poll() {
    var child = editing && childById(editing);
    if (!child) return;
    var sig = signature(child);
    if (sig !== lastSig) {
      lastSig = sig; changedAt = Date.now();
      clearTimeout(previewTimer);
      previewTimer = setTimeout(function () { var sec = sectionEl(editing); if (sec) loadPreview(sec); }, 350);
    } else if (changedAt && Date.now() - changedAt > 1000) {
      commitFields();                    // a pause of about a second ends an undo step
    }
  }
  // One undo step per field: what changed since the last step, once the editor moves to
  // another field or pauses.
  function commitFields() {
    changedAt = 0;
    if (!fieldBase) return;
    var child = childById(fieldBase.id);
    if (!child) { fieldBase = null; return; }
    var sig = signature(child);
    if (sig === fieldBase.sig) return;
    var after = child.block.getState();
    pushHistory({ kind: "fields", id: fieldBase.id, before: fieldBase.state, after: after });
    fieldBase = { id: fieldBase.id, state: after, sig: sig };
  }
  var lastField = null;
  editTab.addEventListener("focusin", function (e) {
    var f = e.target.closest("[data-contentpath], input, textarea, select, [contenteditable]");
    if (f && f !== lastField) { poll(); if (lastField) commitFields(); lastField = f; }
  });
  editTab.addEventListener("input", function () { setTimeout(poll, 0); });
  editTab.addEventListener("change", function () { setTimeout(poll, 0); });

  /* ---------- undo / redo ---------- */
  var history = [], hi = -1, restoring = false;
  function snapshot() {
    return children().map(function (c) { var s = c.getState(); return { id: String(c.id), type: c.type, value: s.value }; });
  }
  function pushHistory(entry) {
    if (restoring) return;
    history = history.slice(0, hi + 1);
    history.push(entry);
    if (history.length > 100) history.shift();
    hi = history.length - 1;
  }
  // Run a change to the sections (add / move / delete…) as one undo step.
  function change(fn) {
    commitFields();
    var before = snapshot();
    var result = fn();
    var after = snapshot();
    if (JSON.stringify(before.map(function (s) { return s.id; })) !== JSON.stringify(after.map(function (s) { return s.id; }))) {
      pushHistory({ kind: "layout", before: before, after: after });
    }
    syncCanvas();
    touched();
    return result;
  }
  function restoreLayout(snap) {
    var want = snap.map(function (s) { return s.id; });
    for (var i = children().length - 1; i >= 0; i--) {
      if (want.indexOf(String(children()[i].id)) < 0) {
        if (editing === String(children()[i].id)) closeEditor();
        stream.deleteBlock(i, { animate: false });
      }
    }
    snap.forEach(function (s, idx) {
      if (indexOfId(s.id) < 0) stream.insert({ type: s.type, value: s.value, id: s.id }, Math.min(idx, children().length), { animate: false });
    });
    snap.forEach(function (s, idx) {
      var cur = indexOfId(s.id);
      if (cur !== idx && cur >= 0) stream.moveBlock(cur, idx);
    });
  }
  function applyEntry(entry, which) {
    restoring = true;
    try {
      if (entry.kind === "layout") {
        restoreLayout(entry[which]);
        syncCanvas();
      } else {
        var child = childById(entry.id);
        if (child) {
          child.block.setState(entry[which]);
          if (fieldBase && fieldBase.id === entry.id) fieldBase = { id: entry.id, state: entry[which], sig: null };
          setTimeout(function () {
            var c = childById(entry.id), sec = sectionEl(entry.id);
            if (c && fieldBase && fieldBase.id === entry.id) { fieldBase.sig = signature(c); lastSig = fieldBase.sig; }
            if (sec) loadPreview(sec);
          }, 400);   // Draftail writes its value a moment later
        }
      }
      touched();
    } finally { restoring = false; }
  }
  function undo() { commitFields(); if (hi >= 0) { applyEntry(history[hi], "before"); hi--; showToast("Undo"); } }
  function redo() { if (hi < history.length - 1) { hi++; applyEntry(history[hi], "after"); showToast("Redo"); } }

  /* ---------- section actions ---------- */
  function insertSection(data, index) {
    var id = uuid();
    stream.insert({ type: data.type, value: data.state, id: id }, index, { animate: false });
    NEW[id] = true;
    if (data.seeded) { SEEDED[id] = data.seeded; UNEDITED[id] = true; }
    return id;
  }
  function fetchSection(params) {
    return fetch(CFG.newSection + "?" + CFG.scope + "&" + params, { credentials: "same-origin" })
      .then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); });
  }
  // A grey placeholder while a new section's demo content is fetched.
  function pending(at) {
    var el = document.createElement("section");
    el.className = "pb-sec-pending pb-sec-loading";
    canvas.insertBefore(el, at || null);
    refresh();
    return el;
  }
  // ``design``: a built-in Header / Footer design (2.2), from the palette entry.
  function addFromPalette(type, at, design) {
    var ph = pending(at);
    fetchSection("block=" + encodeURIComponent(type) + (design ? "&design=" + encodeURIComponent(design) : "")).then(function (data) {
      var index = Array.prototype.indexOf.call(canvas.querySelectorAll(".pb-sec, .pb-sec-pending"), ph);
      ph.remove();
      var id = change(function () { return insertSection(data, Math.max(0, Math.min(index, children().length))); });
      var sec = sectionEl(id);
      select(sec);
      reveal(sec);
    }).catch(function () { ph.remove(); refresh(); showToast("Couldn't add that section — try again.", false); });
  }
  function duplicate(child, index) {
    var src = String(child.id), state = child.getDuplicatedState();
    return change(function () {
      var id = insertSection({ type: child.type, state: state.value }, index);
      copied(id, src);
      return id;
    });
  }
  function copied(id, src) {
    if (SEEDED[src]) SEEDED[id] = SEEDED[src];
    else COPIES[id] = src;
    if (UNEDITED[src]) {
      var srcSec = sectionEl(src);
      if (!srcSec || srcSec.classList.contains("pb-is-unedited")) UNEDITED[id] = true;
    }
  }
  // Copy & paste, within one page (as in 1.x): until a reload the copy is taken from the
  // form (unsaved edits included); after one, from the page's saved draft.
  var CLIP_KEY = "prblm-builder:clip:" + CFG.scope;
  var clip = null, clipState = null;
  try { clip = JSON.parse(window.sessionStorage.getItem(CLIP_KEY) || "null"); } catch (e) {}
  function setClip(c, state) {
    clip = c; clipState = state || null;
    root.classList.toggle("pb-has-clip", !!c);
    try { window.sessionStorage.setItem(CLIP_KEY, JSON.stringify(c)); } catch (e) {}
  }
  setClip(clip);
  function copySection(child) {
    var c = { type: child.type, id: String(child.id), page: CFG.pageId, label: labelFor(child.type),
              unedited: !!(sectionEl(child.id) || {}).classList && sectionEl(child.id).classList.contains("pb-is-unedited") };
    setClip(c, child.getDuplicatedState().value);
    showToast("Copied “" + c.label + "” — right-click a section (or press Ctrl/⌘+V) to paste it");
  }
  function paste(index) {
    if (!clip) return;
    if (!LABELS[clip.type]) { showToast("This page can't hold a “" + clip.label + "” section.", false); return; }
    if (clipState) {
      var id = change(function () {
        var nid = insertSection({ type: clip.type, state: clipState }, index);
        copied(nid, clip.id);
        return nid;
      });
      select(sectionEl(id));
      return;
    }
    if (!clip.page) { showToast("Save the page first, then copy the section again.", false); return; }
    var ph = pending(canvas.querySelectorAll(".pb-sec")[index]);
    fetchSection("source_page=" + clip.page + "&source=" + encodeURIComponent(clip.id)).then(function (data) {
      ph.remove();
      var id = change(function () {
        var nid = insertSection(data, Math.min(index, children().length));
        if (!data.seeded) COPIES[nid] = clip.id;
        return nid;
      });
      select(sectionEl(id));
    }).catch(function () {
      ph.remove(); refresh();
      showToast("That copy isn't available any more (was the section saved?).", false);
    });
  }
  function act(sec, name) {
    var id = sec.dataset.id, child = childById(id), index = indexOfId(id);
    if (!child) return;
    if (name === "edit") { openEditor(id); return; }
    if (name === "copy") { copySection(child); return; }
    if (name === "up" && index > 0) change(function () { stream.moveBlock(index, index - 1); });
    else if (name === "down" && index < children().length - 1) change(function () { stream.moveBlock(index, index + 1); });
    else if (name === "del") {
      if (editing === id) closeEditor();
      change(function () { stream.deleteBlock(index, { animate: false }); });
    } else if (name === "dup") select(sectionEl(duplicate(child, index + 1)));
    else if (name === "paste" || name === "paste-below") paste(index + 1);
    else if (name === "paste-above") paste(index);
  }
  canvas.addEventListener("click", function (e) {
    var btn = e.target.closest("button[data-act]");
    if (btn) { act(btn.closest(".pb-sec"), btn.dataset.act); return; }
    var sec = e.target.closest(".pb-sec");
    // Phones have no double-click: a tap selects a section, a second tap opens it.
    if (sec && sidebar.phone() && sec.classList.contains("pb-selected") && !e.target.closest(".pb-sec-bar")) {
      openEditor(sec.dataset.id); return;
    }
    select(sec);
  });
  canvas.addEventListener("dblclick", function (e) {
    var sec = e.target.closest(".pb-sec");
    if (sec && !e.target.closest(".pb-sec-bar")) openEditor(sec.dataset.id);
  });

  // Shortcuts act only on the builder, never while typing in a field (Wagtail's or ours).
  function typing() {
    var a = document.activeElement;
    if (!a || a === document.body) return false;
    return a.isContentEditable || /^(INPUT|TEXTAREA|SELECT)$/.test(a.tagName) || !!a.closest(".pb-edit, .pb-pagetab");
  }
  function builderVisible() { return root.offsetParent !== null; }
  document.addEventListener("keydown", function (e) {
    if (!builderVisible() || !(e.ctrlKey || e.metaKey) || e.altKey) return;
    var a = document.activeElement;
    if (a && a !== document.body && !root.contains(a)) return;
    if (typing()) return;
    var k = (e.key || "").toLowerCase(), sel = canvas.querySelector(".pb-sec.pb-selected");
    if (k === "z") { e.preventDefault(); if (e.shiftKey) redo(); else undo(); }
    else if (k === "y") { e.preventDefault(); redo(); }
    else if (e.shiftKey) return;
    else if (k === "c" && sel && !String(window.getSelection() || "")) { e.preventDefault(); act(sel, "copy"); }
    else if (k === "v" && clip) { e.preventDefault(); if (sel) act(sel, "paste-below"); else paste(children().length); }
  });
  document.addEventListener("keydown", function (e) {
    if (e.key !== "Escape" || !editing || e.defaultPrevented) return;
    // One of Wagtail's own pop-ups is open (a chooser, a link dialog, a block menu): Esc is theirs.
    if (document.querySelector(".modal.show, .modal.in, dialog[open], [data-tippy-root] [role='listbox'], [data-tippy-root] [role='menu'], [data-tippy-root] input")) return;
    var a = document.activeElement;
    if (a && a !== document.body && !editTab.contains(a)) return;
    closeEditor();
  });

  // Right-click menu on a section.
  var menu = null, menuAt = 0;
  function closeMenu() { if (menu) { menu.remove(); menu = null; } }
  canvas.addEventListener("contextmenu", function (e) {
    var sec = e.target.closest(".pb-sec");
    if (!sec) return;
    e.preventDefault();
    closeMenu(); select(sec);
    var i = indexOfId(sec.dataset.id), n = children().length;
    var items = [["edit", "Edit…"], null, ["copy", "Copy"], ["paste-above", "Paste above", !clip], ["paste-below", "Paste below", !clip],
                 null, ["dup", "Duplicate"], null, ["up", "Move up", i <= 0], ["down", "Move down", i >= n - 1],
                 null, ["del", "Delete", false, true]];
    menu = document.createElement("div");
    menu.className = "pb-menu"; menu.setAttribute("role", "menu");
    items.forEach(function (it) {
      if (!it) { var hr = document.createElement("div"); hr.className = "pb-menu-sep"; menu.appendChild(hr); return; }
      var b = document.createElement("button"); b.type = "button"; b.setAttribute("role", "menuitem");
      b.textContent = it[1]; b.disabled = !!it[2]; if (it[3]) b.className = "pb-menu-danger";
      b.addEventListener("click", function () { closeMenu(); act(sec, it[0]); });
      menu.appendChild(b);
    });
    document.body.appendChild(menu);
    menuAt = Date.now();
    menu.style.left = Math.min(e.clientX, window.innerWidth - menu.offsetWidth - 6) + "px";
    menu.style.top = Math.min(e.clientY, window.innerHeight - menu.offsetHeight - 6) + "px";
    var first = menu.querySelector("button:not([disabled])"); if (first) first.focus();
  });
  document.addEventListener("mousedown", function (e) { if (menu && !menu.contains(e.target)) closeMenu(); });
  document.addEventListener("keydown", function (e) { if (e.key === "Escape") closeMenu(); });
  // A scroll closes the menu, but not one still running when it opened (smooth scrolling).
  window.addEventListener("scroll", function () { if (Date.now() - menuAt > 400) closeMenu(); }, true);

  /* ---------- toolbar tooltips ---------- */
  var tip = document.createElement("div");
  tip.className = "pb-tip"; tip.setAttribute("role", "tooltip"); tip.hidden = true;
  document.body.appendChild(tip);
  var tipFor = null;
  function showTip(el) {
    tipFor = el;
    tip.textContent = el.getAttribute("data-tip");
    tip.hidden = false;
    var r = el.getBoundingClientRect(), w = tip.offsetWidth, h = tip.offsetHeight;
    var top = r.bottom + 8;
    if (top + h > window.innerHeight - 4) top = r.top - h - 8;
    tip.style.top = top + "px";
    tip.style.left = Math.max(6, Math.min(window.innerWidth - w - 6, r.left + r.width / 2 - w / 2)) + "px";
  }
  function hideTip() { tip.hidden = true; tipFor = null; }
  root.addEventListener("mouseover", function (e) {
    var el = e.target.closest && e.target.closest("[data-tip]");
    if (el && el !== tipFor) showTip(el); else if (!el && tipFor) hideTip();
  });
  root.addEventListener("mouseleave", hideTip);
  root.addEventListener("focusin", function (e) {
    var el = e.target.closest && e.target.closest("[data-tip]");
    if (el && el.matches(":focus-visible")) showTip(el);
  });
  root.addEventListener("focusout", hideTip);
  document.addEventListener("mousedown", hideTip);
  window.addEventListener("scroll", hideTip, true);

  /* ---------- sidebar tabs (Sections | Page; the section editor) ---------- */
  var tabBtns = Array.prototype.slice.call(root.querySelectorAll(".pb-tabs [data-tab]"));
  function showTab(name) {
    tabBtns.forEach(function (b) {
      var on = b.dataset.tab === name;
      b.setAttribute("aria-pressed", on ? "true" : "false");
      root.querySelector("#" + b.getAttribute("aria-controls")).hidden = !on;
    });
  }
  // Hide / show (wide screens, remembered) or a full-screen sheet (phones): sidebar.js.
  var sidebar = window.prblmSidebar(root, { showTab: showTab, onPhone: function (on) { setDragging(!on); } });
  tabBtns.forEach(function (b) {
    b.addEventListener("click", function () { showTab(b.dataset.tab); });
  });

  // "Page" options (header / footer…) write into real fields of the edit form, so they save
  // like any other field.
  function formField(name) { return form && form.querySelector('[name="' + name + '"]'); }
  function optionSet(o) { try { return JSON.parse(o.dataset.set || "{}"); } catch (e) { return {}; } }
  function refreshChrome(kind, value) {
    var box = root.querySelector('.pb-chrome[data-chrome="' + kind + '"]');
    if (!box) return;
    if (value === "none") { box.hidden = true; return; }
    var opts = {}; opts[kind] = value;
    box.hidden = false;
    box.querySelector(".pb-chrome-frame").src =
      box.dataset.chromeBase + "&options=" + encodeURIComponent(JSON.stringify(opts));
  }
  root.querySelectorAll(".pb-opt-select").forEach(function (sel) {
    var kind = sel.dataset.chrome;
    // Start from the edit form's current values (they may hold unsaved changes).
    var match = Array.prototype.find.call(sel.options, function (o) {
      var set = optionSet(o), keys = Object.keys(set).filter(function (k) { return set[k] !== ""; });
      return keys.length && keys.every(function (k) { var f = formField(k); return f && String(f.value) === String(set[k]); });
    });
    if (match && match.value !== sel.value) { sel.value = match.value; if (kind) refreshChrome(kind, sel.value); }
    sel.addEventListener("change", function () {
      var set = optionSet(sel.options[sel.selectedIndex]);
      Object.keys(set).forEach(function (k) {
        var f = formField(k); if (!f) return;
        f.value = set[k];
        ["input", "change"].forEach(function (t) { try { f.dispatchEvent(new Event(t, { bubbles: true })); } catch (e) {} });
      });
      if (kind) refreshChrome(kind, sel.value);
    });
  });

  /* ---------- drag & drop ---------- */
  var dragOrder = null;
  function domOrder() { return Array.prototype.map.call(sections(), function (s) { return s.dataset.id; }); }
  var sortables = [];
  // Dragging is for a mouse: on phones sections move with ↑ / ↓ and blocks are tapped.
  function setDragging(on) { sortables.forEach(function (x) { x.option("disabled", !on); }); }
  sortables.push(new Sortable(canvas, {
    group: { name: "pb", put: true }, animation: 150, handle: ".pb-grab", draggable: ".pb-sec",
    forceFallback: true, fallbackOnBody: true,
    onStart: function () { root.querySelector(".pb-page").classList.add("pb-drop"); dragOrder = domOrder(); },
    onEnd: function (evt) {
      root.querySelector(".pb-page").classList.remove("pb-drop");
      if (!evt.item.classList.contains("pb-sec")) return;
      var order = domOrder();
      if (JSON.stringify(order) === JSON.stringify(dragOrder)) return;
      var id = evt.item.dataset.id;
      change(function () { stream.moveBlock(indexOfId(id), order.indexOf(id)); });
    },
    onAdd: function (evt) {
      var el = evt.item;
      if (el.classList && el.classList.contains("pb-pitem")) {
        var next = el.nextElementSibling;
        el.parentNode.removeChild(el);
        addFromPalette(el.dataset.type, next, el.dataset.design);
      }
    },
  }));
  root.querySelectorAll(".pb-pgroup-items").forEach(function (g) {
    sortables.push(new Sortable(g, { group: { name: "pb", pull: "clone", put: false }, sort: false,
      draggable: ".pb-pitem", forceFallback: true, fallbackOnBody: true }));
  });
  setDragging(!sidebar.phone());
  // A click adds the block at the end of the page; on a phone, below the selected section
  // (the sheet closes, so you see where it went).
  root.querySelector("#pb-palette-list").addEventListener("click", function (e) {
    var item = e.target.closest(".pb-pitem"); if (!item) return;
    var at = null;
    if (sidebar.phone()) {
      var sel = canvas.querySelector(".pb-sec.pb-selected");
      at = sel ? sel.nextElementSibling : null;
      sidebar.close();
    }
    addFromPalette(item.dataset.type, at, item.dataset.design);
  });

  /* ---------- palette thumbnails (lazy, scaled desktop renders) ---------- */
  var tio = ("IntersectionObserver" in window) ? new IntersectionObserver(function (es) {
    es.forEach(function (e) { if (e.isIntersecting) { var f = e.target; if (!f.src && f.dataset.src) f.src = f.dataset.src; tio.unobserve(f); } });
  }, { root: root.querySelector(".pb-palette"), rootMargin: "300px 0px" }) : null;
  function fitThumb(f) {
    try {
      var thumb = f.closest(".pb-thumb"), doc = f.contentDocument;
      if (!thumb || !doc || !doc.body) return;
      f.style.width = CANVAS_W + "px";
      if ((parseFloat(f.style.height) || 0) < CANVAS_H) f.style.height = CANVAS_H + "px";
      var m = measureFrame(f, false);
      if (m.top + m.height > parseFloat(f.style.height)) f.style.height = (m.top + m.height) + "px";
      var scale = thumb.clientWidth / CANVAS_W;
      f.style.transform = "scale(" + scale + ")" + (m.top ? " translateY(" + (-m.top) + "px)" : "");
      thumb.style.height = Math.min(240, Math.max(44, Math.round(m.height * scale))) + "px";
    } catch (e) {}
  }
  root.querySelectorAll(".pb-thumb-frame").forEach(function (f) {
    f.addEventListener("load", function () { fitThumb(f); setTimeout(function () { fitThumb(f); }, 400); });
    if (tio) tio.observe(f); else f.src = f.dataset.src;
  });

  /* ---------- site header / footer around the page ---------- */
  root.querySelectorAll(".pb-chrome-frame").forEach(function (f) {
    f.style.height = CANVAS_H + "px";
    f.addEventListener("load", function () { f._pbGrow = 0; settle(f, fitChrome); watchFrame(f, fitChrome); });
    if (f.dataset.src) f.src = f.dataset.src;
  });

  /* ---------- the page's own content around the sections (2.2) ----------
     With PRBLM_BUILDER_PREVIEW_FROM_PAGE: what the page's template shows above and below
     the StreamField (a title, an intro…), rendered from the unsaved form so it follows the
     Page tab while you type. Read-only: a click opens the Page tab, where those fields are. */
  var aroundHosts = Array.prototype.slice.call(root.querySelectorAll(".pb-around"));
  if (CFG.around && aroundHosts.length && form) {
    aroundHosts.forEach(function (h) {
      var f = h.querySelector(".pb-around-frame");
      f.style.height = CANVAS_H + "px";
      f.addEventListener("load", function () {
        if (!f.srcdoc) return;
        f._pbGrow = 0; settle(f, fit); watchFrame(f, fit);
      });
    });
    // The form without the sections (they're on the canvas already, and a section being
    // edited mustn't re-render the page's own content).
    var aroundData = function () {
      var out = new URLSearchParams(), skip = FIELD + "-";
      new FormData(form).forEach(function (v, k) {
        if (typeof v !== "string" || k.indexOf(skip) === 0 || k.indexOf("_pb_") === 0) return;
        out.append(k, v);
      });
      out.append(FIELD + "-count", "0");
      return out.toString();
    };
    var aroundSent = null, aroundBusy = false, aroundAgain = false, aroundTimer = null;
    var renderAround = function () {
      if (aroundBusy) { aroundAgain = true; return; }
      aroundBusy = true; aroundAgain = false;
      var data = aroundSent = aroundData();
      fetch(CFG.around, { method: "POST", body: data, credentials: "same-origin",
                          headers: { "Content-Type": "application/x-www-form-urlencoded", "X-Requested-With": "XMLHttpRequest" } })
        .then(function (r) { return r.json(); })
        .then(function (res) {
          if (!res.ok) return;           // a field can't be used yet / can't render: keep the last one
          aroundHosts.forEach(function (h) {
            var html = res[h.dataset.chrome] || "", f = h.querySelector(".pb-around-frame");
            h.hidden = !html;
            if (!html) { h._pbM = null; queueGaps(); return; }
            if (f.srcdoc !== html) f.srcdoc = html;
          });
          queueGaps();
        })
        .catch(function () {})
        .then(function () { aroundBusy = false; if (aroundAgain) renderAround(); });
    };
    setInterval(function () {
      if (!builderVisible() || aroundData() === aroundSent) return;
      clearTimeout(aroundTimer);
      aroundTimer = setTimeout(renderAround, 400);
    }, 700);
    renderAround();
    root.querySelectorAll("[data-pb-around]").forEach(function (b) {
      b.addEventListener("click", function () {
        sidebar.open("page");
        var tab = root.querySelector("#pb-tab-page");
        if (tab) { tab.classList.remove("pb-flash-tab"); void tab.offsetWidth; tab.classList.add("pb-flash-tab"); }
      });
    });
  }

  /* ---------- palette search ---------- */
  var search = root.querySelector("#pb-search");
  var pills = root.querySelector("[data-kind-filter]"), kindShown = "all";
  function filterPalette() {
    var q = search ? search.value.trim().toLowerCase() : "";
    root.classList.toggle("pb-searching", !!q);
    root.querySelectorAll("[data-kind-block]").forEach(function (b) {
      b.style.display = (q || kindShown === "all" || b.dataset.kindBlock === kindShown) ? "" : "none";
    });
    if (pills) pills.classList.toggle("pb-kinds-search", !!q);
    root.querySelectorAll(".pb-pitem").forEach(function (it) {
      it.style.display = (!q || it.dataset.search.indexOf(q) !== -1) ? "" : "none";
    });
    root.querySelectorAll(".pb-pgroup").forEach(function (g) {
      g.style.display = g.querySelectorAll('.pb-pitem:not([style*="display: none"])').length ? "" : "none";
    });
  }
  if (search) {
    search.addEventListener("input", filterPalette);
    // Enter in the search box must not submit the page.
    search.addEventListener("keydown", function (e) { if (e.key === "Enter") e.preventDefault(); });
  }
  if (pills) pills.querySelectorAll("button").forEach(function (b) {
    b.addEventListener("click", function () {
      kindShown = b.dataset.kind;
      pills.querySelectorAll("button").forEach(function (x) { x.setAttribute("aria-pressed", x === b ? "true" : "false"); });
      filterPalette();
      var pal = root.querySelector(".pb-palette"); if (pal) pal.scrollTop = 0;
    });
  });

  /* ---------- sidebar width (divider), wider preview ---------- */
  var W_KEY = "prblm-builder:width", widths = { list: 300 };
  try { var saved = JSON.parse(window.localStorage.getItem(W_KEY) || "{}"); if (saved.list) widths.list = saved.list; } catch (e) {}
  function applyPaletteWidth() { wrap.style.setProperty("--pb-pal", widths.list + "px"); }
  applyPaletteWidth();
  var divider = root.querySelector(".pb-divider"), dragging = false;
  divider.addEventListener("pointerdown", function (e) {
    dragging = true; root.classList.add("pb-dragging");
    try { divider.setPointerCapture(e.pointerId); } catch (x) {}
    e.preventDefault();
  });
  window.addEventListener("pointermove", function (e) {
    if (!dragging) return;
    var w = Math.round(Math.max(200, Math.min(600, e.clientX - wrap.getBoundingClientRect().left)));
    widths.list = w;
    applyPaletteWidth();
  });
  window.addEventListener("pointerup", function () {
    if (!dragging) return;
    dragging = false; root.classList.remove("pb-dragging");
    try { window.localStorage.setItem(W_KEY, JSON.stringify(widths)); } catch (e) {}
    setTimeout(refitAll, 40);
  });
  // Re-fit whenever the canvas area changes size, not only the window: Wagtail's preview /
  // comments panel opening or closing, its menu, the sidebar hidden or shown.
  window.prblmOnResize(root.querySelector(".pb-stage"), refitAll);
  // The tab was hidden while the frames loaded (e.g. the page opened on Promote): re-fit.
  if (window.MutationObserver) {
    var tabPanel = root.closest('[role="tabpanel"]');
    if (tabPanel) new MutationObserver(function () { if (!tabPanel.hidden) setTimeout(refitAll, 30); })
      .observe(tabPanel, { attributes: true, attributeFilter: ["hidden"] });
  }

  /* ---------- Block library link in the editor header (admin tweak) ---------- */
  if (root.dataset.demoUrl && root.hasAttribute("data-admin-tweaks")) {
    var tries = 0;
    (function inject() {
      var toggle = document.querySelector("[data-side-panel-toggle]");
      var strip = toggle && toggle.parentElement;
      if (!strip) {
        if (tries++ > 25) { if (window.console) console.warn("prblm-builder: Wagtail's [data-side-panel-toggle] wasn't found — no Block library link in the editor header (PRBLM_BUILDER_ADMIN_TWEAKS)."); return; }
        setTimeout(inject, 150); return;
      }
      if (strip.querySelector(".pb-lib-link")) return;
      var a = document.createElement("a");
      a.className = "pb-lib-link button button-secondary button-small";
      a.href = root.dataset.demoUrl; a.target = "_blank"; a.rel = "noopener";
      a.title = "Open the block library in a new tab";
      a.setAttribute("aria-label", "Block library (opens in a new tab)");
      a.innerHTML = '<svg class="icon" aria-hidden="true" width="16" height="16"><use href="#icon-grip"></use></svg><span>Block library</span>';
      strip.insertBefore(a, strip.firstChild);
    })();
  }

  /* ---------- start: wait for Wagtail's StreamField ---------- */
  function findStream() {
    var found = (window.__prblmStreams || {})[FIELD];
    if (found && found.children) return found;
    var el = document.getElementById(FIELD + "-root");
    return (el && el.rootBlock) || null;
  }
  // A save that came back with errors: open the section (or the Page tab) holding the first.
  function showFirstError() {
    var bad = null;
    children().some(function (c) {
      if (c.element && c.element.querySelector(".error-message, .help-critical, [aria-invalid='true'], .w-field--error")) { bad = c; return true; }
      return false;
    });
    if (bad) {
      var meta = SETTINGS[bad.type], ERR = ".error-message, .help-critical, [aria-invalid='true'], .w-field--error";
      var inContent = false, inSettings = false;
      bad.element.querySelectorAll(ERR).forEach(function (el) {
        var f = el.closest("[data-contentpath]"), setting = false;
        for (; f && bad.element.contains(f); f = f.parentElement && f.parentElement.closest("[data-contentpath]")) {
          if (meta && meta.names && meta.names.indexOf(f.getAttribute("data-contentpath")) !== -1) setting = true;
        }
        if (setting) inSettings = true; else inContent = true;
      });
      openEditor(bad.id, inSettings && !inContent ? "settings" : "content");
      // …scrolled to the first problem.
      var scroller = editTab.querySelector(".pb-edit-scroll"), first = null;
      [bad.element, settingsBox].forEach(function (box) {
        box.querySelectorAll(".error-message, .help-critical").forEach(function (el) { if (!first && el.offsetParent) first = el; });
      });
      var field = first && (first.closest("[data-contentpath]") || first);
      if (field) scroller.scrollTop += field.getBoundingClientRect().top - scroller.getBoundingClientRect().top - 16;
      return;
    }
    var page = root.querySelector("#pb-tab-page");
    if (page && page.querySelector(".error-message, [aria-invalid='true'], .w-field--error")) { showTab("page"); return; }
    var top = root.querySelector(".pb-edit-body .error-message, .pb-edit-body .help-critical");
    if (top) showToast((top.textContent || "").trim() || "The sections have an error.", false);
  }
  function start() {
    stream = findStream();
    if (!stream) return false;
    markStream();
    canvas.querySelectorAll(".pb-sec").forEach(function (el) { el.remove(); });
    syncCanvas();
    showFirstError();
    return true;
  }
  function fallback() {
    // Not connected: show Wagtail's own StreamField editor in the sidebar instead.
    root.classList.add("pb-native");
    root.querySelector(".pb-alert").hidden = false;
    modal.hidden = false;
    editTitle.textContent = "Sections";
    if (window.console) console.error("prblm-builder: couldn't find the StreamField " + FIELD + " — the builder can't edit it on this Wagtail version.");
  }
  if (!form) { fallback(); return; }
  var waited = 0;
  (function wait() {
    if (start()) return;
    if ((waited += 100) > 10000) { fallback(); return; }
    setTimeout(wait, 100);
  })();
})();
