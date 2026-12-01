"""Build du site swaks.org (à lancer en local, rien côté serveur).

    python _build/build.py          # régénère les pages FR, les pages projets et le sitemap
    python _build/build.py --og     # + les images d'aperçu (nécessite Chrome ou Edge)

Sources :
  - index.html            page d'accueil anglaise (source de vérité), textes FR dans <script id="i18n">
  - _build/projects.json  contenu EN/FR des pages projets
  - _build/guides.json    guides EN/FR (questions Windows courantes, Kleaner en solution)
  - _build/head.html      script d'en-tête commun (thème, textes, redirection de langue)
Sorties :
  - fr/index.html                           accueil français
  - projects/<slug>.html, fr/projects/...   pages projets EN / FR
  - sitemap.xml                             avec les alternatives hreflang
  - og-image.png, img/og/<slug>.png         images d'aperçu (--og)
  - ?v=<empreinte> sur /assets/*.css|js     dans toutes les pages (cache long sans vieille version)
  - .htaccess                               empreintes sha256 des scripts écrits dans les pages (CSP)
"""
import base64
import datetime
import hashlib
import html
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BUILD = ROOT / '_build'
SITE = 'https://swaks.org'
BIRTH = datetime.date(2004, 4, 2)
TODAY = datetime.date.today()


def age() -> int:
    return TODAY.year - BIRTH.year - ((TODAY.month, TODAY.day) < (BIRTH.month, BIRTH.day))


def read(p: Path) -> str:
    return p.read_text(encoding='utf-8')


def write(p: Path, s: str) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(s, encoding='utf-8', newline='\n')
    print('  écrit', p.relative_to(ROOT))


def attr(s: str) -> str:
    return html.escape(s, quote=True)


def text(s: str) -> str:
    return html.escape(s, quote=False)


def fr_url(url: str) -> str:
    """/x -> /fr/x ; https://swaks.org/x -> https://swaks.org/fr/x"""
    if url.startswith(SITE + '/'):
        return SITE + '/fr' + url[len(SITE):]
    if url.startswith('/'):
        return '/fr' + url
    return url


# Largeur affichée des captures (voir le CSS) : cartes de l'accueil, capture principale et galerie des pages projets
SIZES = {
    'card': '(max-width: 600px) calc(100vw - 3.8rem), (max-width: 720px) calc(100vw - 4rem), 656px',
    'hero': '(max-width: 600px) calc(100vw - 2.4rem), (max-width: 760px) calc(100vw - 3.2rem), 709px',
    'half': '(max-width: 600px) calc(100vw - 2.4rem), (max-width: 760px) calc(50vw - 2.1rem), 346px',
}


def srcset(src: str, sizes: str) -> str:
    """srcset 640w / 1280w quand la version réduite <nom>-640.webp existe (voir spec.md)."""
    small = re.sub(r'\.webp$', '-640.webp', src)
    if small == src or not (ROOT / small.lstrip('/')).exists():
        return ''
    return f' srcset="{small} 640w, {src} 1280w" sizes="{SIZES[sizes]}"'


def i18n_of(page: str) -> dict:
    m = re.search(r'<script id="i18n" type="application/json">(.*?)</script>', page, flags=re.S)
    return json.loads(m.group(1).replace('<\\/', '</'))


def i18n_block(d: dict) -> str:
    return ('<script id="i18n" type="application/json">'
            + json.dumps(d, ensure_ascii=False, indent=1).replace('</', '<\\/') + '</script>')


# ---------------------------------------------------------------------------
#  Accueil : index.html (EN) -> fr/index.html
# ---------------------------------------------------------------------------
TAG = re.compile(r'<([a-zA-Z][\w-]*)(\s[^<>]*?)?(/?)>')


def element_close(page: str, tag: str, pos: int) -> int:
    """Position de la balise fermante correspondant à <tag> ouverte juste avant `pos`."""
    depth = 1
    for m in re.finditer(rf'<(/?){tag}\b[^>]*?(/?)>', page[pos:], flags=re.I):
        if m.group(1):
            depth -= 1
        elif not m.group(2):
            depth += 1
        if depth == 0:
            return pos + m.start()
    raise ValueError('balise non fermée : ' + tag)


def localize(page: str, fr: dict) -> str:
    # Les blocs <script> (dont le dictionnaire) sont mis de côté pendant la traduction
    scripts = []
    def stash(m):
        scripts.append(m.group(0))
        return f'\x00{len(scripts) - 1}\x00'
    page = re.sub(r'<script\b.*?</script>', stash, page, flags=re.S)

    # 1. Contenu des éléments data-i18n (en partant de la fin pour garder les positions)
    for m in reversed(list(re.finditer(r'<([a-zA-Z][\w-]*)\b[^>]*\sdata-i18n="([^"]+)"[^>]*>', page))):
        key = m.group(2)
        if key not in fr:
            continue
        close = element_close(page, m.group(1), m.end())
        page = page[:m.end()] + fr[key] + page[close:]

    # 2. Attributs data-i18n-attr="attr:clé;…" et data-localize="attr,…"
    def fix_tag(m):
        tag = m.group(0)
        a = re.search(r'data-i18n-attr="([^"]+)"', tag)
        if a:
            for pair in a.group(1).split(';'):
                name, key = pair.split(':')
                if key in fr:
                    tag = re.sub(rf'(\s{name}=")[^"]*(")', lambda x: x.group(1) + attr(fr[key]) + x.group(2), tag)
        loc = re.search(r'data-localize="([^"]+)"', tag)
        if loc:
            for name in loc.group(1).split(','):
                tag = re.sub(rf'(\s{name}=")([^"]*)(")', lambda x: x.group(1) + fr_url(x.group(2)) + x.group(3), tag)
        return tag
    page = re.sub(r'<[a-zA-Z][^<>]*\sdata-(?:i18n-attr|localize)="[^"]*"[^<>]*>', fix_tag, page)

    # 3. Divers : langue du document, Open Graph, bouton de langue
    page = page.replace('<html lang="en">', '<html lang="fr">', 1)
    page = page.replace('og:locale" content="en_US"', 'og:locale" content="__FR__"')
    page = page.replace('og:locale:alternate" content="fr_FR"', 'og:locale:alternate" content="en_US"')
    page = page.replace('__FR__', 'fr_FR')

    return re.sub('\x00(\\d+)\x00', lambda m: scripts[int(m.group(1))], page)


def lang_toggle(target_lang: str, href: str) -> str:
    label = 'Passer en français' if target_lang == 'fr' else 'Switch to English'
    return (f'<a id="lang-toggle" href="{href}" lang="{target_lang}" hreflang="{target_lang}" '
            f'aria-label="{target_lang.upper()} — {label}">{target_lang.upper()}</a>')


def build_home() -> dict:
    src = ROOT / 'index.html'
    page = read(src)
    # Âge à jour dans le HTML (le JS le recalcule aussi au chargement)
    page = re.sub(r'<span class="age">\d*</span>', f'<span class="age">{age()}</span>', page)
    # Captures des cartes : version 640 px proposée au navigateur quand elle existe
    page = re.sub(r'<img class="card-shot" src="([^"]+)"(?! srcset)', lambda m: m.group(0) + srcset(m.group(1), 'card'), page)
    write(src, page)
    d = i18n_of(page)
    fr = localize(page, d['fr'])
    fr = re.sub(r'<span class="age">\d*</span>', f'<span class="age">{age()}</span>', fr)
    fr = re.sub(r'<a id="lang-toggle"[^>]*>FR</a>', lang_toggle('en', '/'), fr)
    write(ROOT / 'fr' / 'index.html', fr)
    return d


