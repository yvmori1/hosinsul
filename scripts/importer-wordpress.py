#!/usr/bin/env python3
"""Importe le contenu de l'ancien site WordPress hosinsul.ca dans docs/.

Lit les pages et articles par l'API REST de WordPress, télécharge les images
et les fichiers (PDF) qu'ils utilisent, puis écrit une page Markdown par page
WordPress. La boutique (WooCommerce) n'est pas importée, et la théorie reste
sur la boîte à outils (https://outils.hosinsul.ca/).

Utilisation : .venv/bin/python scripts/importer-wordpress.py
Il faut pandoc (brew install pandoc) et les modules de requirements-import.txt.
"""
import html
import json
import os
import re
import subprocess
import sys
import urllib.parse
from pathlib import Path

import requests
from bs4 import BeautifulSoup, NavigableString

SITE = "https://hosinsul.ca"
RACINE = Path(__file__).resolve().parent.parent
DOCS = RACINE / "docs"
UA = {"User-Agent": "hosinsul-import/1.0"}

# slug WordPress -> page Markdown (relative à docs/)
PAGES = {
    "qui-sommes-nous": "le-taekwon-do/qui-sommes-nous.md",
    "le-taekwon-do-en-bref": "le-taekwon-do/le-taekwon-do-en-bref.md",
    "les-associations": "le-taekwon-do/les-associations.md",
    "origine-du-logo-taekwon-do-itf": "le-taekwon-do/origine-du-logo.md",
    "notre-equipe": "le-club/notre-equipe.md",
    "adeptes-et-amis-du-club-de-blainville": "mediatheque/adeptes-et-amis.md",
    "souvenirs-formation-des-instructeurs": "mediatheque/formation-des-instructeurs.md",
    "souvenirs-de-luqam": "mediatheque/uqam.md",
    "souvenirs-de-montreal": "mediatheque/montreal.md",
    "souvenirs-voyages-en-coree": "mediatheque/voyages-en-coree.md",
    "souvenirs-de-baie-comeau": "mediatheque/baie-comeau.md",
    "souvenirs-de-drummondville": "mediatheque/drummondville.md",
    "quelques-videos": "mediatheque/videos.md",
    "voyage-en-coree": "mediatheque/voyage-en-coree.md",
    # Ancien programme (hors menu) : la théorie est maintenant sur la boîte à
    # outils ; ces pages sont gardées en archive.
    "programmes": "archives/programmes/index.md",
    "documentation": "archives/programmes/references-theoriques.md",
    "terminolgie-francais-anglais-coreen": "archives/programmes/terminologie.md",
    "la-distance-des-sauts-dans-les-formes": "archives/programmes/distance-des-sauts.md",
    "requis-de-passage-dexamen": "archives/programmes/requis-de-passage.md",
    "ceinture-blanche-10e-grade": "archives/programmes/ceinture-blanche-10e-grade.md",
    "ceinture-blanche-i-9e-grade": "archives/programmes/ceinture-blanche-i-9e-grade.md",
    "ceinture-jaune-8e-grade": "archives/programmes/ceinture-jaune-8e-grade.md",
    "ceinture-jaune-i-7e-grade": "archives/programmes/ceinture-jaune-i-7e-grade.md",
    "ceinture-verte-6e-grade": "archives/programmes/ceinture-verte-6e-grade.md",
    "ceinture-verte-i-5e-grade": "archives/programmes/ceinture-verte-i-5e-grade.md",
    "ceinture-bleu-4e-grade": "archives/programmes/ceinture-bleu-4e-grade.md",
    "ceinture-bleu-i-3e-grade": "archives/programmes/ceinture-bleu-i-3e-grade.md",
    "ceinture-rouge-2e-grade": "archives/programmes/ceinture-rouge-2e-grade.md",
    "ceinture-rouge-i-1er-grade": "archives/programmes/ceinture-rouge-i-1er-grade.md",
}
ARTICLES = {
    "examen-de-ceinture-noire-a-blainville": "nouvelles/examen-de-ceinture-noire-a-blainville.md",
}
EQUIPE = {
    "yannick-drolet": ("le-club/equipe/yannick-drolet.md", "Yannick Drolet"),
    "yves-morin": ("le-club/equipe/yves-morin.md", "Yves Morin"),
    "jean-benoit-labbe": ("le-club/equipe/jean-benoit-labbe.md", "Jean-Benoit Labbé"),
}
ACCUEIL = [
    "2026/04/BaniereHOSINSUL-1-scaled.png",
    "2024/02/231-2-scaled.jpg",
    "2024/02/D10.jpg",
    "2024/02/D17-scaled.jpeg",
    "2019/10/cropped-TKD_Blainville-e1600021902542.png",
]
# Adresses de l'ancien site -> page du nouveau (liens internes)
CHEMINS = {
    "/": "index.md",
    # l'horaire est le calendrier de gestion.hosinsul.ca (vue du mois)
    "/horaire/": "https://gestion.hosinsul.ca/calendrier?vue=mois",
    "/nous-contacter/": "nous-contacter.md",
    "/informations/": "le-taekwon-do/qui-sommes-nous.md",
    "/le-club-de-blainville/": "le-club/notre-equipe.md",
    "/mediateque/": "mediatheque/index.md",
    "/programmes/ceintures-de-couleurs/": "archives/programmes/index.md",
    "/programmes/ceintures-noires/": "archives/programmes/index.md",
}
for slug, (md, _) in EQUIPE.items():
    CHEMINS[f"/our-team/{slug}/"] = md

