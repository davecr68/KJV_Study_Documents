(function () {
  var button = document.getElementById("theme-toggle");
  if (!button) return;

  function effective() {
    var set = document.documentElement.getAttribute("data-theme");
    if (set === "light" || set === "dark") return set;
    return window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
  }

  function label() {
    button.textContent = effective() === "dark" ? "Light theme" : "Dark theme";
  }

  button.addEventListener("click", function () {
    var next = effective() === "dark" ? "light" : "dark";
    document.documentElement.setAttribute("data-theme", next);
    try { localStorage.setItem("kjv-theme", next); } catch (error) {}
    label();
  });
  label();
})();
