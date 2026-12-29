"""Construit le site dans public/.

  python build.py          aperçu local (noindex)
  python build.py --prod   version publiable : refuse si une information manque
"""
import json, math, re, shutil, sys
from datetime import date
from html import escape
from pathlib import Path
from urllib.parse import urlencode

ICI = Path(__file__).resolve().parent
SORTIE = ICI / "public"
PROD = "--prod" in sys.argv
CFG = json.loads((ICI / "config.json").read_text("utf-8"))
NOM, URL = CFG["nom"], CFG["url"].rstrip("/")
f = ICI / "data" / "produits.json"
DATA = json.loads(f.read_text("utf-8")) if f.exists() else {"demo": False, "date": "", "produits": {}}
MOIS = "janvier février mars avril mai juin juillet août septembre octobre novembre décembre".split()
C, J, B = "#8a6d4b", "#e8e2d8", "#fff"


def fr(iso):
    d = date.fromisoformat(iso)
    return f"{'1er' if d.day == 1 else d.day} {MOIS[d.month - 1]} {d.year}"


def charger(nom):
    """Fichier de contenu : blocs « @@ slug », lignes « clé: valeur », ligne vide, puis HTML."""
    res = {}
    for bloc in re.split(r"^@@ ", (ICI / "contenu" / nom).read_text("utf-8"), flags=re.M)[1:]:
        tete, corps = bloc.split("\n\n", 1)
        slug, *lignes = tete.splitlines()
        res[slug.strip()] = {**dict(l.split(": ", 1) for l in lignes), "corps": corps.strip()}
    return res


CATS, GUIDES = charger("categories.html"), charger("guides.html")
_fstyles = ICI / "contenu" / "styles.json"
STYLES = json.loads(_fstyles.read_text("utf-8")) if _fstyles.exists() else []


# --- Dessins ---------------------------------------------------------------
def assiette(x, y, r, motif=0, fond=B):
    s = f'<circle cx="{x}" cy="{y}" r="{r}" fill="{fond}"/><circle cx="{x}" cy="{y}" r="{r*.95:.1f}" fill="none" stroke="{C}" stroke-width="{r*.025:.1f}"/>'
    s += f'<circle cx="{x}" cy="{y}" r="{r*.64:.1f}" fill="none" stroke="{C}" stroke-width="{r*.014:.1f}"/>'
    n = 24
    for i in range(n if motif else 0):
        a = 2 * math.pi * i / n
        px, py = x + r * .8 * math.cos(a), y + r * .8 * math.sin(a)
        if motif == 1:
            s += f'<ellipse cx="{px:.1f}" cy="{py:.1f}" rx="{r*.085:.1f}" ry="{r*.036:.1f}" fill="{C}" transform="rotate({math.degrees(a)+(35 if i%2 else -35):.0f} {px:.1f} {py:.1f})"/>'
        else:
            s += f'<circle cx="{px:.1f}" cy="{py:.1f}" r="{r*(.05 if i%2 else .025):.1f}" fill="{C}"/>'
    return s


def couvert(x, y, h, genre):
    e = h / 200
    formes = {
        "fourchette": '<path d="M-9 0v48q0 14 6 18L-4 196q4 8 8 0L3 66q6-4 6-18V0H6v42H2V0h-4v42h-4V0z"/>',
        "couteau": '<path d="M-4 0q12 10 12 62v44H3l2 88q-4 8-9 0z"/>',
        "cuillere": '<path d="M0 0c15 0 15 52 3 62l2 134q-5 8-10 0l2-134C-15 52-15 0 0 0z"/>',
    }
    return f'<g transform="translate({x} {y}) scale({e:.2f})" fill="{C}">{formes[genre]}</g>'


def svg(vb, corps):
    return f'<svg viewBox="{vb}" aria-hidden="true">{corps}</svg>'