session = requests.Session()
session.headers.update(UA)
telecharges = {}


def get_json(url):
    r = session.get(url, timeout=60)
    r.raise_for_status()
    return r.json()


def normaliser(url):
    url = html.unescape(url.strip())
    url = re.sub(r"^https?://(www\.)?(taekwondo\.praevidere\.com|hosinsul\.ca)", SITE, url)
    if url.startswith("/") and not url.startswith("//"):
        url = SITE + url
    return url


def telecharger(url):
    """Télécharge un fichier de wp-content/uploads ; rend son chemin sous docs/."""
    url = normaliser(url)
    if url in telecharges:
        return telecharges[url]
    chemin = urllib.parse.urlparse(url).path
    m = re.match(r"/wp-content/uploads/(.+)$", chemin)
    if not m:
        return None
    rel = urllib.parse.unquote(m.group(1))
    ext = rel.rsplit(".", 1)[-1].lower()
    dossier = "images" if ext in ("jpg", "jpeg", "png", "gif", "webp", "svg") else "fichiers"
    # version originale plutôt qu'une vignette (-600x400) ou « -scaled »
    candidats = []
    orig = re.sub(r"-\d+x\d+(\.\w+)$", r"\1", rel)
    if orig != rel:
        candidats.append(orig)
    candidats.append(rel)
    for c in candidats:
        dest = DOCS / dossier / c
        if dest.exists():
            telecharges[url] = f"{dossier}/{c}"
            return telecharges[url]
        r = session.get(f"{SITE}/wp-content/uploads/{urllib.parse.quote(c)}", timeout=120)
        if r.ok and len(r.content) > 0:
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(r.content)
            print("  ↓", c, file=sys.stderr)
            telecharges[url] = f"{dossier}/{c}"
            return telecharges[url]
    print("  ! introuvable :", url, file=sys.stderr)
    telecharges[url] = None
    return None


def relatif(cible, page):
    return os.path.relpath(cible, os.path.dirname(page) or ".").replace(os.sep, "/")


def lien_interne(href, page):
    url = normaliser(href)
    p = urllib.parse.urlparse(url)
    if p.netloc != "hosinsul.ca":
        return href
    if p.path.startswith("/wp-content/uploads/"):
        f = telecharger(url)
        return relatif(f, page) if f else href
    if p.path in CHEMINS:
        cible = CHEMINS[p.path]
        return cible if cible.startswith("http") else relatif(cible, page)
    slug = p.path.rstrip("/").rsplit("/", 1)[-1]
    if slug in PAGES:
        return relatif(PAGES[slug], page)
    if slug in ARTICLES:
        return relatif(ARTICLES[slug], page)
    return href


def meilleure_image(img):
    """L'image la plus grande proposée (srcset), sinon src."""
    src = img.get("src") or ""
    srcset = img.get("srcset") or ""
    best, best_w = src, 0
    for part in srcset.split(","):
        bits = part.strip().split()
        if len(bits) == 2 and bits[1].endswith("w"):
            w = int(bits[1][:-1])
            if w > best_w:
                best, best_w = bits[0], w
    return best


