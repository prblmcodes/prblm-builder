/* prblm-builder — find Wagtail's StreamField objects.

   The builder drives the page's StreamField through Wagtail's own JavaScript (insert,
   move, delete, getState / setState), so Wagtail saves the sections itself. Wagtail 8.x
   keeps the field's root object on its element (`<id>-root`.rootBlock); Wagtail 7.0 doesn't,
   so this wraps the StreamBlock definition's render() — registered with telepath by
   Wagtail's blocks.js, which loads after this file — and remembers each StreamField by its
   prefix in `window.__prblmStreams` (e.g. `__prblmStreams.body`). Loaded synchronously,
   before Wagtail's StreamField scripts. */
(function () {
  "use strict";
  var NAME = "wagtail.blocks.StreamBlock";
  window.__prblmStreams = window.__prblmStreams || {};
  function patch(cls) {
    if (!cls || !cls.prototype || cls.prototype.__prblmPatched) return;
    var render = cls.prototype.render;
    cls.prototype.render = function (placeholder, prefix) {
      var block = render.apply(this, arguments);
      try { window.__prblmStreams[prefix] = block; } catch (e) {}
      try { document.dispatchEvent(new CustomEvent("prblm-builder:stream", { detail: { prefix: prefix } })); } catch (e) {}
      return block;
    };
    cls.prototype.__prblmPatched = true;
  }
  function hook(tp) {
    if (!tp || tp.__prblmHooked) return;
    tp.__prblmHooked = true;
    if (tp.constructors && tp.constructors[NAME]) patch(tp.constructors[NAME]);
    var register = tp.register;
    if (typeof register === "function") {
      tp.register = function (name, cls) {
        if (name === NAME) patch(cls);
        return register.apply(this, arguments);
      };
    }
  }
  if (window.telepath) { hook(window.telepath); return; }
  var current;
  try {
    Object.defineProperty(window, "telepath", {
      configurable: true,
      get: function () { return current; },
      set: function (value) {
        current = value;
        Object.defineProperty(window, "telepath", { value: value, writable: true, configurable: true });
        hook(value);
      },
    });
  } catch (e) {}
})();
