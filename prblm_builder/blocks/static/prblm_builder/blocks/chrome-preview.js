/* The live preview on a Header / Footer form (panels.ChromePreviewPanel, 2.2).
 * Posts the edit form's current fields to the panel's data-url while they change
 * (debounced) and shows the answer in the iframe, at Desktop / Tablet / Phone width,
 * scaled down to fit. Clicking a text in the preview focuses the field holding it. */
(function () {
  "use strict";
  function init(root) {
    if (root.dataset.pbcReady) return;
    root.dataset.pbcReady = "1";
    var form = root.closest("form");
    var frame = root.querySelector(".pbc-frame");
    var stage = root.querySelector(".pbc-stage");
    var status = root.querySelector(".pbc-status");
    var width = 1280, timer = null, seq = 0, last = null;
    if (!form) return;

    function fields() {
      return Array.prototype.filter.call(form.elements, function (el) {
        return /^content-/.test(el.name) && (el.tagName === "TEXTAREA" ||
          (el.tagName === "INPUT" && /^(text|url|email|tel|search)$/.test(el.type)));
      });
    }

    function fit() {
      var doc = frame.contentDocument, body = doc && doc.body;
      var avail = stage.clientWidth || 1;
      var scale = Math.min(1, avail / width);
      frame.style.width = width + "px";
      // Measure the content itself: the page inside can't be shorter than the frame, so
      // shrink the frame for the measurement (no paint in between) — or a closed menu
      // would leave it as tall as the open one.
      var h = 0;
      if (body) {
        frame.style.height = "0px";
        h = Math.max(body.scrollHeight, doc.documentElement.scrollHeight);
      }
      frame.style.height = (h || 1) + "px";
      frame.style.transform = scale < 1 ? "scale(" + scale + ")" : "";
      // The scaled frame still takes its full box: give the stage the scaled size.
      frame.style.marginBottom = scale < 1 ? (-(h * (1 - scale))) + "px" : "";
      frame.style.marginRight = scale < 1 ? (-(width * (1 - scale))) + "px" : "";
      stage.classList.toggle("pbc-narrow", scale >= 1);
    }

    function wire() {
      var doc = frame.contentDocument;
      if (!doc || !doc.body) return;
      // A preview: links don't navigate; a click on a text focuses its field.
      doc.addEventListener("click", function (e) {
        var a = e.target.closest && e.target.closest("a, button");
        if (a) e.preventDefault();
        var text = (e.target.textContent || "").trim();
        if (!text) return;
        var all = fields();
        var hit = all.filter(function (el) { return el.value.trim() === text; })[0];
        if (!hit) {
          // Text with extras around it ("Services ▾"): the longest field value inside it.
          all.forEach(function (el) {
            var v = el.value.trim();
            if (v.length > 1 && text.indexOf(v) !== -1 && (!hit || v.length > hit.value.trim().length)) hit = el;
          });
        }
        if (!hit && a) {
          var href = a.getAttribute("href") || "";
          hit = fields().filter(function (el) { return href && el.value.trim() === href; })[0];
        }
        if (hit) focusField(hit);
      }, true);
      doc.documentElement.style.cursor = "pointer";
      if (window.ResizeObserver) new ResizeObserver(fit).observe(doc.body);
      // A menu opening / closing may not resize <body> (it can overflow it): re-measure
      // after clicks and when its animation ends.
      doc.addEventListener("click", function () { setTimeout(fit, 30); setTimeout(fit, 400); });
      doc.addEventListener("transitionend", fit);
      fit();
    }

    function focusField(el) {
      // Open collapsed blocks around the field first (Wagtail's collapsible panels).
      var p = el.parentElement;
      while (p && p !== form) {
        var toggle = p.querySelector && p.querySelector(":scope > .w-panel__header [aria-expanded=false]");
        if (toggle) toggle.click();
        p = p.parentElement;
      }
      el.scrollIntoView({block: "center", behavior: "smooth"});
      el.focus({preventScroll: true});
    }

    function refresh() {
      var data = new FormData(form), mine = ++seq;
      // Only what the preview needs: the content fields (and the site template).
      var body = new FormData();
      data.forEach(function (v, k) {
        if (/^content-|^site_template$|^csrfmiddlewaretoken$/.test(k) && !(v instanceof File)) body.append(k, v);
      });
      var key = new URLSearchParams(body).toString();
      if (key === last) return;
      last = key;
      status.textContent = "Updating…";
      fetch(root.dataset.url, {method: "POST", body: body, credentials: "same-origin",
                               headers: {"X-CSRFToken": data.get("csrfmiddlewaretoken") || ""}})
        .then(function (r) { if (!r.ok) throw new Error(r.status); return r.text(); })
        .then(function (html) {
          if (mine !== seq) return;
          frame.onload = function () { wire(); status.textContent = ""; };
          frame.srcdoc = html;
        })
        .catch(function () { if (mine === seq) status.textContent = "Preview unavailable"; });
    }

    function later() { clearTimeout(timer); timer = setTimeout(refresh, 400); }

    form.addEventListener("input", later);
    form.addEventListener("change", later);
    // Blocks added / removed / moved (menu links, columns…) change the form without an event.
    new MutationObserver(later).observe(form, {childList: true, subtree: true});
    root.querySelectorAll(".pbc-dev").forEach(function (btn) {
      btn.addEventListener("click", function () {
        root.querySelectorAll(".pbc-dev").forEach(function (b) {
          b.setAttribute("aria-pressed", String(b === btn));
        });
        width = parseInt(btn.dataset.width, 10) || 1280;
        // The frame gets the device's real width, so the site's CSS reacts to it.
        fit();
      });
    });
    if (window.ResizeObserver) new ResizeObserver(fit).observe(stage);
    // Stay in view below Wagtail's sticky top bar while the fields are edited.
    var bar = document.querySelector(".w-slim-header");
    function top() { document.documentElement.style.setProperty("--pbc-top", (bar ? bar.offsetHeight : 0) + "px"); }
    top();
    if (bar && window.ResizeObserver) new ResizeObserver(top).observe(bar);
    refresh();
  }
  function start() { document.querySelectorAll("[data-pbc]").forEach(init); }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", start);
  else start();
})();