def nettoyer(soup, page):
    for t in soup.find_all(["script", "style", "noscript"]):
        t.decompose()
    for img in soup.find_all("img"):
        f = telecharger(meilleure_image(img))
        if f:
            img["src"] = relatif(f, page)
    for a in soup.find_all("a", href=True):
        a["href"] = lien_interne(a["href"], page)
    for a in soup.find_all("a"):
        if not a.get_text(strip=True) and not a.find("img"):
            a.decompose()
    for td in soup.find_all(["td", "th"]):
        for br in td.find_all("br"):
            br.decompose()
    for fig in soup.find_all("figure"):
        if fig.find("table"):
            fig.unwrap()
    for h in soup.find_all("h1"):
        h.name = "h2"
    for t in soup.find_all(["mark", "span"]):
        t.unwrap()
    for h in soup.find_all(re.compile("^h[1-6]$")):
        for s in h.find_all(["strong", "b"]):
            s.unwrap()
    for t in soup.find_all(True):
        for att in list(t.attrs):
            if t.name == "iframe" and att in ("src", "title", "allow", "allowfullscreen"):
                continue
            if att in ("href", "src", "alt", "colspan", "rowspan"):
                continue
            del t[att]
    for p in soup.find_all("p"):
        if not p.get_text(strip=True) and not p.find(["img", "iframe"]):
            p.decompose()
    return soup


def pandoc(fragment):
    r = subprocess.run(
        ["pandoc", "-f", "html", "-t", "gfm-raw_attribute", "--wrap=none"],
        input=fragment, capture_output=True, text=True, check=True,
    )
    md = r.stdout.strip()
    # sauts de ligne <br> : pandoc écrit « \\ » en fin de ligne, que MkDocs
    # ne comprend pas ; on met deux espaces (et rien en fin de paragraphe)
    md = re.sub(r"\\\n(?=\s*\n|$)", "\n", md + "\n").strip()
    md = re.sub(r"\\$", "", md)
    md = re.sub(r"\\\n", "  \n", md)
    return md


def galerie(fig, page):
    lignes = ['<div class="galerie" markdown>', ""]
    for img in fig.find_all("img"):
        f = telecharger(meilleure_image(img))
        if not f:
            continue
        alt = (img.get("alt") or "").replace("]", "")
        legende = img.find_parent("figure").find("figcaption")
        titre = legende.get_text(" ", strip=True) if legende and legende.find_parent("figure") is img.find_parent("figure") else ""
        ligne = f"![{alt}]({relatif(f, page)})"
        if titre:
            ligne += '{ data-title="' + titre.replace('"', "'") + '" }'
        lignes.append(ligne)
    lignes += ["", "</div>"]
    return "\n".join(lignes)


def video(fig):
    iframe = fig.find("iframe")
    src = iframe["src"].split("?")[0]
    titre = iframe.get("title", "")
    cap = fig.find("figcaption")
    leg = cap.get_text(" ", strip=True) if cap else ""
    out = f'<div class="video"><iframe src="{src}" title="{html.escape(titre)}" loading="lazy" allow="accelerometer; clipboard-write; encrypted-media; gyroscope; picture-in-picture; web-share" allowfullscreen></iframe></div>'
    if leg:
        out += f"\n\n*{leg}*"
    return out


def convertir(contenu, page):
    soup = BeautifulSoup(contenu, "html.parser")
    morceaux = []
    tampon = []

    def vider():
        if tampon:
            frag = BeautifulSoup("".join(str(x) for x in tampon), "html.parser")
            md = pandoc(str(nettoyer(frag, page)))
            if md:
                morceaux.append(md)
            tampon.clear()

    for el in list(soup.children):
        if isinstance(el, NavigableString):
            if el.strip():
                tampon.append(el)
            continue
        classes = el.get("class") or []
        if el.name == "figure" and "wp-block-gallery" in classes:
            vider()
            morceaux.append(galerie(el, page))
        elif el.name == "figure" and "wp-block-embed" in classes and el.find("iframe"):
            vider()
            morceaux.append(video(el))
        else:
            tampon.append(el)
    vider()
    md = "\n\n".join(morceaux)
    md = re.sub(r"\n{3,}", "\n\n", md)
    return md


