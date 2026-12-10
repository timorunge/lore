// The one script of the shared site frame, inlined by hash (site/csp.txt). Without it every
// list is plain links and every menu a native details. With it: the "On this page" lists mark
// the heading in view, a menu closes on Escape, a link or a click outside, code blocks get a
// Copy button, the footer's theme picker shows, and the bar's search lists hits as you type.
(function () {
  var navs = Array.prototype.slice.call(document.querySelectorAll("[data-outline]"));
  var links = [];
  navs.forEach(function (n) {
    n.querySelectorAll("a[href^='#']").forEach(function (a) { links.push(a); });
  });
  var heads = [];
  links.forEach(function (a) {
    var h = document.getElementById(decodeURIComponent(a.getAttribute("href").slice(1)));
    if (h && heads.indexOf(h) < 0) heads.push(h);
  });
  heads.sort(function (a, b) {
    return a.getBoundingClientRect().top - b.getBoundingClientRect().top;
  });
  function mark(id) {
    links.forEach(function (a) {
      var on = a.getAttribute("href") === "#" + id;
      a.classList.toggle("on", on);
      if (on) { a.setAttribute("aria-current", "location"); }
      else { a.removeAttribute("aria-current"); }
      if (on && a.closest(".rail")) {
        var box = a.closest(".rail"), r = a.getBoundingClientRect();
        var b = box.getBoundingClientRect();
        if (r.top < b.top || r.bottom > b.bottom) box.scrollTop += r.top - b.top - b.height / 2;
      }
    });
  }
  // The current heading is the last one above 30% of the window.
  function current() {
    var line = window.innerHeight * 0.3;
    var id = heads[0].id;
    heads.forEach(function (h) {
      if (h.getBoundingClientRect().top <= line) id = h.id;
    });
    mark(id);
  }
  if ("IntersectionObserver" in window && heads.length) {
    var io = new IntersectionObserver(current, {
      rootMargin: "0px 0px -70% 0px", threshold: [0, 1]
    });
    heads.forEach(function (h) { io.observe(h); });
    window.addEventListener("scroll", current, { passive: true });
    current();
  }
  document.querySelectorAll("details.menu").forEach(function (d) {
    function close() { d.open = false; d.querySelector("summary").focus(); }
    d.addEventListener("keydown", function (e) {
      if (e.key === "Escape" && d.open) { e.preventDefault(); close(); }
    });
    d.addEventListener("click", function (e) {
      if (e.target.closest && e.target.closest("a")) d.open = false;
    });
    document.addEventListener("click", function (e) {
      if (d.open && !d.contains(e.target)) d.open = false;
    });
  });
})();

// Copy: a quiet button on every code block, shown on hover or focus. It copies the text
// without the prompt (<i>) and says "Copied" through aria-live.
(function () {
  if (!navigator.clipboard) return;
  document.querySelectorAll("main pre").forEach(function (pre) {
    var b = document.createElement("button");
    b.type = "button";
    b.className = "copy";
    b.setAttribute("aria-live", "polite");
    b.textContent = "Copy";
    b.addEventListener("click", function () {
      var c = pre.cloneNode(true);
      c.querySelectorAll("i, button").forEach(function (n) { n.remove(); });
      navigator.clipboard.writeText(c.textContent.replace(/\n$/, "")).then(function () {
        b.textContent = "Copied";
        setTimeout(function () { b.textContent = "Copy"; }, 2000);
      });
    });
    pre.appendChild(b);
  });
})();

// Theme picker: every button[data-pick] on the page (the footer's swatches in details.theme,
// and any a page adds, such as a row of theme screenshots) sets <html data-theme> and keeps
// the choice; light or dark always follows the system. details.theme is hidden until this runs.
(function () {
  var root = document.documentElement;
  var picks = document.querySelectorAll("button[data-pick]");
  function show() {
    picks.forEach(function (b) {
      b.setAttribute("aria-pressed", String(b.getAttribute("data-pick") === root.getAttribute("data-theme")));
    });
  }
  picks.forEach(function (b) {
    b.addEventListener("click", function () {
      var t = b.getAttribute("data-pick");
      root.setAttribute("data-theme", t);
      try { localStorage.setItem("site-theme", t); } catch (e) { /* kept for this page only */ }
      show();
    });
  });
  show();
  document.querySelectorAll("details.theme").forEach(function (d) { d.hidden = false; });
})();

