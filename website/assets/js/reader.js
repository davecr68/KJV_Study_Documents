(function () {
  var root = document.documentElement;
  var layout = document.querySelector(".reader-layout");
  var toggle = document.getElementById("toc-toggle");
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
  if (toggle && layout) {
    toggle.addEventListener("click", function () {
      var open = layout.classList.toggle("toc-open");
      toggle.setAttribute("aria-expanded", open ? "true" : "false");
      try { localStorage.setItem("kjv-toc", open ? "open" : "closed"); } catch (error) {}
    });
    var stored = "";
    try { stored = localStorage.getItem("kjv-toc") || ""; } catch (error) {}
    var wide = window.matchMedia("(min-width: 861px)").matches;
    var openNow = stored ? stored === "open" : wide;
    layout.classList.toggle("toc-open", openNow);
    toggle.setAttribute("aria-expanded", openNow ? "true" : "false");
  }
})();
