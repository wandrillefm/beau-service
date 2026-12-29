"""Importe un flux produits Awin (CSV, CSV.GZ ou ZIP) vers data/produits.json.

  python awin_import.py                 URL lue dans AWIN_FEED_URL ou awin_url.txt
  python awin_import.py flux.csv.gz     fichier téléchargé depuis Awin
  python awin_import.py --demo          produits fictifs, pour voir la mise en page
"""
import csv, gzip, io, json, os, re, sys, tempfile, unicodedata, urllib.request, zipfile
from datetime import date
from pathlib import Path
from urllib.parse import urlsplit

ICI = Path(__file__).resolve().parent
REQUISES = ("aw_product_id", "product_name", "aw_deep_link", "search_price", "merchant_name")
MATIERES = [
    ("Bone china", ["bone china", "porcelaine tendre", "porcelaine phosphatique"]),
    ("Porcelaine", ["porcelaine", "porcelain"]),
    ("Grès", ["grès", "stoneware"]),
    ("Faïence", ["faïence", "earthenware"]),
    ("Cristal", ["cristal"]),
    ("Métal argenté", ["métal argenté", "argenté"]),
    ("Inox", ["inox", "acier inoxydable"]),
    ("Verre", ["verre", "verres"]),
    ("Céramique", ["céramique"]),
]


def norm(s):
    s = unicodedata.normalize("NFD", (s or "").lower().replace("’", "'"))
    return " ".join("".join(c for c in s if unicodedata.category(c) != "Mn").split())


def motif(mots):
    return re.compile(r"(?<!\w)(?:" + "|".join(re.escape(norm(m)) for m in sorted(mots, key=len, reverse=True)) + r")(?!\w)")


def prix(s):
    s = re.sub(r"[^\d.,]", "", s or "")
    if "," in s and "." in s:
        s = s.replace(",", "") if s.rfind(".") > s.rfind(",") else s.replace(".", "").replace(",", ".")
    try:
        return round(float(s.replace(",", ".")), 2)
    except ValueError:
        return None


def url_ok(u):
    try:
        p = urlsplit(u or "")
        return p.scheme == "https" and bool(p.netloc)
    except ValueError:
        return False


def telecharger(url):
    if urlsplit(url).scheme != "https":
        sys.exit("L'URL du flux doit commencer par https://")
    f = tempfile.TemporaryFile()
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "feed-import/1.0"}), timeout=120) as r:
            while bloc := r.read(1 << 20):
                f.write(bloc)
    except OSError as e:
        # L'URL contient la clé Awin : ne jamais l'afficher.
        sys.exit(f"Téléchargement du flux impossible ({type(e).__name__} {getattr(e, 'code', '')}).")
    f.seek(0)
    return f


def lire(brut):
    """Détecte gzip / zip / texte et renvoie un DictReader."""
    tete = brut.read(4)
    brut.seek(0)
    if tete[:2] == b"\x1f\x8b":
        brut = gzip.GzipFile(fileobj=brut)
    elif tete == b"PK\x03\x04":
        z = zipfile.ZipFile(brut)
        noms = [n for n in z.namelist() if n.lower().endswith(".csv")]
        if not noms:
            sys.exit("Aucun CSV dans l'archive.")
        brut = z.open(noms[0])
    texte = io.TextIOWrapper(brut, encoding="utf-8-sig", errors="replace", newline="")
    entete = texte.readline()
    sep = max(",;|\t", key=entete.count)
    csv.field_size_limit(10_000_000)
    return csv.DictReader(texte, fieldnames=next(csv.reader([entete], delimiter=sep)), delimiter=sep)


