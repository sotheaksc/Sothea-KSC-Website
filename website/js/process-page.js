/*
 * /process/ blog page: language and theme buttons.
 * Uses the same saved settings as the homepage (sothea-lang, sothea-theme),
 * so a visitor's choice follows them between the two pages.
 */
(function () {
  "use strict";

  var root = document.documentElement;
  var langBtn = document.getElementById("lang-toggle");
  var themeBtn = document.getElementById("theme-toggle");

  var SUN = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/></svg>';
  var MOON = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M21 12.8A9 9 0 1 1 11.2 3a7 7 0 0 0 9.8 9.8z"/></svg>';

  function save(key, value) {
    try { localStorage.setItem(key, value); } catch (e) { /* private mode: keep it for this visit only */ }
  }

  function currentLang() {
    return root.lang === "km" ? "km" : "en";
  }

  function isDark() {
    var t = root.dataset.theme;
    if (t === "dark") return true;
    if (t === "light") return false;
    return window.matchMedia("(prefers-color-scheme: dark)").matches;
  }

  function paintLang() {
    var km = currentLang() === "km";
    langBtn.innerHTML = km ? "English" : '<span class="km-label">ខ្មែរ</span>';
    langBtn.setAttribute("aria-label", km ? "Switch to English" : "ប្តូរទៅភាសាខ្មែរ");
  }

  function paintTheme() {
    var dark = isDark();
    var km = currentLang() === "km";
    var label = dark
      ? (km ? "ប្តូរទៅពណ៌ភ្លឺ" : "Switch to light theme")
      : (km ? "ប្តូរទៅពណ៌ងងឹត" : "Switch to dark theme");
    themeBtn.innerHTML = dark ? SUN : MOON;
    themeBtn.setAttribute("aria-label", label);
    themeBtn.title = label;
  }

  langBtn.addEventListener("click", function () {
    var next = currentLang() === "km" ? "en" : "km";
    root.lang = next;
    save("sothea-lang", next);
    paintLang();
    paintTheme();
  });

  themeBtn.addEventListener("click", function () {
    var next = isDark() ? "light" : "dark";
    root.dataset.theme = next;
    save("sothea-theme", next);
    paintTheme();
  });

  try {
    window.matchMedia("(prefers-color-scheme: dark)").addEventListener("change", paintTheme);
  } catch (e) { /* older browsers */ }

  paintLang();
  paintTheme();
})();
