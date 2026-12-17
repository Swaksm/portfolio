/* =========================================================
 *  swaks.org — page de Kleaner : démo dans l'ordinateur, carte du disque, jeu, choix de version,
 *  simulation de l'avertissement Windows. Sans ce fichier, tous les textes restent lisibles.
 *  Le modèle 3D (laptop3d.js + three.min.js) n'est chargé que sur grand écran, après la page.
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
    if (view === 'ferme' || view === 'cote') look('face');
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

  /* ---------- Supprimer ou garder ---------- */
  const kq = (k) => $(`[data-kq="${k}"]`);
  const files = $$('.k-quiz li');
  const ask = $('.kq-ask');
  let at = 0, score = 0;
  function drawQuiz() {
    files.forEach((li, n) => li.classList.toggle('on', n === at));
    kq('n').textContent = fill(T.quiz_n, { n: at + 1, t: files.length });
    kq('score').textContent = fill(T.quiz_score, { n: score });
  }
  function answer(a) {
    const li = files[at], ok = li.dataset.answer === a;
    if (ok) score++;
    $('strong', li).textContent = ok ? T.right : T.wrong;
    li.classList.add('told');
    ask.hidden = true;
    kq('next').hidden = false;
    kq('next').textContent = at === files.length - 1 ? T.again : T.next;
    drawQuiz();
    kq('next').focus({ preventScroll: true });
  }
  kq('delete').addEventListener('click', () => answer('delete'));
  kq('keep').addEventListener('click', () => answer('keep'));
  kq('next').addEventListener('click', () => {
    if (at === files.length - 1) { at = score = 0; files.forEach((li) => li.classList.remove('told')); } else at++;
    ask.hidden = false;
    kq('next').hidden = true;
    drawQuiz();
    kq('delete').focus({ preventScroll: true });
  });
  drawQuiz();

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

  /* ---------- Ordinateur 3D ---------- */
  const stage = $('.k-stage'), canvas = $('canvas', stage), lid = $('.k-lid', stage), views = $$('[data-view]');
  const wide = matchMedia('(min-width: 700px)');
  const POSES = { face: { ry: 0, el: 0.2, op: 1 }, quart: { ry: -0.3, el: 0.24, op: 1 }, cote: { ry: -1.05, el: 0.3, op: 1 }, ferme: { ry: 2.75, el: 0.55, op: 0 } };
  let pc = null, loading = false, view = '';
  function look(name) {
    if (!pc) return;
    view = name;
    if (POSES[name]) pc.pose(POSES[name]);
    press(views, (b) => b.dataset.view === name);
  }
  views.forEach((b) => b.addEventListener('click', () => look(b.dataset.view)));

  const script = (src) => new Promise((ok, ko) => {
    const s = document.createElement('script');
    s.src = src; s.onload = ok; s.onerror = ko;
    document.head.appendChild(s);
  });
  function webgl() {
    try {
      const c = document.createElement('canvas'), gl = c.getContext('webgl2') || c.getContext('webgl');
      if (gl) { const x = gl.getExtension('WEBGL_lose_context'); if (x) x.loseContext(); }
      return !!gl;
    } catch (e) { return false; }
  }
  function flat() {
    stage.classList.remove('is-3d');
    canvas.hidden = true;
    ['transform', 'visibility', 'opacity'].forEach((k) => { lid.style[k] = ''; });
  }
  async function start() {
    if (loading) return;
    if (!wide.matches) { if (pc) { pc.pause(true); flat(); } return; }
    if (!pc) {
      const net = navigator.connection;
      loading = true;
      const why = net && net.saveData ? 'data' : webgl() ? '' : 'webgl';
      if (why) { stage.dataset.flat = why; return; } // dessin plat gardé, raison lisible dans la page
      try {
        const [, , svg] = await Promise.all([script(stage.dataset.three), script(stage.dataset.laptop), fetch(stage.dataset.logo).then((r) => r.text())]);
        if (document.fonts) await document.fonts.load('600 30px Outfit');
        canvas.hidden = false;
        stage.classList.add('is-3d');
        pc = window.Laptop3D(stage, canvas, lid, { pw: 1000, ph: 600, logo: [...svg.matchAll(/\sd="([^"]+)"/g)].map((m) => m[1]), onMove: () => look('') });
      } catch (e) { stage.dataset.flat = 'error ' + e; flat(); return; } // échec : dessin plat, pas de nouvel essai
      loading = false;
      if (!wide.matches) return start();
      setTimeout(() => look('quart'), 350); // s'ouvre à l'arrivée
      return;
    }
    canvas.hidden = false;
    stage.classList.add('is-3d');
    pc.pause(false);
    look(view || 'quart');
  }
  wide.addEventListener('change', start);
  // Après le chargement, quand l'ordinateur approche de l'écran
  const arm = () => new IntersectionObserver((en, io) => {
    if (en.some((x) => x.isIntersecting)) { io.disconnect(); if (window.requestIdleCallback) requestIdleCallback(start, { timeout: 1200 }); else start(); }
  }, { rootMargin: '300px' }).observe(stage);
  if (document.readyState === 'complete') arm(); else addEventListener('load', arm);
})();
