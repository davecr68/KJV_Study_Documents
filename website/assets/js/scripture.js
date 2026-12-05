(function () {
  var form = document.getElementById("scripture-filters");
  var items = Array.prototype.slice.call(document.querySelectorAll("[data-parts]"));
  if (!form || !items.length) return;

  function value(name) {
    var field = form.elements[name];
    return field ? String(field.value || "").trim() : "";
  }

  function partCovers(part, chapter, verse) {
    var startC = Number(part[1]);
    var startV = part[2] === "" ? null : Number(part[2]);
    var endC = Number(part[3]);
    var endV = part[4] === "" ? null : Number(part[4]);
    if (chapter < startC || chapter > endC) return false;
    if (!verse) return true;
    if (startV === null || endV === null) return true;
    if (startC === endC) return verse >= startV && verse <= endV;
    if (chapter === startC) return verse >= startV;
    if (chapter === endC) return verse <= endV;
    return true;
  }

  function apply() {
    var book = value("book");
    var chapter = value("chapter");
    var verse = value("verse");
    var query = value("q").toLowerCase();
    items.forEach(function (item) {
      var parts = (item.getAttribute("data-parts") || "").split(";").filter(Boolean).map(function (packed) {
        return packed.split("|");
      });
      var text = item.textContent.toLowerCase();
      var matched = parts.some(function (part) {
        if (book && part[0] !== book) return false;
        if (!chapter) return true;
        return partCovers(part, Number(chapter), verse ? Number(verse) : null);
      });
      if (query && text.indexOf(query) === -1) matched = false;
      item.hidden = !matched;
    });
    Array.prototype.forEach.call(document.querySelectorAll("[data-book-section]"), function (section) {
      var visible = section.querySelectorAll("[data-parts]:not([hidden])").length;
      section.hidden = visible === 0;
    });
  }

  form.addEventListener("input", apply);
  form.addEventListener("submit", function (event) { event.preventDefault(); apply(); });
  document.getElementById("clear-scripture").addEventListener("click", function () {
    form.reset();
    apply();
  });
  apply();
})();