def ecrire(page, titre, corps, avant=""):
    dest = DOCS / page
    dest.parent.mkdir(parents=True, exist_ok=True)
    texte = f"# {titre}\n\n{avant}{corps.strip()}\n"
    dest.write_text(texte, encoding="utf-8")
    print("✓", page, file=sys.stderr)


def equipe_page(p):
    md = PAGES["notre-equipe"]
    soup = BeautifulSoup(p["content"]["rendered"], "html.parser")
    cartes = ['<div class="grid cards equipe" markdown>', ""]
    for col in soup.select(".wp-block-columns"):
        img = col.find("img")
        nom = col.find("h2").get_text(strip=True)
        role = col.find("h2").find_next("p").get_text("\n", strip=True)
        role = role.replace("Maintre", "Maître").replace("degrée", "degré")
        lien = lien_interne(col.find("a")["href"], md)
        photo = relatif(telecharger(meilleure_image(img)), md)
        cartes.append(f"-   [![{nom}]({photo}){{ .portrait }}]({lien})")
        cartes.append("")
        cartes.append(f"    **[{nom}]({lien})**")
        cartes.append("")
        for ligne in role.splitlines():
            cartes.append(f"    {ligne}  ")
        cartes.append("")
    cartes.append("</div>")
    ecrire(md, titre_de(p), "\n".join(cartes))


def titre_de(p):
    return html.unescape(p["title"]["rendered"]).strip()


def main():
    pages = get_json(f"{SITE}/wp-json/wp/v2/pages?per_page=100")
    articles = get_json(f"{SITE}/wp-json/wp/v2/posts?per_page=100")
    par_slug = {p["slug"]: p for p in pages}
    for slug, md in PAGES.items():
        p = par_slug[slug]
        corps = convertir(p["content"]["rendered"], md)
        titre = titre_de(p)
        # « Qui sommes-nous? » répète son titre en h2
        corps = re.sub(r"^## " + re.escape(titre) + r"\s*\n", "", corps)
        avant = ""
        if slug == "les-associations":
            # une liste de liens, un par ligne
            corps = "\n".join("- " + l.strip() for l in corps.splitlines() if l.strip())
        if md.startswith("archives/"):
            avant = (
                '!!! note "Archive"\n    Page de l\'ancien site, gardée pour mémoire. '
                "La théorie à jour est dans [la boîte à outils ITF](https://outils.hosinsul.ca/).\n\n"
            )
        ecrire(md, titre, corps, avant)
    equipe_page(par_slug["notre-equipe"])
    par_slug = {p["slug"]: p for p in articles}
    for slug, md in ARTICLES.items():
        p = par_slug[slug]
        date = p["date"][:10]
        corps = convertir(p["content"]["rendered"], md)
        ecrire(md, titre_de(p), corps, f"*Publié le {date}*\n\n")

    # Fiches de l'équipe (type « team » du thème, absent de l'API REST)
    for slug, (md, nom) in EQUIPE.items():
        r = session.get(f"{SITE}/our-team/{slug}/", timeout=60)
        r.raise_for_status()
        s = BeautifulSoup(r.text, "html.parser")
        bloc = s.select_one(".single-team-wrap")
        role = bloc.select_one(".single-team-designation").get_text(strip=True)
        courriel = bloc.select_one(".single-team-email").get_text(strip=True)
        img = bloc.select_one(".single-team-thumb img")
        photo = telecharger(meilleure_image(img)) if img else None
        bloc.select_one(".center").decompose()
        frag = BeautifulSoup("".join(str(c) for c in bloc.contents), "html.parser")
        bio = pandoc(str(nettoyer(frag, md)))
        entete = ""
        if photo:
            entete += f'![{nom}]({relatif(photo, md)}){{ .portrait align=left width="220" }}\n\n'
        entete += f"**{role}**  \n[{courriel}](mailto:{courriel})\n\n"
        ecrire(md, nom, bio, entete)

    # Images de l'accueil (bannière et diaporama du thème)
    for f in ACCUEIL:
        telecharger(f"{SITE}/wp-content/uploads/{f}")

    json.dump(telecharges, open(RACINE / "scripts" / "medias-importes.json", "w"), indent=1, ensure_ascii=False)


if __name__ == "__main__":
    main()