# ---------------------------------------------------------------------------
#  Pages projets
# ---------------------------------------------------------------------------
UI = {
    'en': {'home': '← swaks', 'all': 'All projects', 'next': 'Next project', 'title_suffix': 'swaks.org',
           'footer': '© swaks — All rights reserved', 'legal': 'Legal notice'},
    'fr': {'home': '← swaks', 'all': 'Tous les projets', 'next': 'Projet suivant', 'title_suffix': 'swaks.org',
           'footer': '© swaks — Tous droits réservés', 'legal': 'Mentions légales'},
}


def socials(home_page: str, lang: str, en_path: str) -> str:
    """Barre d'icônes reprise de l'accueil (mêmes SVG), avec le bon bouton de langue."""
    m = re.search(r'<div id="socials">(.*?)\n</div>', home_page, flags=re.S)
    inner = m.group(1)
    inner = re.sub(r'\s*<!--.*?-->', '', inner, flags=re.S)
    other = 'en' if lang == 'fr' else 'fr'
    href = en_path if lang == 'fr' else fr_url(en_path)
    inner = re.sub(r'<a id="lang-toggle"[^>]*>FR</a>', lang_toggle(other, href), inner)
    return '<div id="socials">' + inner + '\n    </div>'


def project_page(p: dict, lang: str, nxt: dict, home_page: str, head_snippet: str, ui_dict: dict) -> str:
    c = p[lang]
    u = UI[lang]
    slug = p['slug']
    en_path = f'/projects/{slug}.html'
    path = en_path if lang == 'en' else fr_url(en_path)
    url = SITE + path
    home = '/' if lang == 'en' else '/fr/'
    og = f'{SITE}/img/og/{slug}.png'

    schema = {'@context': 'https://schema.org', **p['schema'], 'name': p['name'], 'description': c['description'],
              'url': url, 'image': og, 'inLanguage': lang,
              'author': {'@type': 'Person', 'name': 'Matthieu Izac', 'url': SITE + '/'}}
    if schema['@type'] in ('SoftwareApplication', 'WebApplication'):
        schema['offers'] = {'@type': 'Offer', 'price': '0', 'priceCurrency': 'EUR'}

    i = iter(range(3, 60))  # ordre d'apparition (animation en cascade)
    chips = ''.join(f'<span class="chip">{text(x)}</span>' for x in p['chips'])
    stats = (f'<span class="gh-stats" data-gh="{p["repo"]}"' + (' data-gh-releases' if p['releases'] else '') + '></span>'
             if p.get('repo') else '')  # dépôt privé : pas de stats GitHub
    def event(href):  # clic mesuré par Umami, mêmes noms que sur les cartes de l'accueil
        ev = 'download' if href.endswith('/releases') else 'github' if 'github.com' in href else 'visit'
        return f' data-umami-event="{ev}" data-umami-event-project="{slug}"'
    def link(l):
        cls = 'btn primary' if l.get('primary') else 'btn'
        if isinstance(l['href'], dict):  # adresse différente par langue (ex. Lion Meme : /lion-meme/en/ et /lion-meme/)
            l = {**l, 'href': l['href'][lang]}
        if l['href'].startswith('/'):  # page du site : même onglet, dans la langue de la page
            href = l['href'] if lang == 'en' else fr_url(l['href'])
            return f'<a class="{cls}" href="{attr(href)}"{event(href)}>{text(l["label"][lang])} →</a>'
        return (f'<a class="{cls}" href="{attr(l["href"])}"{event(l["href"])} target="_blank" rel="noopener">'
                f'{text(l["label"][lang])} ↗</a>')
    links = '\n      '.join(link(l) for l in p['links'])

    shots = p['shots']
    hero = ''
    gallery = ''
    if shots:
        s0 = shots[0]
        hero = (f'\n    <figure class="shot" style="--i:{next(i)}"><img src="{s0["src"]}"{srcset(s0["src"], "hero")} alt="{attr(s0["alt"][lang])}" '
                f'width="1280" height="800" data-tilt /></figure>')
    if len(shots) > 1:
        rest = shots[1:]
        # Galerie sur 2 colonnes ; en nombre impair, la dernière prend toute la largeur
        size = lambda n: 'hero' if len(rest) % 2 and n == len(rest) - 1 else 'half'
        imgs = '\n      '.join(f'<img src="{s["src"]}"{srcset(s["src"], size(n))} alt="{attr(s["alt"][lang])}" width="1280" height="800" loading="lazy" decoding="async" data-tilt />'
                               for n, s in enumerate(rest))
        gallery = f'\n    <div class="gallery" style="--i:{next(i)}">\n      {imgs}\n    </div>'

    sections = ''
    for sec in c['sections']:
        body = ''.join(f'\n      <p>{text(x)}</p>' for x in sec.get('p', []))
        if sec.get('ul'):
            body += '\n      <ul>' + ''.join(f'\n        <li>{text(x)}</li>' for x in sec['ul']) + '\n      </ul>'
        sections += f'\n    <section style="--i:{next(i)}">\n      <h2>{text(sec["h"])}</h2>{body}\n    </section>'

    nxt_path = f'/projects/{nxt["slug"]}.html'
    nxt_href = nxt_path if lang == 'en' else fr_url(nxt_path)

    main = f'''<main class="project">
    <p class="kicker" style="--i:0">{text(c['kicker'])}</p>
    <h1 style="--i:0">{text(p['name'])}<span>.</span></h1>
    <p class="lead" style="--i:1">{text(c['lead'])}</p>
    <div class="meta" style="--i:1">{chips}{stats}</div>
    <div class="actions" style="--i:2">
      {links}
    </div>{hero}{sections}{gallery}

    <nav class="next" style="--i:{next(i)}">
      <a class="to-all" href="{home}#projets"><small>←</small><strong>{text(u['all'])}</strong></a>
      <a class="to-next" href="{nxt_href}"><small>{text(u['next'])} →</small><strong>{text(nxt['name'])}</strong></a>
    </nav>
  </main>'''
    return shell(lang, en_path, c['title'], c['description'], og, schema, main, home_page, head_snippet, ui_dict,
                 back=f'{home}#projets')


