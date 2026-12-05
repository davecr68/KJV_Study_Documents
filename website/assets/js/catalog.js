(function () {
  var cards = Array.prototype.slice.call(document.querySelectorAll("[data-doc]"));
  if (!cards.length) return;
  var form = document.getElementById("filters");
  if (!form) return;
  var count = document.getElementById("result-count");
  var empty = document.getElementById("empty-state");
  var fullText = {};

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

  function matchesScripture(card) {
    var book = value("book");
    var chapter = value("chapter");
    var verse = value("verse");
    if (!book && !chapter && !verse) return true;
    var packed = (card.getAttribute("data-refs") || "").split(";").filter(Boolean);
    return packed.some(function (item) {
      var part = item.split("|");
      if (book && part[0] !== book) return false;
      if (!chapter) return true;
      return partCovers(part, Number(chapter), verse ? Number(verse) : null);
    });
  }

  function haystack(card) {
    var extra = fullText[card.getAttribute("data-doc")] || "";
    return ((card.getAttribute("data-search") || "") + " " + extra).toLowerCase();
  }

  function apply() {
    var tokens = value("q").toLowerCase().split(/\s+/).filter(Boolean);
    var category = value("category");
    var keyword = value("keyword").toLowerCase();
    var audio = value("audio");
    var shown = [];
    cards.forEach(function (card) {
      var categories = (card.getAttribute("data-categories") || "").split(/\s+/);
      var keywords = (card.getAttribute("data-keywords") || "").toLowerCase();
      var text = haystack(card);
      var visible = tokens.every(function (token) { return text.indexOf(token) !== -1; })
        && (!category || categories.indexOf(category) !== -1)
        && (!keyword || keywords.indexOf(keyword) !== -1)
        && (!audio || (card.getAttribute("data-audio") === "yes") === (audio === "yes"))
        && matchesScripture(card);
      card.hidden = !visible;
      if (visible) shown.push(card);
    });
    var sort = value("sort") || "alpha";
    shown.sort(function (a, b) {
      if (sort === "updated" || sort === "added") {
        var key = sort === "updated" ? "data-updated" : "data-added";
        return (b.getAttribute(key) || "").localeCompare(a.getAttribute(key) || "");
      }
      return (a.getAttribute("data-title") || "").localeCompare(b.getAttribute("data-title") || "");
    });
    var parent = cards[0].parentNode;
    shown.forEach(function (card) { parent.appendChild(card); });
    if (count) count.textContent = "Showing " + shown.length + " of " + cards.length;
    if (empty) empty.hidden = shown.length !== 0;
  }

  form.addEventListener("input", apply);
  form.addEventListener("submit", function (event) {
    event.preventDefault();
    apply();
  });
  var clear = document.getElementById("clear-filters");
  if (clear) {
    clear.addEventListener("click", function () {
      form.reset();
      if (window.history && window.history.replaceState) {
        window.history.replaceState(null, "", window.location.pathname);
      }
      apply();
    });
  }

  var params = new URLSearchParams(window.location.search);
  ["q", "category", "book", "chapter", "verse", "keyword", "sort", "audio"].forEach(function (name) {
    if (params.has(name) && form.elements[name]) form.elements[name].value = params.get(name);
  });
  apply();

  var root = document.body.getAttribute("data-root") || "";
  fetch(root + "search-index.json")
    .then(function (response) { return response.ok ? response.json() : {}; })
    .then(function (data) {
      fullText = data.documents || {};
      apply();
    })
    .catch(function () {});
})();
