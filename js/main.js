(function () {
  "use strict";
  var root = document.documentElement;
  var reduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  /* nav background once the page scrolls */
  var nav = document.querySelector("nav");
  if (nav) {
    var onScroll = function () { nav.classList.toggle("scrolled", window.scrollY > 30); };
    window.addEventListener("scroll", onScroll, { passive: true });
    onScroll();
  }

  /* close the mobile menu after picking a link */
  document.querySelectorAll(".menu a").forEach(function (a) {
    a.addEventListener("click", function () { a.closest("details").open = false; });
  });

  /* reveal on scroll. Content is visible by default; hiding only starts once this runs. */
  if ("IntersectionObserver" in window && !reduced) {
    root.classList.add("js");
    var io = new IntersectionObserver(function (entries) {
      entries.forEach(function (e) {
        if (e.isIntersecting) { e.target.classList.add("in"); io.unobserve(e.target); }
      });
    }, { threshold: 0.12, rootMargin: "0px 0px -6% 0px" });
    document.querySelectorAll(".reveal").forEach(function (el) { io.observe(el); });
  }

  /* counters */
  document.querySelectorAll("[data-count]").forEach(function (el) {
    var target = parseFloat(el.getAttribute("data-count"));
    var suffix = el.getAttribute("data-suffix") || "";
    if (reduced || !("IntersectionObserver" in window)) { el.textContent = target + suffix; return; }
    var cio = new IntersectionObserver(function (entries) {
      if (!entries[0].isIntersecting) return;
      cio.disconnect();
      var start = null;
      (function tick(now) {
        if (!start) start = now;
        var p = Math.min((now - start) / 1400, 1);
        el.textContent = Math.round(target * (1 - Math.pow(1 - p, 3))) + suffix;
        if (p < 1) requestAnimationFrame(tick);
      })(performance.now());
    }, { threshold: 0.6 });
    cio.observe(el);
  });

  /* videos: play while on screen (and on hover for reels), pause otherwise. Sound button unmutes. */
  var vids = document.querySelectorAll("video[data-auto]");
  if ("IntersectionObserver" in window) {
    var vio = new IntersectionObserver(function (entries) {
      entries.forEach(function (e) {
        var v = e.target;
        if (e.isIntersecting && !reduced) { var p = v.play(); if (p) p.catch(function () {}); }
        else v.pause();
      });
    }, { threshold: 0.35 });
    vids.forEach(function (v) { vio.observe(v); });
  }
  document.querySelectorAll(".reel").forEach(function (reel) {
    var v = reel.querySelector("video");
    var btn = reel.querySelector(".sound");
    if (!v || !btn) return;
    var ICON_OFF = btn.innerHTML;
    var ICON_ON = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M11 5 6 9H2v6h4l5 4V5z"/><path d="M15.5 8.5a5 5 0 0 1 0 7M19 5a10 10 0 0 1 0 14"/></svg>';
    reel.addEventListener("click", function () {
      var turnOn = v.muted;
      document.querySelectorAll(".reel video").forEach(function (o) {
        if (o !== v && !o.muted) { o.muted = true; o.closest(".reel").querySelector(".sound").innerHTML = ICON_OFF; }
      });
      v.muted = !turnOn;
      btn.innerHTML = turnOn ? ICON_ON : ICON_OFF;
      btn.setAttribute("aria-label", turnOn ? "Mute" : "Play with sound");
      if (turnOn) { v.currentTime = 0; v.play(); }
    });
  });
})();

/* GitHub board: only repos listed below are shown. Anything else on the profile stays off the page. */
(function () {
  "use strict";
  var board = document.getElementById("ghBoard");
  if (!board) return;

  var STATUS = {
    "In Progress": ["ObsidianBrowser", "ai-engineering-from-scratch", "hyperframes"],
    "Completed": ["portfolio", "jhon-hub-work"],
    "Hold": ["barehands"]
  };
  var FALLBACK = [
    { name: "jhon-hub-work", html_url: "https://github.com/jhon-hub-work/jhon-hub-work", description: "My GitHub profile README.", language: "Python", stargazers_count: 0, pushed_at: "2026-09-23T00:00:00Z", fork: false },
    { name: "portfolio", html_url: "https://github.com/jhon-hub-work/portfolio", description: "This site. Hand-written HTML, CSS and JavaScript. No framework, no build step.", language: "HTML", stargazers_count: 0, pushed_at: "2026-08-30T00:00:00Z", fork: false },
    { name: "ai-engineering-from-scratch", html_url: "https://github.com/jhon-hub-work/ai-engineering-from-scratch", description: "Learn it. Build it. Ship it for others.", language: "", stargazers_count: 0, pushed_at: "2026-08-30T00:00:00Z", fork: true },
    { name: "barehands", html_url: "https://github.com/jhon-hub-work/barehands", description: "Move things on your screen with your bare hands. A webcam-powered, hand-tracked interface for your AI.", language: "", stargazers_count: 0, pushed_at: "2026-08-17T00:00:00Z", fork: true },
    { name: "hyperframes", html_url: "https://github.com/jhon-hub-work/hyperframes", description: "Write HTML. Render video. Built for agents.", language: "", stargazers_count: 0, pushed_at: "2026-07-23T00:00:00Z", fork: true },
    { name: "ObsidianBrowser", html_url: "https://github.com/jhon-hub-work/ObsidianBrowser", description: "A workspace-first Chromium browser for builders. Electron, local-first, private windows, network-level ad blocking.", language: "JavaScript", stargazers_count: 1, pushed_at: "2026-07-22T00:00:00Z", fork: false }
  ];

  function statusOf(name) {
    for (var s in STATUS) if (STATUS[s].indexOf(name) > -1) return s;
    return null;
  }

  function el(tag, cls, text) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text != null) e.textContent = text;
    return e;
  }

  function card(r) {
    var a = el("a", "repo");
    a.href = r.html_url; a.target = "_blank"; a.rel = "noopener";
    var top = el("div");
    top.appendChild(el("span", "name", r.name));
    if (r.fork) top.appendChild(el("span", "fork", "fork"));
    a.appendChild(top);
    a.appendChild(el("p", null, r.description || ""));
    var meta = el("div", "meta");
    if (r.language) meta.appendChild(el("span", null, r.language));
    meta.appendChild(el("span", null, "★ " + (r.stargazers_count || 0)));
    meta.appendChild(el("span", null, new Date(r.pushed_at).toLocaleDateString(undefined, { year: "numeric", month: "short" })));
    a.appendChild(meta);
    return a;
  }

  function render(list) {
    var counts = {};
    list.forEach(function (r) {
      var s = statusOf(r.name);
      if (!s) return;
      counts[s] = (counts[s] || 0) + 1;
      board.querySelector('[data-status="' + s + '"] .list').appendChild(card(r));
    });
    board.querySelectorAll(".col").forEach(function (col) {
      col.querySelector(".count").textContent = counts[col.getAttribute("data-status")] || 0;
    });
  }

  fetch("https://api.github.com/users/jhon-hub-work/repos?per_page=100&sort=pushed", { headers: { Accept: "application/vnd.github+json" } })
    .then(function (res) { if (!res.ok) throw new Error(res.status); return res.json(); })
    .then(render)
    .catch(function () { render(FALLBACK); });
})();