def shell(lang: str, en_path: str, title: str, description: str, og: str, schema: dict, main: str,
          home_page: str, head_snippet: str, ui_dict: dict, back: str, suffix: bool = True) -> str:
    """Page complète (en-tête, barre du haut, pied de page) autour du <main> des pages projets et « À propos »."""
    u = UI[lang]
    url = SITE + (en_path if lang == 'en' else fr_url(en_path))
    full_title = f'{title} · {u["title_suffix"]}' if suffix else title
    return f'''<!DOCTYPE html>
<html lang="{lang}">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{text(full_title)}</title>
  <meta name="description" content="{attr(description)}" />
  <meta name="author" content="Matthieu Izac" />
  <meta name="robots" content="index, follow" />
  <link rel="canonical" href="{url}" />
  <link rel="alternate" hreflang="en" href="{SITE}{en_path}" />
  <link rel="alternate" hreflang="fr" href="{SITE}{fr_url(en_path)}" />
  <link rel="alternate" hreflang="x-default" href="{SITE}{en_path}" />
  <meta name="theme-color" content="#F1EEE7" media="(prefers-color-scheme: light)" />
  <meta name="theme-color" content="#1c1917" media="(prefers-color-scheme: dark)" />
  <meta name="color-scheme" content="light dark" />

  <meta property="og:type" content="website" />
  <meta property="og:site_name" content="swaks.org" />
  <meta property="og:title" content="{attr(title)}" />
  <meta property="og:description" content="{attr(description)}" />
  <meta property="og:url" content="{url}" />
  <meta property="og:image" content="{og}" />
  <meta property="og:image:width" content="1200" />
  <meta property="og:image:height" content="630" />
  <meta property="og:locale" content="{'fr_FR' if lang == 'fr' else 'en_US'}" />
  <meta name="twitter:card" content="summary_large_image" />
  <meta name="twitter:image" content="{og}" />

  <link rel="icon" type="image/svg+xml" href="/favicon.svg" />
  <link rel="icon" type="image/png" sizes="32x32" href="/icons/favicon-32.png" />
  <link rel="apple-touch-icon" href="/icons/apple-touch-icon.png" />
  <link rel="manifest" href="/site.webmanifest" />
  <link rel="preconnect" href="https://api.github.com" crossorigin />
  <link rel="preconnect" href="https://gateway.umami.is" crossorigin />
  <link rel="preload" href="/fonts/outfit-latin.woff2" as="font" type="font/woff2" crossorigin />
  <link rel="preload" href="/fonts/roboto-condensed-900-latin.woff2" as="font" type="font/woff2" crossorigin />

  {i18n_block(ui_dict)}
{head_snippet}
  <link rel="stylesheet" href="/assets/site.css" />
  <link rel="stylesheet" href="/assets/project.css" />

  <script type="application/ld+json">
{json.dumps(schema, ensure_ascii=False, indent=2)}
  </script>
  <script defer src="/assets/site.js"></script>
  <script defer src="https://cloud.umami.is/script.js" data-website-id="50c62680-6fe2-4654-82fd-813896edce5e" data-domains="swaks.org"></script>
</head>
<body class="page">
  <header class="topbar">
    <a class="home-link" href="{back}">{text(u['home'])}</a>
    {socials(home_page, lang, en_path)}
  </header>

  {main}

  <footer class="page-footer">{text(u['footer'])} · <a href="/mentions-legales.html">{text(u['legal'])}</a></footer>
</body>
</html>
'''


def build_projects(home_dict: dict) -> list:
    projects = json.loads(read(BUILD / 'projects.json'))
    home_page = read(ROOT / 'index.html')
    head_snippet = read(BUILD / 'head.html').rstrip('\n')
    # Textes de l'interface (palette, stats GitHub…) repris du dictionnaire de l'accueil
    keep = lambda k: k.startswith(('ui.', 'nav.')) or k in ('legal', 'theme', 'theme.title')
    ui_dict = {lang: {k: v for k, v in home_dict[lang].items() if keep(k)} for lang in ('en', 'fr')}
    for n, p in enumerate(projects):
        nxt = projects[(n + 1) % len(projects)]
        for lang in ('en', 'fr'):
            out = ROOT / ('projects' if lang == 'en' else 'fr/projects') / f'{p["slug"]}.html'
            page = project_page(p, lang, nxt, home_page, head_snippet, ui_dict)
            if lang == 'fr':
                page = localize(page, ui_dict['fr'])  # libellés des boutons (thème, palette)
            write(out, page)
    return projects


# ---------------------------------------------------------------------------
#  Page « À propos » : _build/about.json -> about.html, fr/about.html
# ---------------------------------------------------------------------------
LINKEDIN = 'https://www.linkedin.com/in/matthieu-izac-257758292/'
GITHUB = 'https://github.com/Swaksm'


def about_page(c: dict, lang: str, home_page: str, head_snippet: str, ui_dict: dict) -> str:
    en_path = '/about.html'
    home = '/' if lang == 'en' else '/fr/'
    ext = lambda href, label, cls='btn': (f'<a class="{cls}" href="{attr(href)}" target="_blank" rel="noopener">'
                                          f'{text(label)} ↗</a>')
    i = iter(range(3, 60))
    sections = ''
    for sec in c['sections']:
        body = ''.join(f'\n      <p>{text(x)}</p>' for x in sec.get('p', []))
        if sec.get('ul'):
            body += '\n      <ul>' + ''.join(f'\n        <li>{text(x)}</li>' for x in sec['ul']) + '\n      </ul>'
        for it in sec.get('items', []):
            org = f' · {ext(it["href"], it["org"], "org")}' if it.get('href') else ''
            ul = ''.join(f'\n          <li>{text(x)}</li>' for x in it.get('ul', []))
            body += (f'\n      <article class="entry">\n        <h3>{text(it["title"])}{org}</h3>'
                     f'\n        <p class="entry-meta">{text(it["meta"])}</p>'
                     + (f'\n        <ul>{ul}\n        </ul>' if ul else '') + '\n      </article>')
        if sec.get('more'):
            href = sec['more']['href'] if lang == 'en' else fr_url(sec['more']['href'])
            body += f'\n      <p><a class="more" href="{href}">{text(sec["more"]["label"])}</a></p>'
        sections += f'\n    <section style="--i:{next(i)}">\n      <h2>{text(sec["h"])}</h2>{body}\n    </section>'

    main = f'''<main class="project about">
    <p class="kicker" style="--i:0">{text(c['kicker'])}</p>
    <h1 style="--i:0">Matthieu Izac<span>.</span></h1>
    <p class="lead" style="--i:1">{text(c['lead'])}</p>
    <div class="actions" style="--i:2">
      {ext(LINKEDIN, 'LinkedIn', 'btn primary')}
      {ext(GITHUB, 'GitHub')}
      <a class="btn" href="{home}#contact">{text(c['contact'])}</a>
      <span class="btn soon" aria-disabled="true">{text(c['cv'])}</span>
    </div>{sections}
  </main>'''
    schema = {'@context': 'https://schema.org', '@type': 'ProfilePage', 'name': c['title'], 'description': c['description'],
              'url': SITE + (en_path if lang == 'en' else fr_url(en_path)), 'inLanguage': lang,
              'mainEntity': {'@type': 'Person', 'name': 'Matthieu Izac', 'alternateName': 'swaks', 'url': SITE + '/',
                             'sameAs': [GITHUB, LINKEDIN]}}
    return shell(lang, en_path, c['title'], c['description'], SITE + '/og-image.png', schema, main,
                 home_page, head_snippet, ui_dict, back=f'{home}#presentation')


def build_about(home_dict: dict) -> None:
    data = json.loads(read(BUILD / 'about.json'))
    home_page = read(ROOT / 'index.html')
    head_snippet = read(BUILD / 'head.html').rstrip('\n')
    keep = lambda k: k.startswith(('ui.', 'nav.')) or k in ('legal', 'theme', 'theme.title')
    ui_dict = {lang: {k: v for k, v in home_dict[lang].items() if keep(k)} for lang in ('en', 'fr')}
    for lang in ('en', 'fr'):
        page = about_page(data[lang], lang, home_page, head_snippet, ui_dict)
        if lang == 'fr':
            page = localize(page, ui_dict['fr'])
        write(ROOT / ('about.html' if lang == 'en' else 'fr/about.html'), page)


