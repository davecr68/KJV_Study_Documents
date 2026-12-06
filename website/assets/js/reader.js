(function () {
  var root = document.documentElement;
  var layout = document.querySelector(".reader-layout");
  var down = document.getElementById("font-down");
  var up = document.getElementById("font-up");
  var printButton = document.getElementById("print-doc");

  function scale() {
    var value = parseFloat(root.style.getPropertyValue("--reader-scale") || "1");
    return Number.isFinite(value) ? value : 1;
  }

  function setScale(value) {
    var next = Math.min(1.4, Math.max(0.9, Math.round(value * 10) / 10));
    root.style.setProperty("--reader-scale", String(next));
    try { localStorage.setItem("kjv-font", String(next)); } catch (error) {}
  }

  if (down) down.addEventListener("click", function () { setScale(scale() - 0.1); });
  if (up) up.addEventListener("click", function () { setScale(scale() + 0.1); });
  if (printButton) printButton.addEventListener("click", function () { window.print(); });
  if (!layout) return;

  var panels = {
    toc: { attr: "data-toc", storage: "kjv-toc" },
    side: { attr: "data-side", storage: "kjv-side" }
  };

  function isOpen(name) {
    return root.getAttribute(panels[name].attr) !== "closed";
  }

  function syncButtons(name) {
    var open = isOpen(name);
    document.querySelectorAll('[data-panel="' + name + '"]').forEach(function (button) {
      button.setAttribute("aria-expanded", open ? "true" : "false");
    });
  }

  function setOpen(name, open) {
    var panel = panels[name];
    root.setAttribute(panel.attr, open ? "open" : "closed");
    try { localStorage.setItem(panel.storage, open ? "open" : "closed"); } catch (error) {}
    syncButtons(name);
    if (open && window.matchMedia("(max-width: 860px)").matches) {
      var shown = document.getElementById(name === "toc" ? "doc-toc" : "doc-side");
      if (shown && shown.scrollIntoView) shown.scrollIntoView({ block: "nearest" });
    }
  }

  Object.keys(panels).forEach(function (name) {
    syncButtons(name);
    document.querySelectorAll('[data-panel="' + name + '"]').forEach(function (button) {
      button.addEventListener("click", function () {
        var hide = button.classList.contains("panel-close");
        setOpen(name, hide ? false : !isOpen(name));
      });
    });
  });
})();
