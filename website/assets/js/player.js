(function () {
  var dock = null;

  function parseUrl(value) {
    try {
      return new URL(value, window.location.href);
    } catch (error) {
      return null;
    }
  }

  function hostName(url) {
    return url.hostname.replace(/^www\./, "");
  }

  function videoId(url) {
    var host = hostName(url);
    if (host === "youtu.be") {
      return url.pathname.split("/").filter(Boolean)[0] || "";
    }
    if (host === "youtube.com" || host === "m.youtube.com") {
      if (url.pathname === "/watch") return url.searchParams.get("v") || "";
      var embed = url.pathname.match(/^\/embed\/([^/?]+)/);
      if (embed && embed[1] !== "videoseries") return embed[1];
      var shorts = url.pathname.match(/^\/shorts\/([^/?]+)/);
      if (shorts) return shorts[1];
    }
    return "";
  }

  function playlistId(url) {
    var host = hostName(url);
    if (host !== "youtube.com" && host !== "m.youtube.com") return "";
    if (url.pathname === "/playlist") return url.searchParams.get("list") || "";
    return "";
  }

  function safeId(value) {
    return /^[A-Za-z0-9_-]{6,}$/.test(value);
  }

  function embedSrc(href) {
    var url = parseUrl(href);
    if (!url) return "";
    var id = videoId(url);
    if (safeId(id)) {
      return "https://www.youtube-nocookie.com/embed/" + encodeURIComponent(id) + "?rel=0&autoplay=1";
    }
    var list = playlistId(url);
    if (safeId(list)) {
      return "https://www.youtube-nocookie.com/embed/videoseries?list=" + encodeURIComponent(list) + "&rel=0";
    }
    return "";
  }

  function ensure() {
    if (dock) return dock;
    dock = document.createElement("section");
    dock.className = "audio-dock";
    dock.hidden = true;
    dock.setAttribute("aria-label", "Audiocast player");
    dock.innerHTML =
      '<div class="audio-dock-bar">' +
      '<p class="audio-dock-title"></p>' +
      '<a class="audio-dock-open" target="_blank" rel="noopener noreferrer">YouTube</a>' +
      '<button type="button" class="audio-dock-close">Close</button>' +
      "</div>" +
      '<div class="audio-dock-frame"></div>';
    document.body.appendChild(dock);
    dock.querySelector(".audio-dock-close").addEventListener("click", close);
    return dock;
  }

  function close() {
    if (!dock) return;
    dock.hidden = true;
    dock.querySelector(".audio-dock-frame").replaceChildren();
  }

  function play(href, label) {
    var src = embedSrc(href);
    if (!src) return false;
    var panel = ensure();
    var frame = document.createElement("iframe");
    frame.src = src;
    frame.title = label || "Research audiocast";
    frame.allow = "accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture; web-share";
    frame.allowFullscreen = true;
    frame.referrerPolicy = "strict-origin-when-cross-origin";
    var box = panel.querySelector(".audio-dock-frame");
    box.replaceChildren(frame);
    panel.querySelector(".audio-dock-title").textContent = label || "Research audiocast";
    var open = panel.querySelector(".audio-dock-open");
    open.href = href;
    panel.hidden = false;
    return true;
  }

  document.addEventListener("click", function (event) {
    if (event.defaultPrevented || event.button !== 0) return;
    if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
    var link = event.target.closest("a[href]");
    if (!link || link.classList.contains("audio-dock-open")) return;
    var href = link.href;
    if (!embedSrc(href)) return;
    event.preventDefault();
    var label = link.getAttribute("data-audiocast") || link.textContent || "";
    play(href, label.replace(/\s+/g, " ").trim());
  });

  document.addEventListener("keydown", function (event) {
    if (event.key === "Escape") close();
  });
})();