# ---------------------------------------------------------------------------
#  Page d'installation de Kleaner : _build/install.json -> kleaner/index.html, fr/kleaner/index.html
#  Page produit, sans technique. Les liens mènent à la page Releases de GitHub ; site.js les remplace
#  au chargement par les fichiers de la dernière version et remplit la liste des versions.
# ---------------------------------------------------------------------------
def install_page(data: dict, lang: str, home_page: str, head_snippet: str, ui_dict: dict) -> str:
    c, d = data[lang], ui_dict[lang]
    st = c['stats']
    en_path = '/kleaner/'
    home = '/' if lang == 'en' else '/fr/'
    rel = f'https://github.com/{data["repo"]}/releases'
    ev = ' data-umami-event="download" data-umami-event-project="kleaner"'
    shot = data['shot']
    points = ''.join(f'\n      <div class="i-point"><h3>{text(x["h"])}</h3><p>{text(x["p"])}</p></div>' for x in c['points'])
    cleans = ''.join(f'\n        <li>{text(x)}</li>' for x in c['cleans'])
    steps = ''.join(f'\n        <li>{text(d[f"ui.dl.step{n}"])}</li>' for n in (1, 2, 3))
    faq = ''.join(f'\n      <details><summary>{text(x["q"])}</summary><p>{text(x["a"])}</p></details>' for x in c['questions'])
    project = '/projects/kleaner.html' if lang == 'en' else fr_url('/projects/kleaner.html')
    issue = f'https://github.com/{data["repo"]}/issues/new?template='
    gh = lambda tpl, key: f'<a href="{issue}{tpl}" target="_blank" rel="noopener">{text(c[key])} ↗</a>'
    github = text(c['feedback_github']).replace('{bug}', gh('bug.yml', 'feedback_github_bug')).replace('{idea}', gh('idea.yml', 'feedback_github_idea'))
    types = ''.join(f'\n          <label><input type="radio" name="type" value="{attr(x)}"{" checked" if n == 0 else ""} /><span>{text(x)}</span></label>'
                    for n, x in enumerate(c['feedback_types']))
    # Autres captures : celles de la page projet (projects.json), sauf celle déjà en tête de page
    shots = [s for s in next(p for p in json.loads(read(BUILD / 'projects.json')) if p['slug'] == 'kleaner')['shots']
             if s['src'] != shot['src']]
    size = lambda n: 'hero' if len(shots) % 2 and n == len(shots) - 1 else 'half'  # impair : la dernière en pleine largeur
    gallery = '\n      '.join(f'<img src="{s["src"]}"{srcset(s["src"], size(n))} alt="{attr(s["alt"][lang])}" width="1280" height="800" loading="lazy" decoding="async" data-tilt />'
                               for n, s in enumerate(shots))
    main = f'''<main class="install" data-releases="{data['repo']}">
    <section class="i-hero" style="--i:0">
      <span class="i-logo" aria-hidden="true"></span>
      <h1>Kleaner<span class="i-kicker">{text(c['kicker'])}</span></h1>
      <p class="i-tagline">{text(c['tagline'])}</p>
      <a class="btn primary dl-big" data-dl="setup" href="{rel}"{ev} data-umami-event-variant="setup">{text(d['ui.dl.button'])} ↓</a>
      <p class="dl-meta" data-dl="meta">{text(d['ui.dl.req'])}</p>
      <a class="dl-alt" data-dl="portable" href="{rel}"{ev} data-umami-event-variant="portable">{text(d['ui.dl.portable'])}</a>
    </section>

    <figure class="shot" style="--i:1"><img src="{shot['src']}"{srcset(shot['src'], 'hero')} alt="{attr(shot['alt'][lang])}" width="1280" height="800" data-tilt /></figure>

    <section class="i-points" style="--i:2">{points}
    </section>

    <div class="gallery" style="--i:2">
      {gallery}
    </div>

    <section class="i-cleans" style="--i:3">
      <h2>{text(c['cleans_h'])}</h2>
      <ul>{cleans}
      </ul>
    </section>

    <section class="i-steps" style="--i:3">
      <h2>{text(c['steps'])}</h2>
      <ol>{steps}
      </ol>
    </section>

    <section class="i-faq" style="--i:4">
      <h2>{text(c['faq'])}</h2>{faq}
    </section>

    {guides_list(lang)}

    <section class="i-feedback" id="feedback" style="--i:5">
      <h2>{text(c['feedback_h'])}</h2>
      <p class="i-bye" hidden>{text(c['feedback_bye'])}</p>
      <p class="i-sub">{text(c['feedback_p'])}</p>
      <form class="i-form" data-formspree="mojzlrke" data-track="kleaner-feedback" novalidate>
        <fieldset class="i-types">
          <legend>{text(c['feedback_type'])}</legend>{types}
        </fieldset>
        <div class="field">
          <textarea name="message" rows="5" placeholder="{attr(c['feedback_message'])}" aria-label="{attr(c['feedback_message'])}" required data-error="err.message"></textarea>
          <span class="field-error"></span>
        </div>
        <div class="field">
          <input type="email" name="email" placeholder="{attr(c['feedback_email'])}" aria-label="{attr(c['feedback_email'])}" autocomplete="email" />
          <span class="field-error"></span>
        </div>
        <input type="hidden" name="_subject" value="{attr(c['feedback_subject'])}" />
        <input type="text" name="_gotcha" tabindex="-1" autocomplete="off" aria-hidden="true" style="display:none" />
        <button type="submit" class="btn primary">{text(d['form.send'])}</button>
      </form>
      <p class="i-github">{github}</p>
    </section>

    <section class="i-stats" data-stats="/data/kleaner-downloads.json" data-s="{attr(json.dumps(st, ensure_ascii=False))}" style="--i:6" hidden>
      <h2>{text(st['h'])}</h2>
      <p class="st-note">{text(st['note'])} <span data-st="updated"></span></p>
      <div class="st-kpis" data-st="kpis"></div>
      <figure class="st-card" data-st="timeline">
        <figcaption><h3>{text(st['t_timeline'])}</h3><p>{text(st['timeline_note'])}</p></figcaption>
        <div class="st-plot"></div>
      </figure>
      <figure class="st-card" data-st="versions">
        <figcaption><h3>{text(st['t_versions'])}</h3><p>{text(st['versions_note'])}</p></figcaption>
        <ul class="st-legend"><li><i class="st-key"></i>{text(st['stable'])}</li><li><i class="st-key pre"></i>{text(st['pre'])}</li></ul>
        <div class="st-plot"></div>
      </figure>
      <figure class="st-card" data-st="daily">
        <figcaption><h3>{text(st['t_daily'])}</h3><p>{text(st['daily_note'])}</p></figcaption>
        <div class="st-plot"></div>
      </figure>
      <figure class="st-card" data-st="stars">
        <figcaption><h3>{text(st['t_stars'])}</h3><p>{text(st['stars_note'])}</p></figcaption>
        <div class="st-plot"></div>
      </figure>
      <details class="st-table">
        <summary>{text(st['table'])}</summary>
        <div data-st="tables"></div>
      </details>
    </section>

    <section class="i-signing" id="code-signing-policy" style="--i:7">
      <h2>{text(c['signing']['h'])}</h2>
      <ul>
        <li>{text(c['signing']['build'])} <a href="https://github.com/{data['repo']}/blob/main/.github/workflows/release.yml" target="_blank" rel="noopener">{text(c['signing']['workflow'])} ↗</a></li>
        <li>{text(c['signing']['roles'])}</li>
        <li>{text(c['signing']['privacy'])} <a href="/kleaner/privacy/">{text(c['signing']['privacy_link'])}</a></li>
        <li>{text(c['signing']['status'])}</li>
      </ul>
    </section>

    <section class="i-versions" style="--i:7">
      <details>
        <summary>{text(c['versions'])}</summary>
        <ul data-dl="list"><li><a href="{rel}" target="_blank" rel="noopener">GitHub Releases ↗</a></li></ul>
      </details>
      <p class="i-more"><a href="{doc_url('index', lang)}">{text(c['docs'])}</a></p>
      <p class="i-more"><a href="{project}">{text(c['more'])}</a></p>
    </section>
  </main>'''
    url = SITE + (en_path if lang == 'en' else fr_url(en_path))
    # Dernière version stable, lue dans l'instantané quotidien des releases (data/, mis à jour par stats.yml qui relance ce build)
    rels = json.loads(read(ROOT / 'data' / 'kleaner-downloads.json'))['releases']
    tag, latest = max(((t, r) for t, r in rels.items() if not r['pre']), key=lambda x: x[1]['date'])
    # Logiciel + questions fréquentes : Google peut afficher les questions directement dans ses résultats
    schema = {'@context': 'https://schema.org', '@graph': [
        {'@type': 'SoftwareApplication', 'name': 'Kleaner', 'description': c['description'], 'url': url,
         'applicationCategory': 'UtilitiesApplication', 'operatingSystem': 'Windows 10, Windows 11',
         'softwareVersion': tag.lstrip('v'), 'dateModified': latest['date'][:10],
         'softwareRequirements': 'Windows 10 or 11, 64-bit', 'license': 'https://opensource.org/licenses/MIT',
         'screenshot': [SITE + shot['src']] + [SITE + s['src'] for s in shots],
         'keywords': ', '.join(data['keywords'][lang]), 'image': SITE + shot['src'],
         'downloadUrl': rel, 'inLanguage': lang, 'isAccessibleForFree': True,
         'offers': {'@type': 'Offer', 'price': '0', 'priceCurrency': 'EUR'},
         'author': {'@type': 'Person', 'name': 'Matthieu Izac', 'url': SITE + '/'}},
        {'@type': 'FAQPage', 'inLanguage': lang, 'mainEntity': [
            {'@type': 'Question', 'name': x['q'], 'acceptedAnswer': {'@type': 'Answer', 'text': x['a']}} for x in c['questions']]},
    ]}
    return shell(lang, en_path, c['title'], c['description'], f'{SITE}/img/og/kleaner.png', schema, main,
                 home_page, head_snippet, ui_dict, back=home, suffix=False)