verre = f'<path d="M30 12h40q5 38-17 43v30h16v5H31v-5h16V55Q25 50 30 12z" fill="{B}" stroke="{C}" stroke-width="3"/><path d="M31 30h38q-1 20-19 21-18-1-19-21z" fill="{J}"/>'
tasse = f'<circle cx="50" cy="50" r="44" fill="{B}" stroke="{C}" stroke-width="3"/><path d="M68 44h20v12H68z" fill="{C}"/><circle cx="50" cy="50" r="25" fill="{B}" stroke="{C}" stroke-width="3"/><circle cx="50" cy="50" r="19" fill="{J}"/>'
plat = f'<ellipse cx="50" cy="50" rx="47" ry="32" fill="{B}" stroke="{C}" stroke-width="3"/><ellipse cx="50" cy="50" rx="32" ry="19" fill="{J}" stroke="{C}" stroke-width="2"/>'
ICONES = {
    "assiettes": svg("0 0 100 100", assiette(50, 50, 48, 1)),
    "services-de-table": svg("0 0 100 100", assiette(50, 50, 48, 2) + assiette(50, 50, 29, 0, J)),
    "verres": svg("0 0 100 100", verre), "tasses": svg("0 0 100 100", tasse), "plats-de-service": svg("0 0 100 100", plat),
    "couverts": svg("0 0 100 100", couvert(26, 6, 88, "fourchette") + couvert(50, 6, 88, "couteau") + couvert(74, 6, 88, "cuillere")),
}
HERO = svg("0 0 640 560", assiette(330, 285, 205, 1) + assiette(330, 285, 122, 2, "#eef2f6")
           + couvert(82, 130, 310, "fourchette") + couvert(572, 130, 310, "couteau")
           + assiette(82, 60, 54, 0) + f'<circle cx="560" cy="60" r="50" fill="{B}" opacity=".55"/><circle cx="560" cy="60" r="50" fill="none" stroke="{C}" stroke-width="3"/><circle cx="560" cy="60" r="33" fill="none" stroke="{C}" stroke-width="2"/>')
FAVICON = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100"><circle cx="50" cy="50" r="48" fill="#1c1a17"/><circle cx="50" cy="50" r="34" fill="none" stroke="#fff" stroke-width="3"/><circle cx="50" cy="50" r="20" fill="none" stroke="#b49b78" stroke-width="2"/></svg>'


# --- Gabarits --------------------------------------------------------------
PAGES = []


def page(chemin, titre, desc, corps, fil=(), ld=None, index=True, image="img/bandeau-antique.jpg"):
    prefixe = "../" * chemin.count("/") or "./"
    canon = f"{URL}/{chemin}" if URL else ""
    index = index and PROD
    menu = "".join(f'<a href="/{s}/"{" aria-current=page" if chemin == s + "/" else ""}>{escape(c["nom"])}</a>' for s, c in CATS.items())
    menu += f'<a href="/styles/"{" aria-current=page" if chemin.startswith("styles/") else ""}>Par style</a>'
    menu += f'<a href="/guides/"{" aria-current=page" if chemin == "guides/" else ""}>Guides</a>'
    miettes = ""
    blocs = [ld] if ld else []
    if fil:
        etapes = [("Accueil", "")] + list(fil)
        miettes = '<nav class="large" aria-label="Fil d\'Ariane"><p class="fil">' + " › ".join(f'<a href="/{u}">{escape(n)}</a>' for n, u in etapes) + f" › {escape(titre_court(titre))}</p></nav>"
        if URL:
            tous = etapes + [(titre_court(titre), chemin)]
            blocs.append({"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
                {"@type": "ListItem", "position": i, "name": n, "item": f"{URL}/{u}"} for i, (n, u) in enumerate(tous, 1)]})
    ldjson = "".join('<script type="application/ld+json">' + json.dumps(b, ensure_ascii=False).replace("<", "\\u003c") + "</script>" for b in blocs)
    t = escape(titre if NOM in titre else f"{titre} | {NOM}")
    html = f"""<!DOCTYPE html>
<html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{t}</title><meta name="description" content="{escape(desc)}">
{'' if index else '<meta name="robots" content="noindex">'}{f'<link rel="canonical" href="{escape(canon)}"><meta property="og:url" content="{escape(canon)}">' if canon else ''}
{f'<meta property="og:image" content="{URL}/{image}"><meta name="twitter:card" content="summary_large_image"><meta name="twitter:image" content="{URL}/{image}">' if URL and image else ''}
<meta property="og:type" content="website"><meta property="og:locale" content="fr_FR"><meta property="og:site_name" content="{escape(NOM)}"><meta property="og:title" content="{t}"><meta property="og:description" content="{escape(desc)}">
<link rel="icon" href="/favicon.svg" type="image/svg+xml"><link rel="stylesheet" href="/style.css?v=20261229">{ldjson}</head><body>
<a class="saut" href="#contenu">Aller au contenu</a>
{'<div class="demo">Aperçu : les produits affichés sont fictifs, en attendant votre flux Awin.</div>' if DATA["demo"] else ''}
<header class="site"><div class="large"><a class="logo" href="/">Le <em>Beau</em> Service</a><nav class="menu" aria-label="Navigation principale">{menu}</nav></div></header>
{miettes}<main id="contenu">{corps}</main>
<footer class="site"><div class="large"><p class="logo-pied">Le <em>Beau</em> Service</p><ul><li><a href="/styles/">Par style</a></li><li><a href="/methode/">Notre méthode</a></li><li><a href="/affiliation/">Affiliation</a></li><li><a href="/mentions-legales/">Mentions légales</a></li><li><a href="/confidentialite/">Confidentialité</a></li></ul>
<p>Le site ne contient pour le moment aucun lien affilié et ne touche aucune commission.</p><p>© {date.today().year} {escape(NOM)}</p></div></footer>
<script src="/main.js" defer></script></body></html>"""
    if chemin == "404.html":
        prefixe = (URL + "/") if URL else "./"
    # Liens relatifs : le site marche aussi sur pseudo.github.io/depot/
    html = re.sub(r'(href|src)="/(?!/)', lambda m: f'{m[1]}="{prefixe}', html)
    cible = SORTIE / (chemin if chemin.endswith(".html") else chemin + "index.html")
    cible.parent.mkdir(parents=True, exist_ok=True)
    cible.write_text(html, "utf-8")
    if index:
        PAGES.append(canon)


