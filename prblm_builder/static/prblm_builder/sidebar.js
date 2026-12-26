/* prblm-builder — the sidebar's hide / show button and the phone layout (2.2), shared by
   the builder (builder.js) and the page canvas (page-canvas.js).

   On a wide screen the sidebar's "Hide" button slides it away and a round button floating
   over the canvas's top-left corner brings it back; the browser remembers the choice (the
   same for every page type). Below 800px the sidebar is hidden and opens as a full-screen
   sheet: from the floating button, or from the bottom bar's buttons ("Add section",
   "Page"…), which open it on one of its tabs. */
(function () {
  "use strict";
  var KEY = "prblm-builder:sidebar";
  var PHONE = "(max-width: 799px)";

  window.prblmSidebar = function (root, opts) {
    opts = opts || {};
    var mq = window.matchMedia ? window.matchMedia(PHONE) : null;
    function phone() { return !!(mq && mq.matches); }
    function stored() { try { return window.localStorage.getItem(KEY); } catch (e) { return null; } }
    function store(v) { try { window.localStorage.setItem(KEY, v); } catch (e) {} }
    function lock(on) { document.documentElement.classList.toggle("pb-sheet-lock", on); }
    function changed() { if (opts.onChange) opts.onChange(); }
    // Keyboard focus follows the button that undoes it (the pressed one is hidden).
    function focusIn(sel) {
      var a = document.activeElement;
      if (!a || !a.closest || !a.closest("[data-pb-sidebar-open], [data-pb-sidebar-close]")) return;
      var b = root.querySelector(sel);
      if (b) setTimeout(function () { try { b.focus({ preventScroll: true }); } catch (e) {} }, 30);
    }

    root.classList.toggle("pb-collapsed", stored() === "hidden");

    function open(tab) {
      if (tab && opts.showTab) opts.showTab(tab);
      if (phone()) { root.classList.add("pb-sheet-open"); lock(true); }
      else if (root.classList.contains("pb-collapsed")) {
        root.classList.remove("pb-collapsed"); store("shown");
        focusIn(".pb-collapse");
      }
      changed();
      var side = root.querySelector(".pb-palette");
      if (side && phone()) side.scrollTop = 0;
    }
    function close() {
      if (phone()) { root.classList.remove("pb-sheet-open"); lock(false); }
      else { root.classList.add("pb-collapsed"); store("hidden"); focusIn(".pb-show"); }
      changed();
    }
    function isOpen() {
      return phone() ? root.classList.contains("pb-sheet-open") : !root.classList.contains("pb-collapsed");
    }
    root.querySelectorAll("[data-pb-sidebar-open]").forEach(function (b) {
      b.addEventListener("click", function () { open(b.getAttribute("data-pb-sidebar-open") || null); });
    });
    root.querySelectorAll("[data-pb-sidebar-close]").forEach(function (b) {
      b.addEventListener("click", close);
    });
    document.addEventListener("keydown", function (e) {
      if (e.key === "Escape" && phone() && root.classList.contains("pb-sheet-open") && !e.defaultPrevented &&
          !document.querySelector(".pb-modal:not([hidden]), .modal.show, dialog[open]")) close();
    });
    // Phone ↔ wide screen (a rotated tablet, a resized window): the sheet doesn't carry over.
    function switched() {
      root.classList.toggle("pb-phone", phone());
      if (!phone() && root.classList.contains("pb-sheet-open")) { root.classList.remove("pb-sheet-open"); lock(false); }
      if (opts.onPhone) opts.onPhone(phone());
      changed();
    }
    if (mq) { if (mq.addEventListener) mq.addEventListener("change", switched); else if (mq.addListener) mq.addListener(switched); }
    root.classList.toggle("pb-phone", phone());
    return { open: open, close: close, isOpen: isOpen, phone: phone };
  };

  // Call `fn` (throttled to one frame) whenever `el` changes size — the canvas area grows
  // or shrinks without the window changing: Wagtail's preview / comments panel, its menu,
  // the sidebar hidden or shown.
  window.prblmOnResize = function (el, fn) {
    var queued = false;
    function later() {
      if (queued) return; queued = true;
      requestAnimationFrame(function () { queued = false; fn(); });
    }
    if (el && window.ResizeObserver) {
      var last = "";
      new ResizeObserver(function () {
        var size = el.clientWidth + "x" + el.clientHeight;
        if (size !== last) { last = size; later(); }
      }).observe(el);
    }
    window.addEventListener("resize", later);
  };
})();