def build_install(home_dict: dict) -> None:
    data = json.loads(read(BUILD / 'install.json'))
    home_page = read(ROOT / 'index.html')
    head_snippet = read(BUILD / 'head.html').rstrip('\n')
    keep = lambda k: k.startswith(('ui.', 'nav.', 'form.', 'err.')) or k in ('legal', 'theme', 'theme.title')
    ui_dict = {lang: {k: v for k, v in home_dict[lang].items() if keep(k)} for lang in ('en', 'fr')}
    for lang in ('en', 'fr'):
        page = install_page(data, lang, home_page, head_snippet, ui_dict)
        if lang == 'fr':
            page = localize(page, ui_dict['fr'])
        write(ROOT / ('kleaner' if lang == 'en' else 'fr/kleaner') / 'index.html', page)


# ---------------------------------------------------------------------------
#  Guides : _build/guides.json -> guides/<slug>.html, fr/guides/<slug>.html
#  (questions que les gens tapent dans Google, avec Kleaner comme solution)
# ---------------------------------------------------------------------------
def inline(s: str) -> str:
    """Texte échappé ; `code` entre accents graves -> <code>."""
    return re.sub(r'`([^`]+)`', r'<code>\1</code>', text(s))


def guides_data() -> dict:
    return json.loads(read(BUILD / 'guides.json'))


def guide_url(slug: str, lang: str) -> str:
    p = f'/guides/{slug}.html'
    return p if lang == 'en' else fr_url(p)


def guides_list(lang: str) -> str:
    """Encart « Guides » de la page d'installation de Kleaner (liens internes vers les guides)."""
    data = guides_data()
    items = ''.join(f'\n        <li><a href="{guide_url(g["slug"], lang)}">{text(g[lang]["h1"])} →</a></li>' for g in data['guides'])
    return (f'<section class="i-guides" style="--i:4">\n      <h2>{text(data["ui"][lang]["list_h"])}</h2>'
            f'\n      <ul>{items}\n      </ul>\n    </section>')


def guide_page(g: dict, data: dict, lang: str, home_page: str, head_snippet: str, ui_dict: dict) -> str:
    c, u = g[lang], data['ui'][lang]
    en_path = guide_url(g['slug'], 'en')
    url = SITE + guide_url(g['slug'], lang)
    kleaner = '/kleaner/' if lang == 'en' else fr_url('/kleaner/')
    i = iter(range(2, 60))  # ordre d'apparition (animation en cascade)
    sections = ''
    for sec in c['sections']:
        body = ''.join(f'\n      <p>{inline(x)}</p>' for x in sec.get('p', []))
        if sec.get('ul'):
            body += '\n      <ul>' + ''.join(f'\n        <li>{inline(x)}</li>' for x in sec['ul']) + '\n      </ul>'
        sections += f'\n    <section style="--i:{next(i)}">\n      <h2>{text(sec["h"])}</h2>{body}\n    </section>'
    faq = ''.join(f'\n      <details><summary>{text(x["q"])}</summary><p>{text(x["a"])}</p></details>' for x in c['faq'])
    others = ''.join(f'\n        <li><a href="{guide_url(o["slug"], lang)}">{text(o[lang]["h1"])} →</a></li>'
                     for o in data['guides'] if o is not g)
    main = f'''<main class="project guide">
    <p class="kicker" style="--i:0">{text(u['kicker'])}</p>
    <h1 style="--i:0">{text(c['h1'])}</h1>
    <p class="lead" style="--i:1">{text(c['lead'])}</p>{sections}

    <section class="guide-cta" style="--i:{next(i)}">
      <h2>{text(u['cta_h'])}</h2>
      <p>{inline(c['cta'])}</p>
      <div class="actions"><a class="btn primary" href="{kleaner}" data-umami-event="visit" data-umami-event-project="kleaner" data-umami-event-guide="{g['slug']}">{text(u['cta_btn'])} →</a></div>
    </section>

    <section class="i-faq" style="--i:{next(i)}">
      <h2>{text(u['faq'])}</h2>{faq}
    </section>

    <nav class="guide-related" style="--i:{next(i)}">
      <h2>{text(u['related'])}</h2>
      <ul>{others}
      </ul>
    </nav>
  </main>'''
    author = {'@type': 'Person', 'name': 'Matthieu Izac', 'url': SITE + '/'}
    schema = {'@context': 'https://schema.org', '@graph': [
        {'@type': 'Article', 'headline': c['h1'], 'description': c['description'], 'url': url, 'inLanguage': lang,
         'mainEntityOfPage': url, 'image': f'{SITE}/img/og/kleaner.png', 'author': author, 'publisher': author,
         'datePublished': data['published'], 'dateModified': data['published']},
        {'@type': 'FAQPage', 'inLanguage': lang, 'mainEntity': [
            {'@type': 'Question', 'name': x['q'], 'acceptedAnswer': {'@type': 'Answer', 'text': x['a']}} for x in c['faq']]},
    ]}
    return shell(lang, en_path, c['title'], c['description'], f'{SITE}/img/og/kleaner.png', schema, main,
                 home_page, head_snippet, ui_dict, back=kleaner)