def titre_court(t):
    return t.split(" : ")[0]


def carte(p, slug):
    lien = p["lien"] if DATA["demo"] else p["lien"] + ("&" if "?" in p["lien"] else "?") + urlencode({"clickref": slug})
    img = f'<img src="{escape(p["image"])}" alt="{escape(p["nom"])}" loading="lazy" width="400" height="400" referrerpolicy="no-referrer-when-downgrade">' if p["image"] else ICONES[p["cat"]]
    prix = f'{p["prix"]:,.2f}'.replace(",", "\u202f").replace(".", ",")
    infos = " · ".join(escape(x) for x in (p["marque"], p["matiere"]) if x)
    return (f'<li class="produit" data-prix="{p["prix"]}" data-matiere="{escape(p["matiere"])}"><div class="photo">{img}</div><h3>{escape(p["nom"])}</h3><p>{infos}</p>'
            f'<p class="prix">{prix}\u00a0€</p>{f"""<p class="note">{escape(p["note"])}</p>""" if p["note"] else ""}'
            f'<a href="{escape(lien)}" rel="sponsored nofollow noopener" target="_blank">Voir chez {escape(p["marchand"])}</a></li>')


def produits(cat):
    return [{**p, "cat": cat} for p in DATA["produits"].get(cat, [])]


def mention():
    return f'<p class="mention">Liens affiliés. Prix relevés le {fr(DATA["date"])}, hors livraison : ils ont pu changer, celui du marchand fait foi.</p>'


def grille(liste, ref, outils=False):
    o = ""
    mats = sorted({p["matiere"] for p in liste if p["matiere"]})
    if outils and len(liste) > 3:
        o = ('<div class="outils" hidden><label>Matière<select name="matiere"><option value="">Toutes</option>' + "".join(f"<option>{escape(m)}</option>" for m in mats)
             + '</select></label><label>Trier<select name="tri"><option value="">Notre ordre</option><option value="asc">Prix croissant</option><option value="desc">Prix décroissant</option></select></label></div>')
    return mention() + o + '<ul class="produits">' + "".join(carte(p, ref) for p in liste) + "</ul>"


def liste_guides(slugs):
    return '<ul class="liste-guides">' + "".join(f'<li><a href="/guides/{s}/"><strong>{escape(GUIDES[s]["nom"])}</strong><span>{escape(GUIDES[s]["intro"])}</span></a></li>' for s in slugs) + "</ul>"


def carte_style(p):
    traits = "".join(f"<li>{escape(x)}</li>" for x in p["traits"])
    return (f'<li class="piece-style"><div class="photo-style"><img src="/{escape(p["image"])}" alt="{escape(p["alt"])}" loading="lazy"></div>'
            f'<p class="marque-style">{escape(p["marque"])}</p><h3>{escape(p["nom"])}</h3><p>{escape(p["desc"])}</p>'
            f'<ul class="traits-style">{traits}</ul><p class="fit-style">{escape(p["fit"])}</p>'
            f'<p class="prix-style">{escape(p["prix"])}</p>'
            f'<a class="bouton-petit" href="{escape(p["lien"])}" rel="nofollow noopener" target="_blank">Voir chez {escape(p["marchand"])}</a></li>')


