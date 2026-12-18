/* =========================================================
 *  swaks.org — page de Kleaner : présentation dans l'ordinateur, carte du disque, choix de version,
 *  simulation de l'avertissement Windows. Sans ce fichier, tous les textes restent lisibles.
 * ========================================================= */
(function () {
  'use strict';
  const page = document.querySelector('[data-kl]');
  if (!page) return;
  const $ = (s, el) => (el || page).querySelector(s);
  const $$ = (s, el) => [...(el || page).querySelectorAll(s)];
  const press = (list, on) => list.forEach((b) => b.setAttribute('aria-pressed', String(on(b))));

  /* ---------- Présentation dans l'ordinateur ---------- */
  // Les écrans défilent seuls : vue d'ensemble, zoom sur l'essentiel, le curseur clique, écran suivant.
  // Un clic prend la main : vue d'ensemble, navigation dans l'écran, puis reprise après REST ms.
  (function tour() {
    const view = $('.k-view');
    const { size: [W, H], nav, screens } = JSON.parse(view.dataset.tour);
    const cam = $('.k-cam'), cursor = $('.k-cursor'), steps = $$('.k-legend li'), play = $('[data-tour-play]');
    const REST = 12000, still = matchMedia('(prefers-reduced-motion: reduce)').matches;
    // Zooms désactivés (plus immersif : l'écran reste entier). Passer à true pour les remettre.
    const ZOOM = false;
    let imgs = $$('img', cam), at = 0, timers = [], seen = false, paused = still, until = 0, zoomed = false;

    const load = (n) => { const s = screens[n]; s.img = s.img || Object.assign(new Image(), { src: s.src }); return s.img.decode().catch(() => {}); };
    function aim(rect) {
      if (!ZOOM) rect = null;
      const w = view.clientWidth, h = view.clientHeight, all = Math.max(w / W, h / H);
      let s = all, x = 0, y = 0;
      if (rect) {
        // Assez grand pour être lu : au moins 0,7 fois la taille réelle de l'appli à l'écran
        const shown = view.getBoundingClientRect().width / w;
        // (fenêtres de dialogue : montrées en entier)
        s = Math.max(all, Math.min(w / (rect[2] + 24), h / (rect[3] + 16)), rect[2] < 560 ? 0 : 0.7 / shown);
        x = Math.max(0, Math.min(rect[0] - 12, W - w / s));
        y = Math.max(0, Math.min(rect[1] - 8, H - h / s));
      }
      zoomed = !!rect;
      cam.style.transform = `scale(${s}) translate(${-x}px, ${-y}px)`;
    }
    function spot(r) { cursor.style.transform = `translate(${r[0] + r[2] / 2}px, ${r[1] + r[3] / 2}px)`; }
    const later = (ms, fn) => timers.push(setTimeout(fn, ms));
    // Sans zoom, le curseur reste toujours affiché et va d'un bouton à l'autre
    const stop = () => { timers.forEach(clearTimeout); timers = []; if (ZOOM) cursor.hidden = true; cursor.classList.remove('tap'); };

    async function show(n, close) {
      stop();
      at = (n + screens.length) % screens.length;
      const me = at;
      await load(me);
      if (me !== at) return;
      const [front, back] = imgs;
      if (front.getAttribute('src') !== screens[me].src) {
        back.src = screens[me].src;
        await back.decode().catch(() => {});
        if (me !== at) return;
        back.classList.add('on'); front.classList.remove('on');
        imgs = [back, front];
      }
      steps.forEach((li, i) => li.classList.toggle('on', i === me));
      hot();
      if (close) aim(screens[me].focus); else aim();
      load((me + 1) % screens.length);
      plan(close);
    }
    /* La suite, si la présentation tourne */
    function plan(close) {
      stop();
      if (paused || !seen || document.hidden) return;
      const wait = until - Date.now();
      if (wait > 0) return later(wait, () => show(at + 1));
      const s = screens[at], next = screens[(at + 1) % screens.length];
      // Même page et rien à cliquer : on passe directement à l'écran suivant
      const target = s.hot || (next.nav !== s.nav || next.nav === 'more' ? nav[next.nav] : null);
      // Sans zoom, rien à lire de près : le curseur file droit au bouton suivant, sans temps mort
      const [t0, move, tap, go, idle] = ZOOM ? [4300, 200, 1200, 1500, 500] : [350, 0, 950, 1150, 1300];
      if (!close) later(700, () => aim(s.focus));
      later(t0, () => { if (target && ZOOM) { aim(); cursor.hidden = false; spot([W * 0.6, H * 0.7, 0, 0]); } });
      if (target) { later(t0 + move, () => spot(target)); later(t0 + tap, () => cursor.classList.add('tap')); }
      later(target ? t0 + go : t0 + idle, () => show(at + 1, !target));
    }
    const take = () => { until = Date.now() + REST; };

    /* Zones à cliquer : le menu de Kleaner et le bouton de l'écran affiché */
    const zone = (r, fn) => {
      const b = document.createElement('i');
      b.className = 'k-hot';
      Object.assign(b.style, { left: r[0] + 'px', top: r[1] + 'px', width: r[2] + 'px', height: r[3] + 'px' });
      b.addEventListener('click', (e) => { e.stopPropagation(); take(); fn(); });
      cam.append(b);
      return b;
    };
    Object.keys(nav).forEach((k) => zone(nav[k], () => {
      // « Plus d'outils » : un outil de plus à chaque clic
      const list = screens.map((s, i) => i).filter((i) => screens[i].nav === k);
      show(list[k === 'more' ? (list.indexOf(at) + 1) % list.length : 0]);
    }));
    let button = null;
    function hot() {
      if (button) button.remove();
      button = screens[at].hot ? zone(screens[at].hot, () => show(at + 1)) : null;
    }
    view.addEventListener('click', () => { take(); if (zoomed) { stop(); aim(); plan(); } else show(at + 1); });
    $$('[data-tour-go]').forEach((b) => b.addEventListener('click', () => { take(); show(at + Number(b.dataset.tourGo), true); }));
    play.addEventListener('click', () => { paused = !paused; until = 0; label(); if (paused) { stop(); aim(screens[at].focus); } else plan(zoomed); });
    const label = () => { play.setAttribute('aria-label', play.dataset[paused ? 'play' : 'pause']); play.classList.toggle('off', paused); };

    play.hidden = false;
    if (!ZOOM) { cursor.hidden = false; spot([W * 0.6, H * 0.7, 0, 0]); }
    label();
    hot();
    aim(still ? screens[0].focus : null);
    new ResizeObserver(() => aim(zoomed ? screens[at].focus : null)).observe(view);
    new IntersectionObserver(([e]) => { seen = e.isIntersecting; if (seen) plan(zoomed); else stop(); }, { threshold: 0.4 }).observe(view);
    document.addEventListener('visibilitychange', () => { if (document.hidden) stop(); else plan(zoomed); });
  })();

  /* ---------- Téléphone : l'ordinateur prend toute la largeur ---------- */
  (function fit() {
    const demo = $('.k-demo'), box = $('.k-hero .k-in'), small = matchMedia('(max-width: 699px)');
    // Largeur du conteneur (pas de l'ordinateur, qui dépend de --k). L'ombre à droite peut déborder un peu.
    const set = () => { if (small.matches) demo.style.setProperty('--k', Math.min(0.64, box.clientWidth / 960).toFixed(3)); else demo.style.removeProperty('--k'); };
    new ResizeObserver(set).observe(box);
    small.addEventListener('change', set);
    set();
  })();

  /* ---------- Carte du disque ---------- */
  const blocks = $$('[data-block]');
  blocks.forEach((b) => b.addEventListener('click', () => {
    press(blocks, (x) => x === b);
    $$('[data-why]').forEach((w) => w.classList.toggle('on', w.dataset.why === b.dataset.block));
  }));

  /* ---------- Installateur ou portable, simulation SmartScreen ---------- */
  const picks = $$('[data-pick]');
  picks.forEach((b) => b.addEventListener('click', () => {
    press(picks, (x) => x === b);
    $$('[data-panel]').forEach((x) => x.classList.toggle('on', x.dataset.panel === b.dataset.pick));
  }));
  const steps = $$('.ss > div');
  steps.forEach((step, n) => $('button', step).addEventListener('click', () => {
    const next = steps[(n + 1) % steps.length];
    step.hidden = true;
    next.hidden = false;
    $('button', next).focus({ preventScroll: true });
  }));

  /* ---------- Menu : partie affichée ---------- */
  const links = $$('.k-nav a');
  const spots = links.map((a) => document.getElementById(a.hash.slice(1)));
  // Questions et Avis sont côte à côte sur grand écran (même hauteur) : à égalité, celui qu'on a cliqué, sinon le premier
  let picked = -1;
  links.forEach((a, n) => a.addEventListener('click', () => { picked = n; requestAnimationFrame(here); }));
  const here = () => {
    const y = innerHeight * 0.35;
    let at = -1, top = -Infinity;
    spots.forEach((el, n) => {
      const r = el.getBoundingClientRect();
      if (r.top > y || r.bottom <= 0) return;
      const t = Math.round(r.top);
      if (t > top || (t === top && n === picked)) { at = n; top = t; }
    });
    links.forEach((a, n) => { if (n === at) a.setAttribute('aria-current', 'true'); else a.removeAttribute('aria-current'); });
  };
  let wait = 0;
  addEventListener('scroll', () => { if (!wait) wait = requestAnimationFrame(() => { wait = 0; here(); }); }, { passive: true });
  here();

  /* ---------- Parties repliées ---------- */
  // Lien direct vers la politique de signature : l'ouvrir
  const reveal = () => { if (location.hash === '#code-signing-policy') $('#code-signing-policy details').open = true; };
  addEventListener('hashchange', reveal);
  reveal();
})();
