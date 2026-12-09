// Before paint: the reader's theme from localStorage onto <html data-theme>. Without it, or
// without a stored choice, the page keeps the theme its generator wrote there.
(function () {
  try {
    var t = localStorage.getItem("site-theme");
    if (/^(kandel|elz|hochburg|schauinsland)$/.test(t || "")) {
      document.documentElement.setAttribute("data-theme", t);
    }
  } catch (e) { /* storage blocked: the default theme stays */ }
})();