def build_guides(home_dict: dict) -> list:
    data = guides_data()
    home_page = read(ROOT / 'index.html')
    head_snippet = read(BUILD / 'head.html').rstrip('\n')
    keep = lambda k: k.startswith(('ui.', 'nav.')) or k in ('legal', 'theme', 'theme.title')
    ui_dict = {lang: {k: v for k, v in home_dict[lang].items() if keep(k)} for lang in ('en', 'fr')}
    for g in data['guides']:
        for lang in ('en', 'fr'):
            c = g[lang]
            # Mêmes limites que les autres pages : titre affiché <= 65 car. avec « · swaks.org », description <= 160
            assert len(c['title']) <= 53 and len(c['description']) <= 160, (g['slug'], lang, len(c['title']), len(c['description']))
            page = guide_page(g, data, lang, home_page, head_snippet, ui_dict)
            if lang == 'fr':
                page = localize(page, ui_dict['fr'])
            write(ROOT / guide_url(g['slug'], lang).lstrip('/'), page)
    return data['guides']


# ---------------------------------------------------------------------------
#  Documentation de Kleaner : _build/docs/*.json -> kleaner/docs/<slug>.html, fr/kleaner/docs/...
#  _build/docs/index.json : textes de l'interface, groupes et ordre des pages ; un fichier par page.
#  Blocs d'une section : p, ul, ol, h3, note (kind: tip | warn), table (1re ligne = en-têtes),
#  code (+ lang, ph : valeurs à remplacer écrites {{nom}} dans la commande).
#  Texte : `code`, **gras**, [lien](url) ; url `doc:slug` ou `doc:slug#ancre` = autre page de la doc.
# ---------------------------------------------------------------------------
DOCS = BUILD / 'docs'
BILINGUAL = ('/kleaner/privacy/', '/mentions-legales.html')  # FR et EN dans la même page


def docs_data() -> dict:
    idx = json.loads(read(DOCS / 'index.json'))
    pages = []
    for g in idx['groups']:
        for slug in g['pages']:
            p = json.loads(read(DOCS / f'{slug}.json'))
            p['slug'], p['group'] = slug, g['id']
            pages.append(p)
    idx['pages'] = pages
    return idx


def doc_url(slug: str, lang: str) -> str:
    p = '/kleaner/docs/' if slug == 'index' else f'/kleaner/docs/{slug}.html'
    return p if lang == 'en' else fr_url(p)


def anchor(s: str) -> str:
    import unicodedata
    s = unicodedata.normalize('NFKD', s).encode('ascii', 'ignore').decode().lower()
    return re.sub(r'[^a-z0-9]+', '-', s).strip('-')


def rich(s: str, lang: str) -> str:
    """Texte échappé avec `code`, **gras** et [liens](url). Rien n'est interprété dans le code."""
    out = []
    for n, part in enumerate(s.split('`')):
        if n % 2:
            out.append(f'<code>{text(part)}</code>')
            continue
        part = text(part)
        part = re.sub(r'\*\*(.+?)\*\*', r'<strong>\1</strong>', part)
        def link(m):
            label, href = m.group(1), html.unescape(m.group(2))
            if href.startswith('doc:'):
                slug, _, frag = href[4:].partition('#')
                return f'<a href="{doc_url(slug, lang)}{"#" + frag if frag else ""}">{label}</a>'
            if href.startswith('#'):  # ancre de la même page
                return f'<a href="{attr(href)}">{label}</a>'
            if href.startswith('/'):  # page du site, dans la langue de la page (sauf les pages bilingues)
                local = href if lang == 'en' or href.startswith(BILINGUAL) else fr_url(href)
                return f'<a href="{attr(local)}">{label}</a>'
            return f'<a href="{attr(href)}" target="_blank" rel="noopener">{label} ↗</a>'
        out.append(re.sub(r'\[([^\]]+)\]\(([^)\s]+)\)', link, part))
    return ''.join(out)


LANGS = {'powershell': 'PowerShell', 'bash': 'Terminal', 'json': 'JSON', 'text': 'Texte', 'cmd': 'Invite de commandes'}


def code_block(b: dict, u: dict, lang: str) -> str:
    """Bloc de commandes : bouton Copier, valeurs à remplacer {{nom}} modifiables sur la page."""
    def line(l):
        if re.match(r'\s*(#|//)', l):
            return f'<span class="c-com">{text(l)}</span>'
        parts = re.split(r'\{\{(\w+)\}\}', l)
        return ''.join(text(x) if n % 2 == 0 else
                       f'<var class="ph" data-ph="{x}" contenteditable="plaintext-only" spellcheck="false" '
                       f'title="{attr(u["ph_edit"])}">&lt;{x}&gt;</var>' for n, x in enumerate(parts))
    body = '\n'.join(line(l) for l in b['code'].split('\n'))
    name = LANGS.get(b.get('lang', 'text'), b.get('lang', ''))
    if name == 'Texte' and lang == 'en':
        name = 'Text'
    if name == 'Invite de commandes' and lang == 'en':
        name = 'Command Prompt'
    legend = ''
    if b.get('ph'):
        items = ''.join(f'<dt><var>&lt;{k}&gt;</var></dt><dd>{rich(v, lang)}</dd>' for k, v in b['ph'].items())
        legend = f'\n        <dl class="code-ph"><dt class="code-ph-h">{text(u["ph_h"])}</dt><dd class="code-ph-h">{text(u["ph_hint"])}</dd>{items}</dl>'
    copy = (f'<button type="button" class="code-copy" data-done="{attr(u["copied"])}" aria-label="{attr(u["copy_label"])}">'
            f'{text(u["copy"])}</button>') if b.get('copy', True) else ''
    return (f'\n      <div class="code"><div class="code-bar"><span>{text(name)}</span>{copy}</div>'
            f'<pre><code>{body}</code></pre>{legend}\n      </div>')


def doc_blocks(blocks: list, u: dict, lang: str) -> str:
    out = ''
    for b in blocks:
        if 'p' in b:
            out += f'\n      <p>{rich(b["p"], lang)}</p>'
        elif 'h3' in b:
            out += f'\n      <h3 id="{anchor(b["h3"])}">{text(b["h3"])}</h3>'
        elif 'ul' in b or 'ol' in b:
            tag = 'ul' if 'ul' in b else 'ol'
            out += f'\n      <{tag}>' + ''.join(f'\n        <li>{rich(x, lang)}</li>' for x in b[tag]) + f'\n      </{tag}>'
        elif 'note' in b:
            kind = b.get('kind', 'tip')
            out += (f'\n      <aside class="note {kind}"><strong>{text(u["note_" + kind])}</strong> '
                    f'{rich(b["note"], lang)}</aside>')
        elif 'table' in b:
            head, *rows = b['table']
            th = ''.join(f'<th scope="col">{rich(x, lang)}</th>' for x in head)
            tr = ''.join('<tr>' + ''.join(f'<td>{rich(x, lang)}</td>' for x in r) + '</tr>' for r in rows)
            out += f'\n      <div class="table"><table><thead><tr>{th}</tr></thead><tbody>{tr}</tbody></table></div>'
        elif 'code' in b:
            out += code_block(b, u, lang)
        else:
            raise ValueError(f'bloc inconnu : {b}')
    return out