def importer(lecteur, cfg, selection, demo=False):
    manque = [c for c in REQUISES if c not in lecteur.fieldnames]
    if manque:
        sys.exit("Colonnes absentes du flux : " + ", ".join(manque) + ". Cochez-les dans Create-a-Feed.")
    regles = cfg["import"]
    cats = [(slug, motif(c["mots"]), c["prix_min"]) for slug, c in cfg["categories"].items()]
    mats = [(nom, motif(m)) for nom, m in MATIERES]
    exclus_mots = motif(regles["mots_exclus"]) if regles["mots_exclus"] else None
    exclus = {str(x) for x in selection["exclus"]}
    marchands_exclus = {norm(m) for m in regles["marchands_exclus"]}
    retenus, vus, lus = {slug: [] for slug, _, _ in cats}, set(), 0
    for l in lecteur:
        lus += 1
        pid, nom = (l.get("aw_product_id") or "").strip(), " ".join((l.get("product_name") or "").split())
        marchand, p = (l.get("merchant_name") or "").strip(), prix(l.get("search_price"))
        if not (pid and nom and marchand and p) or pid in exclus or norm(marchand) in marchands_exclus:
            continue
        if (l.get("currency") or "EUR").strip().upper() not in regles["devises"]:
            continue
        if (l.get("in_stock") or "").strip().lower() in ("0", "no", "false", "non"):
            continue
        if not url_ok(l.get("aw_deep_link")):
            continue
        n = norm(nom)
        if exclus_mots and exclus_mots.search(n):
            continue
        # Le nom d'abord ; l'emplacement le plus à gauche décide (« Tasse et assiette » = tasse).
        trouves = [(m.start(), i) for i, (_, r, _) in enumerate(cats) if (m := r.search(n))]
        if not trouves:
            continue
        slug, _, mini = cats[min(trouves)[1]]
        epingle = pid in selection["epingles"]
        cle = (norm(marchand), n)
        if (p < mini and not epingle) or cle in vus:
            continue
        vus.add(cle)
        texte = n + " " + norm(l.get("description") or "")[:600]
        matiere = next((m for m, r in mats if m != "Verre" and r.search(n)), None) or next((m for m, r in mats if r.search(texte)), "")
        image = next((l[c].strip() for c in ("merchant_image_url", "aw_image_url", "large_image") if url_ok((l.get(c) or "").strip())), "")
        if not image and not demo:
            continue
        retenus[slug].append({
            "id": pid, "nom": nom[:140], "marque": (l.get("brand_name") or "").strip()[:60], "marchand": marchand,
            "prix": p, "matiere": matiere, "image": image, "lien": l["aw_deep_link"].strip(),
            "note": selection["epingles"].get(pid, ""), "epingle": epingle,
        })
    produits = {}
    for slug, liste in retenus.items():
        # Épinglés d'abord, puis alternance entre marchands pour ne pas donner toute la page à un seul.
        files = {}
        for x in sorted(liste, key=lambda x: (not x["epingle"], -x["prix"])):
            files.setdefault(x["marchand"], []).append(x)
        choix = [x for x in liste if x["epingle"]]
        files = [[x for x in f if not x["epingle"]][: regles["max_par_marchand"]] for f in files.values()]
        for rang in range(max(map(len, files), default=0)):
            choix += [f[rang] for f in files if rang < len(f)]
        produits[slug] = choix[: regles["max_par_categorie"]]
    return lus, produits


def main():
    args = sys.argv[1:]
    demo = "--demo" in args
    cfg = json.loads((ICI / "config.json").read_text("utf-8"))
    selection = json.loads((ICI / "selection.json").read_text("utf-8"))
    if demo:
        brut = open(ICI / "demo" / "flux-demo.csv", "rb")
    elif args:
        brut = open(args[0], "rb")
    else:
        secret = ICI / "awin_url.txt"
        url = os.environ.get("AWIN_FEED_URL", "").strip() or (secret.read_text("utf-8-sig").strip() if secret.exists() else "")
        if not url:
            sys.exit("Aucun flux : collez l'URL Create-a-Feed dans awin_url.txt, ou passez un fichier CSV en argument.")
        brut = telecharger(url)
    with brut:
        lus, produits = importer(lire(brut), cfg, selection, demo)
    total = sum(map(len, produits.values()))
    print(f"{lus} lignes lues, {total} produits retenus")
    for slug, l in produits.items():
        print(f"  {slug:20} {len(l)}")
    if not total:
        sys.exit("Aucun produit retenu : l'ancien fichier est conservé. Vérifiez le flux et les prix_min de config.json.")
    (ICI / "data").mkdir(exist_ok=True)
    (ICI / "data" / "produits.json").write_text(
        json.dumps({"demo": demo, "date": date.today().isoformat(), "produits": produits}, ensure_ascii=False, indent=1), "utf-8")


if __name__ == "__main__":
    main()
