# hosinsul

Site web statique du Club de Taekwon-Do ITF Hosinsul (Sainte-Thérèse–Blainville),
qui remplace l'ancien site WordPress hosinsul.ca. Construit avec
[MkDocs Material](https://squidfunk.github.io/mkdocs-material/), comme
[la boîte à outils ITF](https://github.com/yvmori1/La-boite-outils-ITF), et
publié par GitHub Pages depuis la branche `gh-pages`.

* Le contenu est dans `docs/` : une page Markdown par page de l'ancien site,
  images dans `docs/images/`, PDF dans `docs/fichiers/`.
* La boutique de l'ancien site n'a pas été reprise.
* **Théorie** pointe vers la boîte à outils (https://outils.hosinsul.ca/) : rien
  n'est copié ici.
* `docs/archives/` garde les anciennes pages « Programmes » (hors menu).

## Travailler en local

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/mkdocs serve
```

## Publier

Le site se publie sans GitHub Actions : la commande construit le site et le
pousse dans la branche `gh-pages`, que GitHub Pages sert.

```bash
.venv/bin/mkdocs gh-deploy
```

## Réimporter depuis WordPress

`scripts/importer-wordpress.py` relit hosinsul.ca (API REST de WordPress) et
réécrit les pages importées et leurs médias dans `docs/` (il faut pandoc).
Les pages écrites à la main (`index.md`, `nous-contacter.md`,
`mediatheque/index.md`) ne sont pas touchées.