// Search: the bar's form reads index.json beside its action (search/index.json) on first
// use and lists hits in a panel over the page. "/" focuses it; arrows move through the hits;
// Escape closes. Without this the form submits to the search page, which lists the docs.
(function () {
  var box = document.querySelector("search.find");
  if (!box || !window.fetch) return;
  var form = box.querySelector("form"), input = form.querySelector("input");
  var pop = document.createElement("div");
  pop.className = "pop hits";
  pop.hidden = true;
  box.appendChild(pop);
  var index = null;
  function load() {
    if (index) return Promise.resolve(index);
    return fetch(new URL("index.json", form.action)).then(function (r) { return r.json(); })
      .then(function (j) { index = j; return j; });
  }
  function score(d, terms) {
    var t = d.t.toLowerCase(), x = (d.x || "").toLowerCase(), s = 0, at = "";
    for (var i = 0; i < terms.length; i++) {
      var w = terms[i], hit = 0;
      if (t.indexOf(w) >= 0) hit += 10;
      (d.h || []).forEach(function (h) {
        if (h[1].toLowerCase().indexOf(w) >= 0) { hit += 4; if (!at) at = h[0]; }
      });
      if (x.indexOf(w) >= 0) hit += 1;
      if (!hit) return null;
      s += hit;
    }
    return { d: d, s: s, at: at };
  }
  function render(q) {
    var terms = q.toLowerCase().split(/\s+/).filter(Boolean);
    pop.textContent = "";
    if (!terms.length) { pop.hidden = true; return; }
    var hits = index.map(function (d) { return score(d, terms); }).filter(Boolean)
      .sort(function (a, b) { return b.s - a.s; }).slice(0, 8);
    var ol = document.createElement("ol");
    hits.forEach(function (h) {
      var li = document.createElement("li"), a = document.createElement("a");
      a.href = h.d.u + (h.at ? "#" + h.at : "");
      a.textContent = h.d.t;
      if (h.d.g) {
        var g = document.createElement("span");
        g.textContent = h.d.g;
        a.appendChild(g);
      }
      li.appendChild(a);
      ol.appendChild(li);
    });
    if (!hits.length) {
      var p = document.createElement("p");
      p.textContent = "No match";
      pop.appendChild(p);
    }
    pop.appendChild(ol);
    pop.hidden = false;
  }
  input.addEventListener("input", function () {
    load().then(function () { render(input.value); });
  });
  form.addEventListener("submit", function (e) {
    var first = pop.querySelector("a");
    if (first) { e.preventDefault(); location.href = first.href; }
  });
  box.addEventListener("keydown", function (e) {
    var links = Array.prototype.slice.call(pop.querySelectorAll("a"));
    var i = links.indexOf(document.activeElement);
    if (e.key === "Escape") { pop.hidden = true; input.focus(); }
    else if (e.key === "ArrowDown" && links.length) { e.preventDefault(); links[Math.min(i + 1, links.length - 1)].focus(); }
    else if (e.key === "ArrowUp" && links.length) { e.preventDefault(); (i > 0 ? links[i - 1] : input).focus(); }
  });
  document.addEventListener("keydown", function (e) {
    var tag = (e.target.tagName || "").toLowerCase();
    if (e.key === "/" && tag !== "input" && tag !== "textarea" && !e.target.isContentEditable) {
      e.preventDefault();
      input.focus();
    }
  });
  document.addEventListener("click", function (e) {
    if (!box.contains(e.target)) pop.hidden = true;
  });
})();

// The search page opened as search/?q=words (the bar's form without script, or a shared link)
// shows only the pages whose title, summary or headings hold every word.
(function () {
  var groups = document.querySelector(".groups");
  var q = (location.search.match(/[?&]q=([^&]*)/) || [])[1];
  if (!groups || !q) return;
  q = decodeURIComponent(q.replace(/\+/g, " "));
  var input = document.querySelector("search.find input");
  if (input) input.value = q;
  var terms = q.toLowerCase().split(/\s+/).filter(Boolean), any = false;
  Array.prototype.forEach.call(groups.querySelectorAll("section"), function (s) {
    var shown = 0;
    Array.prototype.forEach.call(s.querySelectorAll("li"), function (li) {
      var t = (li.getAttribute("data-x") || li.textContent).toLowerCase();
      var ok = terms.every(function (w) { return t.indexOf(w) >= 0; });
      li.hidden = !ok;
      if (ok) shown++;
    });
    s.hidden = !shown;
    if (shown) any = true;
  });
  if (!any) {
    var p = document.createElement("p");
    p.textContent = "No match";
    groups.appendChild(p);
  }
})();