def docs_nav(data: dict, lang: str, current: str, toc: list) -> str:
    u = data['ui'][lang]
    by_slug = {p['slug']: p for p in data['pages']}
    groups = ''
    for g in data['groups']:
        items = ''
        for slug in g['pages']:
            p = by_slug[slug]
            here = slug == current
            sub = ''
            if here and toc:
                sub = '<ul class="toc">' + ''.join(f'<li><a href="#{a}">{text(h)}</a></li>' for a, h in toc) + '</ul>'
            items += (f'<li><a href="{doc_url(slug, lang)}"' + (' aria-current="page"' if here else '')
                      + f'>{text(p[lang]["nav"])}</a>{sub}</li>')
        groups += f'<p class="docs-group">{text(g[lang])}</p><ul>{items}</ul>'
    home = f'<a class="docs-home" href="{doc_url("index", lang)}"' + (' aria-current="page"' if current == 'index' else '') + f'>{text(u["home"])}</a>'
    return groups and (home + groups)


def docs_shell(data: dict, lang: str, slug: str, title: str, description: str, inner: str, toc: list,
               home_page: str, head_snippet: str, ui_dict: dict) -> str:
    u = data['ui'][lang]
    nav = docs_nav(data, lang, slug, toc)
    main = f'''<div class="docs-layout">
    <nav class="docs-nav" aria-label="{attr(u['nav_label'])}">{nav}</nav>
    <main class="project docs">
    <details class="docs-menu" style="--i:0"><summary>{text(u['menu'])}</summary><nav aria-label="{attr(u['nav_label'])}">{nav}</nav></details>{inner}
    </main>
  </div>'''
    en_path = doc_url(slug, 'en')
    url = SITE + doc_url(slug, lang)
    author = {'@type': 'Person', 'name': 'Matthieu Izac', 'url': SITE + '/'}
    schema = {'@context': 'https://schema.org', '@type': 'TechArticle', 'headline': title, 'description': description,
              'url': url, 'inLanguage': lang, 'image': f'{SITE}/img/og/kleaner.png', 'author': author, 'publisher': author,
              'dateModified': data['updated'],
              'about': {'@type': 'SoftwareApplication', 'name': 'Kleaner', 'operatingSystem': 'Windows 10, Windows 11',
                        'url': SITE + '/kleaner/'}}
    kleaner = '/kleaner/' if lang == 'en' else fr_url('/kleaner/')
    page = shell(lang, en_path, title, description, f'{SITE}/img/og/kleaner.png', schema, main,
                 home_page, head_snippet, ui_dict, back=kleaner)
    page = page.replace(f'>{text(UI[lang]["home"])}</a>', f'>{text(u["back"])}</a>', 1)
    return page.replace('<body class="page">', '<body class="page docs-page">', 1)


def doc_page(p: dict, data: dict, lang: str, home_page: str, head_snippet: str, ui_dict: dict) -> str:
    c, u = p[lang], data['ui'][lang]
    group = next(g for g in data['groups'] if g['id'] == p['group'])
    i = iter(range(2, 80))
    toc, sections = [], ''
    for sec in c['sections']:
        a = anchor(sec['h'])
        toc.append((a, sec['h']))
        sections += (f'\n    <section style="--i:{min(next(i), 8)}">\n      <h2 id="{a}"><a class="hash" href="#{a}" aria-hidden="true" tabindex="-1">#</a>'
                     f'{text(sec["h"])}</h2>{doc_blocks(sec["blocks"], u, lang)}\n    </section>')
    # Explication des valeurs à remplacer : seulement sous le premier bloc de la page
    hint = f'<dd class="code-ph-h">{text(u["ph_hint"])}</dd>'
    first = sections.find(hint)
    if first >= 0:
        cut = first + len(hint)
        sections = sections[:cut] + sections[cut:].replace(hint, '<dd class="code-ph-h"></dd>')
    order = [x['slug'] for x in data['pages']]
    k = order.index(p['slug'])
    prev = data['pages'][k - 1] if k > 0 else None
    nxt = data['pages'][k + 1] if k + 1 < len(order) else None
    pager = '\n    <nav class="next docs-pager">'
    pager += (f'\n      <a class="to-all" href="{doc_url(prev["slug"], lang)}"><small>← {text(u["prev"])}</small><strong>{text(prev[lang]["nav"])}</strong></a>'
              if prev else f'\n      <a class="to-all" href="{doc_url("index", lang)}"><small>← {text(u["prev"])}</small><strong>{text(u["home"])}</strong></a>')
    if nxt:
        pager += f'\n      <a class="to-next" href="{doc_url(nxt["slug"], lang)}"><small>{text(u["next"])} →</small><strong>{text(nxt[lang]["nav"])}</strong></a>'
    pager += '\n    </nav>'
    inner = f'''
    <p class="kicker" style="--i:0">{text(u['kicker'])} · {text(group[lang])}</p>
    <h1 style="--i:0">{text(c['h1'])}</h1>
    <p class="lead" style="--i:1">{rich(c['lead'], lang)}</p>{sections}
    <p class="docs-updated">{text(u['updated'])} {text(data['updated'])} · Kleaner {text(data['version'])}</p>{pager}'''
    return docs_shell(data, lang, p['slug'], c['title'], c['description'], inner, toc, home_page, head_snippet, ui_dict)


def docs_index(data: dict, lang: str, home_page: str, head_snippet: str, ui_dict: dict) -> str:
    u = data['ui'][lang]
    by_slug = {p['slug']: p for p in data['pages']}
    cards = ''
    for n, g in enumerate(data['groups']):
        items = ''.join(f'\n          <li><a href="{doc_url(s, lang)}"><strong>{text(by_slug[s][lang]["nav"])}</strong>'
                        f'<span>{text(by_slug[s][lang]["description"])}</span></a></li>' for s in g['pages'])
        cards += (f'\n    <section class="docs-card" style="--i:{2 + n}">\n      <h2 id="{g["id"]}">{text(g[lang])}</h2>'
                  f'\n      <p>{rich(g["intro"][lang], lang)}</p>\n      <ul>{items}\n      </ul>\n    </section>')
    kleaner = '/kleaner/' if lang == 'en' else fr_url('/kleaner/')
    inner = f'''
    <p class="kicker" style="--i:0">{text(u['kicker'])}</p>
    <h1 style="--i:0">Kleaner <span>docs</span></h1>
    <p class="lead" style="--i:1">{rich(u['lead'], lang)}</p>
    <div class="actions" style="--i:1">
      <a class="btn primary" href="{doc_url(data['groups'][0]['pages'][0], lang)}">{text(u['start'])} →</a>
      <a class="btn" href="{kleaner}" data-umami-event="visit" data-umami-event-project="kleaner">{text(u['download'])} →</a>
      <a class="btn" href="https://github.com/Swaksm/Kleaner" target="_blank" rel="noopener" data-umami-event="github" data-umami-event-project="kleaner">GitHub ↗</a>
    </div>
    <div class="docs-cards">{cards}
    </div>
    <p class="docs-updated">{text(u['updated'])} {text(data['updated'])} · Kleaner {text(data['version'])}</p>'''
    return docs_shell(data, lang, 'index', u['title'], u['description'], inner, [], home_page, head_snippet, ui_dict)


