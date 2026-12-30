"""Écrans de Kleaner montrés dans l'ordinateur de la page (img/kleaner-app/<langue>-<écran>.webp + _build/laptop/screens.json).

Les captures viennent de la vraie interface, en mode démo (données fictives).
  1. Dans le dépôt Kleaner : npm ci && npm run demo:build
  2. python3 _build/laptop/captures.py <dépôt Kleaner>/dist-demo     (playwright et Pillow requis)
  3. python3 _build/build.py
"""
import functools, http.server, io, json, pathlib, sys, threading
from PIL import Image
from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parents[2]
OUT, DEMO = ROOT / 'img/kleaner-app', pathlib.Path(sys.argv[1]).resolve()
I18N = DEMO.parent / 'src/i18n'
W, H, PORT = 960, 576, 8102
VW, VH = 1000, 600   # sous 1000 px de large, le menu de Kleaner n'a plus que ses icônes ; tout est ramené à W x H


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass


srv = http.server.ThreadingHTTPServer(('127.0.0.1', PORT), functools.partial(Quiet, directory=str(DEMO)))
threading.Thread(target=srv.serve_forever, daemon=True).start()


def shoot(page, lang):
    tr = json.loads((I18N / f'{lang}.json').read_text(encoding='utf-8'))
    screens = []

    def open_(name, extra=''):
        page.goto(f'http://127.0.0.1:{PORT}/?page={name}&theme=dark&lang={lang}{extra}')
        page.wait_for_timeout(1400); page.set_default_timeout(6000)

    def click(key, root=''):
        page.locator(f'{root} button:visible', has_text=tr[key]).first.click()
        page.wait_for_timeout(600)

    def box(sel):
        """Rectangle visible [x, y, largeur, hauteur] ; sel = sélecteur CSS ou texte du début d'une carte."""
        r = page.evaluate("""(s) => {
          const seen = (e) => { const r = e.getBoundingClientRect(); return r.width && r.bottom > 0 && r.top < innerHeight; };
          const el = [...document.querySelectorAll(s)].find(seen);
          if (!el) throw new Error('introuvable : ' + s);
          const r = el.getBoundingClientRect(), y = Math.max(0, r.top), b = Math.min(innerHeight, r.bottom);
          return [r.left, y, r.width, b - y];
        }""", sel)
        return [round(v * W / VW) for v in r]

    def to_card(text):
        page.evaluate("(t) => { [...document.querySelectorAll('.content section')].find((s) => s.offsetWidth && s.innerText.startsWith(t)).scrollIntoView(); document.querySelector('.content').scrollBy(0, -14); }", text)
        page.wait_for_timeout(300)

    def tab_to(name):
        """Dernier écran : la zone à cliquer devient l'onglet de l'écran suivant, s'il est visible."""
        try: screens[-1].setdefault('hot', box(f'.tabs [data-tab="{name}"]'))
        except Exception: pass

    def snap(name, nav, focus, hot=None):
        page.evaluate("document.activeElement && document.activeElement.blur()")
        page.mouse.move(VW - 1, VH - 1)
        page.wait_for_timeout(500)
        img = Image.open(io.BytesIO(page.screenshot())).convert('RGB')
        img.save(OUT / f'{lang}-{name}.webp', quality=82, method=6)
        screens.append({'id': name, 'nav': nav, 'focus': focus, **({'hot': hot} if hot else {})})

    # L'essentiel : nettoyer sans risque
    open_('home')
    navs = {k: box(f'[data-tour="nav-{k}"]') for k in 'home files cleanup pc'.split()}   # pas « auto » : dans la version stable dès la 2.0.0, à ajouter à ce moment-là
    navs['journal'] = box('.nav-footer > :nth-last-child(2)')
    snap('home', 'home', [246, 122, 690, 330], box('main .btn-primary'))
    page.locator('main .btn-primary:visible').first.click()
    page.wait_for_timeout(1200)
    show = page.locator('.cleanup-bar button', has_text=tr['preview.button'])
    b = show.bounding_box()
    snap('clean', 'cleanup', [246, 270, 690, 306], [round(b[k] * W / VW) for k in ('x', 'y', 'width', 'height')])
    show.click()
    page.wait_for_timeout(600)
    d = box('dialog[open]')
    snap('preview', 'cleanup', d)
    page.keyboard.press('Escape')
    page.wait_for_timeout(300)
    click('cleanup.run', '.cleanup-bar')
    click('cleanup.confirm', 'dialog[open]')
    page.wait_for_timeout(1500)
    snap('done', 'cleanup', [246, 0, 690, 330])
    # Comprendre ce qui prend la place
    open_('analyse', '&autoscan=1')
    to_card(tr['analyse.categories'])
    snap('scan', 'files', [246, 0, 690, 340])
    to_card(tr['map.title'])
    page.locator('main .diskmap-svg .enter').first.click()
    page.wait_for_timeout(500)
    snap('map', 'files', [246, 0, 690, 400])
    to_card(tr['analyse.topFiles'])
    page.locator('main button:visible', has_text=tr['verdict.short.breaks']).first.click()
    page.wait_for_timeout(500)
    snap('verdict', 'files', box('dialog[open]'))
    # Les autres pages
    for name, nav, key in (('media', 'files', 'media.images'), ('duplicates', 'cleanup', 'dups.search'), ('advice', 'cleanup', None),
                           ('projects', 'cleanup', None), ('programs', 'pc', None), ('startup', 'pc', None), ('health', 'pc', None),
                           ('updates', 'pc', 'updates.checkApps'), ('journal', 'journal', None)):
        tab_to(name)
        open_(name)
        if key: click(key, 'main')
        if name == 'programs':
            page.evaluate("[...document.querySelectorAll('.content section')].filter((s) => s.offsetWidth).pop().scrollIntoView(); document.querySelector('.content').scrollBy(0, -14)")
        focus = {'media': [246, 250, 690, 326], 'programs': [246, 0, 690, 400], 'startup': [246, 170, 690, 400], 'health': [246, 230, 690, 346]}
        snap(name, nav, focus.get(name, [246, 150, 690, 426]))
    return {'nav': navs, 'screens': screens}


OUT.mkdir(parents=True, exist_ok=True)
with sync_playwright() as p:
    browser = p.chromium.launch()
    res = {}
    for lang in ('fr', 'en'):
        ctx = browser.new_context(viewport={'width': VW, 'height': VH}, device_scale_factor=1.5 * W / VW, locale=lang)
        page = ctx.new_page()
        res[lang] = shoot(page, lang)
(ROOT / '_build/laptop/screens.json').write_text(json.dumps({'size': [W, H], **res}) + '\n', encoding='utf-8')
