// Théorie (boîte à outils) et Boutique et Gestion s'ouvrent dans un nouvel
// onglet, dans le menu du haut comme dans le menu mobile.
(function () {
  var cibles = ["https://outils.hosinsul.ca/", "https://gestion.hosinsul.ca/"];
  cibles.forEach(function (url) {
    document.querySelectorAll('.md-tabs a[href="' + url + '"], .md-nav a[href="' + url + '"]').forEach(function (a) {
      a.target = "_blank";
      a.rel = "noopener";
    });
  });
})();
