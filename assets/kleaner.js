/* =========================================================
 *  swaks.org — page de Kleaner : démo dans l'ordinateur, carte du disque, choix de version,
 *  simulation de l'avertissement Windows. Sans ce fichier, tous les textes restent lisibles.
 * ========================================================= */
(function () {
  'use strict';
  const page = document.querySelector('[data-kl]');
  if (!page) return;
  const T = JSON.parse(page.dataset.kl);
  const $ = (s, el) => (el || page).querySelector(s);
  const $$ = (s, el) => [...(el || page).querySelectorAll(s)];
  const num = (n) => n.toLocaleString(T.lang, { minimumFractionDigits: 1, maximumFractionDigits: 1 });
  const fill = (s, v) => s.replace(/\{(\w+)\}/g, (_, k) => v[k]);
  const press = (list, on) => list.forEach((b) => b.setAttribute('aria-pressed', String(on(b))));

  /* ---------- Démo : écrans ---------- */
  const go = $$('[data-go]').filter((b) => !b.classList.contains('kd-line'));
  function show(name) {
    $$('[data-screen]').forEach((s) => { s.hidden = s.dataset.screen !== name; });
    press(go, (b) => b.dataset.go === name);
  }
  $$('[data-go]').forEach((b) => b.addEventListener('click', () => show(b.dataset.go)));
  $$('.kd-file').forEach((b) => b.addEventListener('click', () => {
    const open = b.getAttribute('aria-expanded') !== 'true';
    $$('.kd-file').forEach((x) => { x.setAttribute('aria-expanded', 'false'); x.nextElementSibling.hidden = true; });
    b.setAttribute('aria-expanded', String(open));
    b.nextElementSibling.hidden = !open;
  }));

  /* ---------- Démo : nettoyage ---------- */
  const kd = (k) => $(`[data-kd="${k}"]`);
  const boxes = $$('[data-cat]');
  const size = (b) => Number(b.dataset.size);
  let freed = 0;
  function drawClean() {
    const sel = boxes.filter((b) => b.checked).reduce((n, b) => n + size(b), 0);
    const left = boxes.filter((b) => !b.disabled).reduce((n, b) => n + size(b), 0);
    boxes.forEach((b) => {
      const ring = $(`[data-ring="${b.dataset.cat}"]`);
      ring.classList.toggle('sel', b.checked);
      ring.classList.toggle('done', b.disabled);
      $(`[data-size-of="${b.dataset.cat}"]`).textContent = num(b.disabled ? 0 : size(b)) + ' ' + T.gb;
    });
    kd('ring-label').textContent = sel ? T.selection : T.recoverable;
    kd('ring-value').textContent = num(sel || left) + ' ' + T.gb;
    kd('run').textContent = sel ? fill(T.run, { n: num(sel) }) : T.tick;
    kd('run').hidden = !left;
    const free = T.free + freed, used = (T.total - free) / T.total * 100;
    kd('C-free').textContent = fill(T.free_of, { free: num(free), total: T.total });
    kd('C-used').textContent = fill(T.used, { n: Math.round(used) });
    kd('C-bar').style.width = used + '%';
    kd('msg').textContent = freed ? fill(T.freed, { n: num(freed), free: num(free) }) : T.nothing;
    kd('msg').classList.toggle('ok', freed > 0);
  }
  const tickAll = () => { boxes.forEach((b) => { b.checked = !b.disabled; }); drawClean(); };
  boxes.forEach((b) => b.addEventListener('change', drawClean));
  kd('safe').addEventListener('click', () => { show('clean'); tickAll(); });
  kd('run').addEventListener('click', () => {
    const sel = boxes.filter((b) => b.checked);
    if (!sel.length) return tickAll();
    sel.forEach((b) => { freed += size(b); b.checked = false; b.disabled = true; });
    drawClean();
    if (kd('run').hidden) kd('reset').focus({ preventScroll: true });
  });
  kd('reset').addEventListener('click', () => {
    freed = 0;
    boxes.forEach((b) => { b.checked = b.disabled = false; });
    drawClean();
  });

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
  const here = () => {
    const y = innerHeight * 0.35;
    let at = -1;
    spots.forEach((el, n) => { if (el.getBoundingClientRect().top <= y && el.getBoundingClientRect().bottom > 0) at = n; });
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