def build_docs(home_dict: dict) -> list:
    data = docs_data()
    home_page = read(ROOT / 'index.html')
    head_snippet = read(BUILD / 'head.html').rstrip('\n')
    keep = lambda k: k.startswith(('ui.', 'nav.')) or k in ('legal', 'theme', 'theme.title')
    ui_dict = {lang: {k: v for k, v in home_dict[lang].items() if keep(k)} for lang in ('en', 'fr')}
    for lang in ('en', 'fr'):
        pages = [('index', docs_index(data, lang, home_page, head_snippet, ui_dict))]
        for p in data['pages']:
            c = p[lang]
            assert len(c['title']) <= 53 and len(c['description']) <= 160, (p['slug'], lang, len(c['title']), len(c['description']))
            pages.append((p['slug'], doc_page(p, data, lang, home_page, head_snippet, ui_dict)))
        for slug, page in pages:
            if lang == 'fr':
                page = localize(page, ui_dict['fr'])
            path = doc_url(slug, lang).lstrip('/')
            write(ROOT / (path + 'index.html' if path.endswith('/') else path), page)
    return ['index'] + [p['slug'] for p in data['pages']]

# ---------------------------------------------------------------------------
#  Sitemap et images d'aperçu
# ---------------------------------------------------------------------------
def build_sitemap(projects: list, guides: list, docs: list) -> None:
    paths = (['/', '/about.html', '/kleaner/'] + [f'/projects/{p["slug"]}.html' for p in projects]
             + [guide_url(g['slug'], 'en') for g in guides] + [doc_url(d, 'en') for d in docs])
    urls = []
    for en in paths:
        alts = ''.join(f'\n    <xhtml:link rel="alternate" hreflang="{h}" href="{SITE}{u}" />'
                       for h, u in (('en', en), ('fr', fr_url(en)), ('x-default', en)))
        for u in (en, fr_url(en)):
            urls.append(f'  <url>\n    <loc>{SITE}{u}</loc>\n    <lastmod>{TODAY.isoformat()}</lastmod>{alts}\n  </url>')
    # Générateur Lion Meme, FR (/lion-meme/) et EN (/lion-meme/en/) ; sources : dépôt tucroisquetesunlion
    lion = (('fr', '/lion-meme/'), ('en', '/lion-meme/en/'), ('x-default', '/lion-meme/'))
    alts = ''.join(f'\n    <xhtml:link rel="alternate" hreflang="{h}" href="{SITE}{u}" />' for h, u in lion)
    for _, u in lion[:2]:
        urls.append(f'  <url>\n    <loc>{SITE}{u}</loc>\n    <lastmod>{TODAY.isoformat()}</lastmod>{alts}\n  </url>')
    write(ROOT / 'sitemap.xml', '<?xml version="1.0" encoding="UTF-8"?>\n'
          '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:xhtml="http://www.w3.org/1999/xhtml">\n'
          + '\n'.join(urls) + '\n</urlset>\n')


# ---------------------------------------------------------------------------
#  Cache (versions des fichiers) et CSP (empreintes des scripts)
# ---------------------------------------------------------------------------
ASSETS = ('site.css', 'site.js', 'project.css', 'lang.js')


def served_pages() -> list:
    return [ROOT / 'index.html', ROOT / 'fr' / 'index.html', ROOT / '404.html', ROOT / 'mentions-legales.html',
            ROOT / 'about.html', ROOT / 'fr' / 'about.html',
            ROOT / 'kleaner' / 'index.html', ROOT / 'fr' / 'kleaner' / 'index.html', ROOT / 'kleaner' / 'privacy' / 'index.html',
            *sorted((ROOT / 'projects').glob('*.html')), *sorted((ROOT / 'fr' / 'projects').glob('*.html')),
            *sorted((ROOT / 'guides').glob('*.html')), *sorted((ROOT / 'fr' / 'guides').glob('*.html')),
            *sorted((ROOT / 'kleaner' / 'docs').glob('*.html')), *sorted((ROOT / 'fr' / 'kleaner' / 'docs').glob('*.html'))]


def lf(b: bytes) -> bytes:
    # Mêmes empreintes sous Windows (CRLF) et dans GitHub Actions (LF)
    return b.replace(b'\r\n', b'\n').replace(b'\r', b'\n')


def version_assets() -> None:
    """/assets/x.css -> /assets/x.css?v=<empreinte> : le navigateur peut garder ces fichiers 1 an en cache,
    l'adresse change dès que le contenu change."""
    v = {a: hashlib.sha256(lf((ROOT / 'assets' / a).read_bytes())).hexdigest()[:10] for a in ASSETS}
    pat = re.compile(r'(/assets/(' + '|'.join(map(re.escape, ASSETS)) + r'))(?:\?v=[0-9a-f]*)?"')
    for p in served_pages():
        s = read(p)
        s2 = pat.sub(lambda m: f'{m.group(1)}?v={v[m.group(2)]}"', s)
        if s2 != s:
            write(p, s2)


def csp_script_hashes() -> None:
    """Remplace 'unsafe-inline' par l'empreinte de chaque script écrit dans les pages (hors JSON)."""
    hashes = set()
    for p in served_pages():
        for m in re.finditer(r'<script\b(?![^>]*\bsrc=)(?![^>]*type="application/(?:ld\+)?json")[^>]*>(.*?)</script>',
                             read(p), flags=re.S):
            digest = hashlib.sha256(lf(m.group(1).encode('utf-8'))).digest()
            hashes.add("'sha256-" + base64.b64encode(digest).decode() + "'")
    ht = ROOT / '.htaccess'
    s = read(ht)
    s2, n = re.subn(r'(Content-Security-Policy "[^"]*?script-src )[^;]*;',
                    lambda m: m.group(1) + "'self' " + ' '.join(sorted(hashes)) + ' https://cloud.umami.is;', s)
    assert n == 1, 'ligne Content-Security-Policy introuvable dans .htaccess'
    if s2 != s:
        write(ht, s2)
    print(f'  {len(hashes)} scripts autorisés par empreinte')


def find_chrome():
    for c in (r'C:\Program Files\Google\Chrome\Application\chrome.exe',
              r'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe',
              'google-chrome', 'chromium', 'chrome', 'msedge'):
        if Path(c).exists() or shutil.which(c):
            return c
    return None


def build_og(projects: list) -> None:
    chrome = find_chrome()
    if not chrome:
        print('  Chrome/Edge introuvable : images d\'aperçu ignorées')
        return
    tpl = (BUILD / 'og.html').resolve().as_uri()
    jobs = [(ROOT / 'og-image.png', '')]
    for p in projects:
        q = f'?t={p["name"]}&s={p["en"]["kicker"]}'
        jobs.append((ROOT / 'img' / 'og' / f'{p["slug"]}.png', q))
    for out, q in jobs:
        out.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run([chrome, '--headless=new', '--disable-gpu', '--hide-scrollbars', '--allow-file-access-from-files',
                        '--window-size=1200,630', '--virtual-time-budget=3000', f'--screenshot={out}', tpl + q],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
        print('  écrit', out.relative_to(ROOT))


if __name__ == '__main__':
    print('Accueil FR'); home_dict = build_home()
    print('Pages projets'); projects = build_projects(home_dict)
    print('À propos'); build_about(home_dict)
    print('Installation de Kleaner'); build_install(home_dict)
    print('Guides'); guides = build_guides(home_dict)
    print('Documentation Kleaner'); docs = build_docs(home_dict)
    print('Sitemap'); build_sitemap(projects, guides, docs)
    print('Cache et CSP'); version_assets(); csp_script_hashes()
    if '--og' in sys.argv:
        print('Images d\'aperçu'); build_og(projects)