def liste_styles():
    return '<ul class="styles-grille">' + "".join(
        f'<li><a href="/styles/{st["slug"]}/"><span class="style-vignette"><img src="/{escape(st["bandeau"])}" alt="" loading="lazy"></span>'
        f'<strong>{escape(st["nom"])}</strong><span>{escape(st["accroche"])}</span></a></li>' for st in STYLES) + "</ul>"


def simple(chemin, titre, desc, corps):
    page(chemin, titre, desc, f'<div class="large"><div class="chapo"><h1>{escape(titre)}</h1></div><div class="prose">{corps}</div></div><section class="bloc"></section>', fil=[("", "")][:0])


def champ(cle, libelle):
    return escape(CFG[cle]) if CFG[cle] else f'<span class="afaire">à compléter : {libelle}</span>'


def verifier():
    m = [k for k in ("url", "editeur", "email") if not CFG[k]]
    pb = [f"config.json : « {k} » est vide" for k in m]
    if URL and not URL.startswith("https://"):
        pb.append("config.json : « url » doit commencer par https://")
    if DATA["demo"]:
        pb.append("les produits sont ceux de la démo : lancez awin_import.py avec votre flux")
    elif not any(DATA["produits"].values()):
        print("Note : aucun produit importé, les rayons n'auront que leur texte.")
    if PROD and pb:
        sys.exit("Publication refusée :\n- " + "\n- ".join(pb))


