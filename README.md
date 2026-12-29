# Le Beau Service

Site statique sur la vaisselle haut de gamme : rayons et guides, plus une sélection éditoriale de pièces premium par style (`contenu/styles.json`, photos dans `statique/img/`), fusionnée depuis LeChoixTable le 29 décembre 2026 (plaids et couvertures retirés, hors sujet table). Prêt pour un flux d'affiliation Awin, non branché pour l'instant : aucun lien affilié, aucune commission. Python 3 seul, aucune dépendance.

## Brancher Awin

1. Dans Awin, demandez à rejoindre les programmes de marchands de vaisselle et attendez leur accord.
2. Ouvrez l'outil **Create-a-Feed**, choisissez ces marchands, le format CSV et la compression gzip.
3. Cochez ces colonnes : `aw_product_id`, `product_name`, `aw_deep_link`, `search_price`, `currency`, `merchant_name`, `brand_name`, `description`, `merchant_image_url`, `aw_image_url`, `in_stock`.
4. Collez l'URL obtenue dans un fichier `awin_url.txt`, ici. Elle contient votre clé : ne la publiez pas.

```
python awin_import.py      # récupère et trie les produits
python build.py            # aperçu
python -m http.server 8000 -d public   # puis ouvrir http://localhost:8000
python build.py --prod     # version publiable
```

`python awin_import.py --demo` remet les produits fictifs.

## Régler la sélection

- `config.json` : prix plancher et mots-clés par rayon, mots et marchands exclus.
- `selection.json` : `"epingles": {"ID_PRODUIT": "Pourquoi on l'aime"}` met en avant, `"exclus": ["ID"]` retire. Les ID sont dans `data/produits.json`.
- `contenu/` : textes des rayons et des guides.

## Mettre en ligne (GitHub Pages)

1. Remplissez `url`, `editeur`, `adresse`, `email` dans `config.json`.
2. Déposez ce dossier dans un dépôt GitHub, y compris `.github`, mais jamais `awin_url.txt`.
3. **Settings → Secrets and variables → Actions** : créez `AWIN_FEED_URL` avec l'URL du flux.
4. **Settings → Pages → Source** : « GitHub Actions ».
5. Domaine personnalisé : **Settings → Pages → Custom domain**, puis DNS chez le registrar.
6. Envoyez `sitemap.xml` dans Google Search Console.

Le site se reconstruit chaque nuit avec les prix du jour. Si le flux échoue, la version en ligne reste en place.
