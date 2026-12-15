// Les liens vers la boîte à outils (outils.hosinsul.ca) et le site de gestion
// (gestion.hosinsul.ca) s'ouvrent dans un nouvel onglet, partout sur le site :
// menus du haut et mobile, boutons de l'accueil, liens dans les pages.
(function () {
  document.querySelectorAll('a[href^="https://outils.hosinsul.ca"], a[href^="https://gestion.hosinsul.ca"]').forEach(function (a) {
    a.target = "_blank";
    a.rel = "noopener";
  });
})();