def main():
    verifier()
    if SORTIE.exists():
        shutil.rmtree(SORTIE)
    shutil.copytree(ICI / "statique", SORTIE)
    (SORTIE / "favicon.svg").write_text(FAVICON, "utf-8")
    (SORTIE / ".nojekyll").write_text("", "utf-8")

    vedettes = [p for cat in CATS for p in produits(cat)[:2]][:8]
    rayons = "".join(f'<li><a href="/{s}/"><span>{escape(c["nom"])}</span><span class="fleche" aria-hidden="true">→</span></a></li>' for s, c in CATS.items())
    page("", f"{NOM} : belle vaisselle et arts de la table", "Assiettes, services, verres et couverts haut de gamme : une sélection de marchands en ligne et des guides clairs pour bien choisir sa vaisselle.",
         f'<section class="hero"><div class="large"><div class="hero-texte"><h1>De la belle vaisselle, pour tous les jours</h1><p>Assiettes, verres et couverts choisis pour durer, avec des guides pour acheter juste.</p><p class="hero-liens"><a class="bouton" href="/styles/">Découvrir par style</a><a class="lien-sobre" href="/assiettes/">Voir les assiettes</a></p></div><figure class="hero-photo"><img src="/img/bandeau-antique.jpg" alt="Table dressée avec des assiettes à motifs floraux, des couverts à manche en bambou et des verres" width="1600" height="1069"></figure></div></section>'
         f'<section class="bloc"><div class="large"><div class="tete"><h2>Que cherchez-vous ?</h2></div><ul class="rayons">{rayons}</ul></div></section>'
         + (f'<section class="bloc froid"><div class="large"><div class="tete"><h2>Dans la sélection</h2></div>{grille(vedettes, "accueil")}</div></section>' if vedettes else "")
         + (f'<section class="bloc"><div class="large"><div class="tete"><h2>Par style</h2><a href="/styles/">Tous les styles</a></div>{liste_styles()}</div></section>' if STYLES else "")
         + f'<section class="bloc froid"><div class="large"><div class="tete"><h2>Bien choisir, bien entretenir</h2><a href="/guides/">Tous les guides</a></div>{liste_guides(GUIDES)}</div></section>',
         ld={"@context": "https://schema.org", "@type": "WebSite", "name": NOM, "url": URL + "/", "inLanguage": "fr"} if URL else None)

    for s, c in CATS.items():
        l = produits(s)
        lies = [g for g in GUIDES if GUIDES[g]["cat"] == s] or ["porcelaine-gres-faience", "entretenir-belle-vaisselle"]
        page(f"{s}/", c["titre"], c["desc"], f'<div class="large chapo"><h1>{escape(c["nom"])}</h1><p>{escape(c["intro"])}</p></div>'
             + (f'<section class="bloc froid"><div class="large"><div class="tete"><h2>La sélection</h2></div>{grille(l, s, True)}</div></section>' if l else "")
             + f'<section class="bloc"><div class="large"><div class="prose">{c["corps"]}</div></div></section><section class="bloc froid"><div class="large"><div class="tete"><h2>À lire aussi</h2></div>{liste_guides(lies)}</div></section>',
             fil=[], ld=None)

    if STYLES:
        page("styles/", "Belle vaisselle par style", "Antique, art déco, moderne, scandinave, wabi-sabi ou fonctionnel : des pièces de table premium choisies par style, à égalité, sans classement.",
             f'<div class="large chapo"><h1>Par style</h1><p>Des pièces de table choisies une à une, organisées par style et présentées à égalité, sans classement.</p></div>'
             f'<section class="large" style="padding-bottom:4rem">{liste_styles()}</section>', fil=[])
        for st in STYLES:
            n = len(st["pieces"])
            ld = {"@context": "https://schema.org", "@type": "ItemList", "name": st["nom"],
                  "itemListElement": [{"@type": "ListItem", "position": i, "name": p["nom"]} for i, p in enumerate(st["pieces"], 1)]} if URL else None
            page(f'styles/{st["slug"]}/', st["nom"],
                 f'{st["accroche"]} {n} pièces premium à égalité, prix indicatifs.',
                 f'<div class="large chapo style-chapo"><h1>{escape(st["nom"])}</h1><p>{escape(st["accroche"])}</p></div>'
                 f'<div class="large"><figure class="style-bandeau"><img src="/{escape(st["bandeau"])}" alt=""></figure>'
                 f'<p class="intro-style">{escape(st["intro"])}</p>'
                 f'<p class="mention">Prix indicatifs, hors livraison : ils ont pu changer, celui du marchand fait foi. Aucun lien affilié : les boutons mènent aux pages des marchands, sans commission.</p>'
                 f'<ul class="pieces-style">{"".join(carte_style(p) for p in st["pieces"])}</ul></div>'
                 f'<section class="bloc froid"><div class="large"><div class="tete"><h2>Autres styles</h2><a href="/styles/">Tous les styles</a></div>{liste_styles()}</div></section>',
                 fil=[("Par style", "styles/")], ld=ld, image=st["bandeau"])

    page("guides/", "Guides de la belle vaisselle", "Matières, tailles, nombre de pièces, dressage et entretien : nos guides pour choisir et garder une belle vaisselle.",
         f'<div class="large chapo"><h1>Guides</h1><p>Les réponses utiles avant d\'acheter, et les bons gestes après.</p></div><section class="large" style="padding-bottom:4rem">{liste_guides(GUIDES)}</section>')
    for s, g in GUIDES.items():
        l = produits(g["cat"])[:4]
        ld = {"@context": "https://schema.org", "@type": "Article", "headline": g["titre"], "description": g["desc"], "inLanguage": "fr",
              "mainEntityOfPage": f"{URL}/guides/{s}/", "publisher": {"@type": "Organization", "name": NOM}, "author": {"@type": "Person", "name": CFG["editeur"]}} if URL and CFG["editeur"] else None
        page(f"guides/{s}/", g["titre"], g["desc"], f'<article class="large"><div class="chapo"><h1>{escape(g["titre"])}</h1><p>{escape(g["intro"])}</p></div><div class="prose">{g["corps"]}</div></article>'
             f'<section class="bloc"></section><section class="bloc froid"><div class="large"><div class="tete"><h2>{escape(CATS[g["cat"]]["nom"])}</h2><a href="/{g["cat"]}/">Voir tout le rayon</a></div>'
             + (grille(l, "guide-" + s) if l else f'<p>{escape(CATS[g["cat"]]["intro"])}</p>') + "</div></section>", fil=[("Guides", "guides/")], ld=ld)

    marchands = sorted({p["marchand"] for l in DATA["produits"].values() for p in l})
    simple("methode/", "Notre méthode", f"Comment {NOM} choisit les produits présentés et ce que le site ne fait pas.",
           "<h2>Comment les produits arrivent ici</h2><p>Les pièces présentées par style sont choisies une à une, à égalité et sans classement. La sélection par rayon est en préparation : à terme, elle partira des catalogues de marchands partenaires, avec un premier tri qui écartera les articles jetables, hors sujet, en rupture ou sous un prix plancher fixé par rayon, puis des retraits ou mises en avant à la main.</p>"
           "<h2>L'ordre d'affichage</h2><p>Quand la sélection sera en ligne, les articles mis en avant passeront en premier et les autres alterneront entre marchands. Aucune commission n'interviendra dans ce classement.</p>"
           "<h2>Ce que nous ne faisons pas</h2><p>Nous n'avons pas testé les articles présentés et nous ne leur donnons pas de note. Matières et prix viennent des informations des marchands : vérifiez-les sur leur fiche avant d'acheter. Seuls nos marchands partenaires sont représentés, pas tout le marché.</p>")
    simple("affiliation/", "Affiliation", f"La transparence de {NOM} sur les liens affiliés.",
           "<p>Le site ne contient pour le moment aucun lien affilié et ne touche aucune commission : les boutons « Voir chez… » des pages par style sont des liens ordinaires vers les marchands. Si des liens affiliés sont ajoutés plus tard, cette page et le pied de page seront mis à jour avant leur mise en ligne, et les liens seront signalés comme tels.</p><p>La vente, la livraison et le service après-vente relèvent uniquement du marchand.</p>"
           + ("<h2>Marchands présents</h2><ul>" + "".join(f"<li>{escape(m)}</li>" for m in marchands) + "</ul>" if marchands else ""))
    simple("mentions-legales/", "Mentions légales", f"Éditeur, hébergement et responsabilité du site {NOM}.",
           f'<h2>Éditeur</h2><p>{champ("editeur", "nom ou raison sociale")}, éditeur particulier<br>{"SIRET : " + escape(CFG["siret"]) + "<br>" if CFG["siret"] else ""}Contact : {champ("email", "adresse e-mail")}</p><p>Directeur de la publication : {champ("editeur", "nom")}</p>'
           f'<h2>Hébergement</h2><p>{escape(CFG["hebergeur"])}</p><h2>Propriété intellectuelle</h2><p>Les textes et dessins du site sont protégés. Les marques, noms et photos de produits appartiennent à leurs propriétaires.</p>'
           "<h2>Responsabilité</h2><p>Les informations sont données à titre indicatif. Prix, disponibilité et caractéristiques sont à vérifier chez le marchand.</p>")
    simple("confidentialite/", "Confidentialité", f"Données et cookies : ce que fait et ne fait pas {NOM}.",
           "<h2>Sur ce site</h2><p>Nous ne déposons aucun cookie et n'utilisons aucun outil de mesure d'audience. L'hébergeur peut conserver des journaux techniques, dont l'adresse IP, pour la sécurité du service.</p>"
           "<h2>Images des marchands</h2><p>Si des photos de produits fournies par des marchands sont ajoutées plus tard, elles pourront être chargées depuis leurs serveurs, qui recevront alors votre adresse IP et des informations techniques sur votre navigateur.</p>"
           f'<h2>Liens vers les marchands</h2><p>Les boutons « Voir chez… » sont des liens ordinaires, sans affiliation ni commission. Si des liens affiliés sont ajoutés plus tard, cette page décrira les cookies ou identifiants utilisés pour attribuer les ventes avant leur mise en ligne.</p><h2>Vos droits</h2><p>Vous pouvez demander l\'accès à vos données ou leur suppression à {champ("email", "adresse e-mail")}, et saisir la <a href="https://www.cnil.fr/">CNIL</a>.</p>')
    page("404.html", "Page introuvable", "Cette page n'existe pas.", '<div class="large chapo"><h1>Page introuvable</h1><p>Elle a peut-être été déplacée. <a href="/">Revenir à l\'accueil</a></p></div>', index=False)

    if PROD:
        (SORTIE / "sitemap.xml").write_text('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + "".join(f"<url><loc>{escape(u)}</loc></url>\n" for u in PAGES) + "</urlset>\n", "utf-8")
        (SORTIE / "robots.txt").write_text(f"User-agent: *\nAllow: /\n\nSitemap: {URL}/sitemap.xml\n", "utf-8")

    # Contrôle des liens internes
    casses = 0
    for h in SORTIE.rglob("*.html"):
        if h.name == "404.html":
            continue
        for u in re.findall(r'(?:href|src)="([^"#]+)"', h.read_text("utf-8")):
            if re.match(r"[a-z]+:", u):
                continue
            cible = h.parent / u.split("?")[0]
            if not (cible / "index.html" if cible.is_dir() else cible).exists():
                casses += 1
                print(f"Lien cassé : {h.relative_to(SORTIE)} -> {u}")
    if casses:
        sys.exit(1)
    print(f"OK : {len(list(SORTIE.rglob('*.html')))} pages dans {SORTIE}" + ("" if PROD else " (aperçu, noindex)"))


main()
