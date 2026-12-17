# swaks.org — spec

Portfolio de Matthieu Izac (swaks). Site **100 % statique** : on dépose les fichiers sur le serveur, aucun back-end. Un petit script Python (`_build/build.py`, sans dépendance) génère en local les pages françaises, les pages projets et le sitemap.

## Principes

- Minimaliste, lisible, soigné. Pas de surcharge.
- Aucune dépendance à installer ; Python 3 seulement pour le build local.
- Services externes uniquement côté navigateur : Formspree (formulaire), Umami (stats limitées au domaine `swaks.org` par `data-domains`, les prévisualisations locales ne comptent pas ; clics mesurés par `data-umami-event` : `copy-email`, `github` / `visit` avec le projet, `download` avec le projet (fichiers seulement : les liens vers la page `/kleaner/` sont des `visit`) et, pour Kleaner, `variant` (setup / portable) et `version`, `social-*` ; formulaires mesurés après la réponse de Formspree : `contact-sent` / `contact-error`, `kleaner-feedback-sent` / `kleaner-feedback-error` ; `404` avec `path` et `from` sur la page d'erreur), API GitHub (stats des projets). Les polices sont hébergées localement (`fonts/`).
- Chemins absolus (`/fonts/…`, `/img/…`) : le site doit être servi à la racine du domaine.

## Fichiers

| Fichier | Rôle |
|---|---|
| `index.html` | Accueil anglais **et source** de l'accueil (5 sections plein écran). Contient le dictionnaire FR/EN (`<script id="i18n">`) |
| `fr/index.html` | Accueil français — **généré**, ne pas modifier à la main |
| `projects/*.html`, `fr/projects/*.html` | Pages projets EN / FR — **générées** depuis `_build/projects.json` |
| `about.html`, `fr/about.html` | Page « À propos » (parcours, formation, méthode, CV à venir) — **générée** depuis `_build/about.json` |
| `assets/site.css`, `assets/site.js` | Commun à toutes les pages : palette, polices, thème, langue, curseur, palette de commandes, copie d'email, stats GitHub |
| `assets/project.css` | Style des pages projets |
| `_build/` | `build.py`, `projects.json` (contenu des pages projets), `docs/` (documentation de Kleaner : `index.json` + un fichier par page), `guides.json` (guides Windows `/guides/<slug>.html`, liés depuis la page Kleaner), `head.html` (script d'en-tête commun), `og.html` (modèle des images d'aperçu). Bloqué en ligne par `.htaccess` |
| `404.html`, `mentions-legales.html` | Page d'erreur, mentions légales (FR/EN dans la même page) |
| `kleaner/docs/*.html`, `fr/kleaner/docs/*.html` | Documentation de Kleaner (guide utilisateur + référence technique) — **générée** depuis `_build/docs/` |
| `kleaner/privacy/index.html` | Politique de confidentialité de l'appli Kleaner (FR/EN dans la même page), adresse donnée au Microsoft Store |
| `.htaccess` | Config Apache (OVH) : 404, redirection vers `https://swaks.org` (sans www), compression, cache, en-têtes de sécurité, blocage de `_build/` |
| `favicon.svg`, `icons/`, `site.webmanifest` | Icônes (navigateur, iPhone, Android) |
| `og-image.png`, `img/og/*.png` | Images d'aperçu des liens partagés (1200×630) — générées |
| `img/`, `img/projects/` | Captures des projets (WebP 1280×800, 16:10), chacune avec sa version `<nom>-640.webp` (640×400) que le build propose au navigateur (`srcset`) |
| `fonts/` | Outfit (variable) et Roboto Condensed 900, sous-ensemble latin, woff2 |
| `robots.txt`, `sitemap.xml` | Référencement (`sitemap.xml` généré, avec les alternatives hreflang) |
| `llms.txt`, `kleaner/llms.txt` | Pour les assistants IA : présentation du site, et copie de `llms.txt` du dépôt Kleaner (généré là-bas, à recopier après modification) |

## Build

```
python _build/build.py          # fr/index.html, pages projets, sitemap.xml
python _build/build.py --og     # + images d'aperçu (Chrome ou Edge requis)
```

À relancer après toute modification de `index.html`, de `_build/projects.json`, de `_build/head.html`, d'un fichier de `assets/` ou d'un script écrit dans une page, puis committer le résultat. Le build ajoute aussi `?v=<empreinte>` aux fichiers `/assets/*.css|js` de toutes les pages (gardés 1 an en cache) et recalcule dans `.htaccess` l'empreinte sha256 de chaque script écrit dans une page (CSP sans `'unsafe-inline'` pour les scripts). La GitHub Action échoue si le résultat n'a pas été committé.

## Langues

- Deux versions par page : anglaise (`/…`) et française (`/fr/…`), liées par `hreflang` ; chacune a sa propre URL canonique, donc Google indexe les deux.
- Script d'en-tête commun (`_build/head.html`) : au chargement, redirige vers la bonne version — choix mémorisé (`localStorage: swaks-lang`), sinon français si le navigateur est en français, sinon anglais. Les robots ne sont pas redirigés.
- Bouton `FR` / `EN` en haut à droite : va vers l'autre version et mémorise le choix.
- Accueil : le HTML source est en anglais ; les textes traduisibles portent `data-i18n="clé"` (contenu) ou `data-i18n-attr="attribut:clé;…"`, les liens internes `data-localize="href"`. Le build applique les valeurs `fr` du dictionnaire pour produire `fr/index.html`.
- `window.t('clé')` (défini dans l'en-tête) donne les textes utilisés par le JavaScript (formulaire, jeu, palette…).

## Design

- Palette « Parchment Mist » : crème `#F1EEE7`, parchemin `#EDE5D0`, taupe `#C7C0A8`, accent mauve `#C88ABB`, texte `#3a3530`. Pour du texte, utiliser `--taupe-text` et `--mauve-text` (contraste ≥ 4.5:1) ; `--taupe` et `--mauve` restent pour le décor, les titres et les survols. Mode sombre : suit le système, bouton soleil/lune, choix mémorisé (`localStorage: swaks-theme`).
- Polices : Roboto Condensed 900 (titres), Outfit (texte).
- Tout le mouvement est désactivé si `prefers-reduced-motion`.
- Effets de l'accueil : vague de courbes au changement de section (`#sweep`), barre de progression (`#progress`), « décodage » de SWAKS au survol, numéros de section en filigrane (`data-num`).
- Effets communs (`site.js`) : thème qui s'étend en cercle (View Transitions API), relief 3D des captures (`data-tilt`).
- Curseur : point mauve natif (`assets/cursor.svg`, souris uniquement), anneau (`assets/cursor-hover.svg`) sur ce qui est cliquable, barre mauve (`assets/cursor-text.svg`) dans les champs. Jamais le curseur du système : écrire `cursor: var(--pointer)`, `var(--default)` ou `var(--text-cursor)`. Défini dans `site.css` (repris en dur dans `404.html` et `mentions-legales.html`).

## Navigation

- Accueil en sections plein écran : molette, flèches, PageUp/PageDown, Home/End, touches 1–5, swipe, points latéraux (à droite sur mobile). URL synchronisée (`#presentation`, `#competences`, `#projets`, `#contact`). Une section trop haute défile d'abord, puis passe à la suivante. Tab amène la section de l'élément focalisé.
- **Palette de commandes** : `Ctrl+K` / `⌘K` ou l'icône loupe. Aller à une section, ouvrir un projet, copier l'email, changer de thème ou de langue, liens.

## Contenu

- **Accueil** : SWAKS + accroche « Developer · Tools · Nantes ».
- **Présentation** : texte, frise de parcours (Master EISI à l'EPSI en alternance chez DGSYS → 2028, Bachelor, BTS SIO, bac 2022), langues, centres d'intérêt. Méthode mise en avant : spec d'abord, petites étapes testées, CI avant mise en ligne, accessibilité dans la spec ; Claude Code reste un outil. Lien « En savoir plus sur moi » vers `about.html`.
- **Compétences** : 5 colonnes typographiques, sans icônes.
- **Projets** : carte DGSYS (alternance, sans page projet) en tête, puis cartes repliables (aperçu : capture, description, chips, liens) avec un lien « Voir plus » vers la page du projet. Stats GitHub en direct (`data-gh="owner/repo"`, `data-gh-releases` pour les téléchargements ; cache 1 h).
- **Pages projets** : accroche, chips, stats GitHub, boutons, capture, sections détaillées, galerie, projet suivant. JSON-LD (`SoftwareApplication`, `WebApplication` ou `SoftwareSourceCode`).
- **Page de Kleaner** (`/kleaner/`, `/fr/kleaner/`, générée depuis `_build/install.json`, styles `assets/kleaner.css`, interactions `assets/kleaner.js`). Page courte, à parcourir d'un coup d'œil : menu collant avec la partie affichée, puis téléchargement à gauche et présentation de Kleaner dans un ordinateur à droite, définition et faits, carte de ce qu'il nettoie, sécurité, comparatif (CCleaner, Assistant de stockage), téléchargement détaillé, guides par dossier, questions et avis côte à côte, chiffres. Le secondaire est replié (`<details>`) : simulation SmartScreen, versions précédentes, graphiques, politique de signature (ouverte si l'adresse finit par `#code-signing-policy`).
  - Sans JS, tous les textes restent visibles et les boutons mènent à `releases/latest/download/…` (dernière version stable). `site.js` y met le fichier exact, la taille, l'empreinte et la liste des versions depuis l'API GitHub. Version et totaux écrits dans le HTML : lus dans `data/kleaner-downloads.json`, à jour à chaque build.
  - **Ordinateur** : image fixe de trois quarts (`img/kleaner-laptop.webp`), à droite du téléchargement. L'écran montre 16 captures de la vraie interface (`img/kleaner-app/`, mode démo de Kleaner) posées par une `matrix3d`. Jamais de texte HTML sous cette perspective : certains navigateurs dessinent mal les lettres. Sous 700 px, cadre plat et carré.
  - **Présentation** : les écrans défilent seuls (vue d'ensemble, zoom, clic du curseur, écran suivant), seulement quand l'ordinateur est visible. Un clic prend la main (menu de Kleaner, bouton de l'écran, flèches), reprise après 12 s ; bouton pause ; aucun défilement si le système demande moins d'animations. Refaire les captures et les légendes : `_build/laptop/README.md`.
  - Comparatif : toute modification se vérifie sur les pages officielles (`compare_sources`), puis `compare_checked` prend la date du jour.
  - Nouveau guide : ajouter sa ligne dans `guide_paths` et dans `page.guides` (en et fr), sinon le build s'arrête.
  - JSON-LD : `SoftwareApplication`, `BreadcrumbList`, `FAQPage`. Pas de note ni d'avis tant qu'il n'y en a pas de vrais.
- **Page projet Kleaner** : bouton « Le tester » vers la page d'installation (lien interne dans `projects.json` : même onglet, version FR). La pastille « ↓ Kleaner » en haut à gauche de l'accueil et le lien « Télécharger » de la carte y mènent aussi.
- **Contact** : appel « Ouvert aux projets et petites missions » en tête, email copiable en un clic (`data-copy`), formulaire Formspree (`mojzlrke`) avec validation, gestion des erreurs réseau et champ piège anti-spam `_gotcha`.
- **Formulaires** : un seul code dans `site.js` pour tout `form[data-formspree]` (contact de l'accueil, avis sur Kleaner). Champ obligatoire : `required` + `data-error="clé du texte"` ; email vérifié s'il est rempli.
- **Avis sur Kleaner** (page d'installation, `#feedback`) : bug / idée / avis, message, email facultatif, sujet « Kleaner : avis » dans l'email reçu. Liens vers les modèles d'issue GitHub `bug.yml` et `idea.yml` du dépôt Kleaner pour ceux qui ont un compte.
- **Easter egg** : bouton invisible coin haut-gauche → mini-jeu « Flux ».

## Référencement

- `<lastmod>` du sitemap : vraie date de modification. `_build/lastmod.json` garde l'empreinte du contenu de chaque page ; la date ne change que si le contenu change (chiffres du jour ignorés). Fichier écrit par le build, à committer.
- Guides : auteur et date visibles, repris dans le JSON-LD. Après une modification de texte, mettre `updated` du guide à la date du jour. Une section accepte `p`, `ul`, `table` (1re ligne = en-têtes) et `after`.
- Redirection de langue : jamais pour les robots et assistants IA (liste dans `_build/head.html` et `index.html`).

## Ajouter un projet

1. Ajouter l'entrée dans `_build/projects.json` (slug, textes EN/FR, chips, liens, captures).
2. Ajouter la carte dans `#projects` de `index.html` (copier une carte existante : clés `data-i18n` + entrées du dictionnaire, `data-gh`, lien « Voir plus » vers `/projects/<slug>.html`).
3. Ajouter le projet à la liste `PROJECTS` de `assets/site.js` (palette).
4. Pour chaque nouvelle capture, créer sa version 640 px (Pillow) :
   `python -c "from PIL import Image; im = Image.open('img/projects/x.webp'); im.resize((640, 400), Image.LANCZOS).save('img/projects/x-640.webp', quality=80, method=6)"`
5. `python _build/build.py --og`.

## Déploiement

Copier tout le contenu à la racine du serveur web de `swaks.org` (le dossier `_build/` peut être omis). Le dépôt GitHub `Swaksm/portfolio` sert de source.
