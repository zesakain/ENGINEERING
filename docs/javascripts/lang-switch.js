/* Language switcher: keep the current lesson path when switching en <-> id.
   Both sites expose identical URL trees (untranslated lessons render an explicit status page). */
(function () {
  function fix() {
    var links = document.querySelectorAll(".md-select__link[hreflang]");
    if (!links.length) return;
    var scopes = Array.prototype.map.call(links, function (a) {
      return new URL(a.getAttribute("href"), document.baseURI).pathname.replace(/\/?$/, "/");
    });
    // longest scope that prefixes the current path is the current language site
    var path = location.pathname;
    var cur = scopes.filter(function (s) { return path.indexOf(s) === 0; })
                    .sort(function (a, b) { return b.length - a.length; })[0];
    if (!cur) return;
    var rel = path.slice(cur.length);
    links.forEach(function (a, i) {
      a.setAttribute("href", scopes[i] + rel + location.search + location.hash);
    });
  }
  if (window.document$) window.document$.subscribe(fix); else document.addEventListener("DOMContentLoaded", fix);
})();
