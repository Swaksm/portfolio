/* Ordinateur portable 3D : un élément HTML reste affiché (et cliquable) sur l'écran. */
window.Laptop3D = function (stage, canvas, screen, opt) {
  var T = window.THREE, W = 3.2, D = 2.02, LH = 2.0, SW = 3.0, SH = 1.8, SY = 0.12;
  var PW = opt.pw || 1000, PH = opt.ph || 600;
  if (T.ColorManagement) { T.ColorManagement.legacyMode = false; T.ColorManagement.enabled = true; }
  var r = new T.WebGLRenderer({ canvas: canvas, alpha: true, antialias: true });
  r.outputEncoding = T.sRGBEncoding; r.toneMapping = T.ACESFilmicToneMapping; r.toneMappingExposure = 1.05;
  r.shadowMap.enabled = true; r.shadowMap.type = T.PCFSoftShadowMap;
  var sc = new T.Scene(), cam = new T.PerspectiveCamera(15, 1.6, 0.1, 60);

  // Reflets : petite pièce avec des panneaux lumineux
  var room = new T.Scene();
  room.add(new T.Mesh(new T.BoxGeometry(12, 8, 12), new T.MeshBasicMaterial({ color: 0x6e665c, side: T.BackSide })));
  [[0, 3.9, 0, 6, .1, 3, 3.2], [-5.9, 1, 1, .1, 4, 3, 2.4], [5.9, 1.5, -1, .1, 3, 5, 1.4], [0, 1, 5.9, 5, 2, .1, .9]].forEach(function (b) {
    var m = new T.Mesh(new T.BoxGeometry(b[3], b[4], b[5]), new T.MeshBasicMaterial({ color: new T.Color(b[6], b[6] * .96, b[6] * .9) }));
    m.position.set(b[0], b[1], b[2]); room.add(m);
  });
  var pm = new T.PMREMGenerator(r); sc.environment = pm.fromScene(room, 0.03).texture;
  var sun = new T.DirectionalLight(0xfff3e2, 1.25); sun.position.set(-1.7, 6.2, 2.9); sun.castShadow = true;
  sun.shadow.mapSize.set(2048, 2048); sun.shadow.radius = 7; sun.shadow.bias = -0.0004; sun.shadow.normalBias = 0.01;
  var sh = sun.shadow.camera; sh.left = -4.2; sh.right = 4.2; sh.top = 4.2; sh.bottom = -4.2; sh.far = 20; sc.add(sun); sc.add(new T.HemisphereLight(0xffffff, 0x8a7a66, .45));

  var alu = new T.MeshStandardMaterial({ color: 0xe0d7c8, metalness: .85, roughness: .36 });
  var edge = new T.MeshStandardMaterial({ color: 0xf2ecdf, metalness: .9, roughness: .22 });
  var dark = new T.MeshLambertMaterial({ color: 0x0f0d0b });
  var keyM = new T.MeshLambertMaterial({ color: 0x2f2a25 });
  var keyP = new T.MeshLambertMaterial({ color: 0xc27db0 });

  function rr(w, h, q) {
    var s = new T.Shape(), x = -w / 2, y = -h / 2;
    s.moveTo(x + q, y); s.lineTo(x + w - q, y); s.absarc(x + w - q, y + q, q, -Math.PI / 2, 0);
    s.lineTo(x + w, y + h - q); s.absarc(x + w - q, y + h - q, q, 0, Math.PI / 2);
    s.lineTo(x + q, y + h); s.absarc(x + q, y + h - q, q, Math.PI / 2, Math.PI);
    s.lineTo(x, y + q); s.absarc(x + q, y + q, q, Math.PI, Math.PI * 1.5); return s;
  }
  // Plaque arrondie : épaisseur t, de z=0 à z=t
  function slab(w, h, q, t, b, seg) {
    var g = new T.ExtrudeGeometry(rr(w - 2 * b, h - 2 * b, Math.max(q - b, .001)), { depth: t - 2 * b, bevelEnabled: true, bevelSize: b, bevelThickness: b, bevelSegments: seg || 3, curveSegments: seg ? 4 : 14 });
    g.translate(0, 0, b); return g;
  }
  function add(p, g, m, x, y, z, flat) {
    var o = new T.Mesh(g, m); if (flat) o.rotation.x = -Math.PI / 2; o.position.set(x, y, z); o.castShadow = o.receiveShadow = true; p.add(o); return o;
  }
  var pc = new T.Group(); sc.add(pc);
  // Châssis
  add(pc, slab(W, D, .15, .1, .022), [alu, edge], 0, .02, 0, 1);
  [[-1.3, .8], [1.3, .8], [-1.3, -.8], [1.3, -.8]].forEach(function (p) { add(pc, new T.CylinderGeometry(.07, .07, .03, 20), dark, p[0], .012, p[1]); });
  // Clavier AZERTY
  var rows = [
    [['esc', 1]].concat('F1 F2 F3 F4 F5 F6 F7 F8 F9 F10 F11 F12'.split(' ').map(function (k) { return [k, 1]; }), [['Suppr', 2]]),
    '² & é " \' ( - è _ ç à ) ='.split(' ').map(function (k) { return [k, 1]; }).concat([['←', 2]]),
    [['tab', 1.5]].concat('A Z E R T Y U I O P ^ $'.split(' ').map(function (k) { return [k, 1]; }), [['*', 1.5]]),
    [['verr', 1.75]].concat('Q S D F G H J K L M ù'.split(' ').map(function (k) { return [k, 1]; }), [['entrée', 2.25]]),
    [['maj', 1.25]].concat('< W X C V B N , ; : !'.split(' ').map(function (k) { return [k, 1]; }), [['maj', 2.75]]),
    [['ctrl', 1.25], ['fn', 1], ['win', 1.25], ['alt', 1.25], ['', 5.5], ['alt', 1.25], ['ctrl', 1.25], ['◄', .75], ['▲▼', .75], ['►', .75]]
  ];
  var U = .184, G = .022, KX = -U * 7.5, KZ = -.82, hs = [.11, .172, .172, .172, .172, .172], geos = {};
  var kw = U * 15 + .05, kh = hs.reduce(function (a, b) { return a + b; }, 0) + .05;
  add(pc, slab(kw, kh, .05, .012, .004), dark, 0, .111, KZ + kh / 2 - .025, 1);
  var tc = document.createElement('canvas'); tc.width = 2048; tc.height = Math.round(2048 * kh / kw);
  var c = tc.getContext('2d'), px = 2048 / kw; c.fillStyle = '#e6ddcf'; c.textAlign = 'center'; c.textBaseline = 'middle';
  var z = KZ;
  rows.forEach(function (row, i) {
    var x = KX, h = hs[i];
    row.forEach(function (k) {
      var w = k[1] * U, id = k[1] + '/' + h;
      geos[id] = geos[id] || slab(w - G, h - G, .022, .03, .008, 2);
      var pink = k[0] === 'Suppr';
      add(pc, geos[id], pink ? keyP : keyM, x + w / 2, .117, z + h / 2, 1);
      c.fillStyle = pink ? '#1c1917' : '#e6ddcf';
      c.font = '600 ' + (k[0].length > 1 ? (i ? 30 : 27) : 46) + 'px Outfit, system-ui, sans-serif';
      c.fillText(k[0], (x + w / 2 + kw / 2) * px, (z + h / 2 - KZ + .025) * px);
      x += w;
    });
    z += h;
  });
  var tx = new T.CanvasTexture(tc); tx.encoding = T.sRGBEncoding; tx.anisotropy = 8;
  var lg = add(pc, new T.PlaneGeometry(kw, kh), new T.MeshBasicMaterial({ map: tx, transparent: true, toneMapped: false, depthWrite: false }), 0, .1478, KZ + kh / 2 - .025, 1);
  lg.castShadow = lg.receiveShadow = false;
  // Pavé tactile
  add(pc, slab(1.06, .62, .05, .006, .002), new T.MeshStandardMaterial({ color: 0xd0c5b3, metalness: .7, roughness: .3 }), 0, .118, .6, 1);
  // Charnière
  var hg = add(pc, new T.CylinderGeometry(.045, .045, W * .72, 28), dark, 0, .125, -D / 2 + .035); hg.rotation.z = Math.PI / 2;
  // Capot
  var lid = new T.Group(); lid.position.set(0, .152, -D / 2 + .035); pc.add(lid);
  add(lid, slab(W, LH, .13, .05, .014), [alu, edge], 0, LH / 2, -.05);
  add(lid, slab(W - .05, LH - .05, .11, .006, .002), dark, 0, LH / 2, -.001);
  var scr = add(lid, new T.PlaneGeometry(SW, SH), new T.MeshBasicMaterial({ color: 0x171412, toneMapped: false }), 0, SY + SH / 2 - .01, .0065); scr.castShadow = false;
  add(lid, new T.CircleGeometry(.012, 20), new T.MeshStandardMaterial({ color: 0x39465c, roughness: .1, metalness: .6 }), 0, LH - .05, .0066);
  // Logo au dos
  if (opt.logo && window.Path2D) {
    var lc = document.createElement('canvas'); lc.width = lc.height = 512; var k = lc.getContext('2d');
    k.scale(512 / 1250, 512 / 1250); k.translate(-400, -380); k.translate(0, 2048); k.scale(.1, -.1); k.fillStyle = '#935683';
    opt.logo.forEach(function (d) { k.fill(new Path2D(d)); });
    var lt = new T.CanvasTexture(lc); lt.encoding = T.sRGBEncoding; lt.anisotropy = 8;
    var lo = add(lid, new T.PlaneGeometry(.62, .62), new T.MeshStandardMaterial({ map: lt, transparent: true, roughness: .35, metalness: .3 }), 0, LH / 2, -.0515);
    lo.rotation.y = Math.PI; lo.castShadow = false;
  }
  var gnd = new T.Mesh(new T.PlaneGeometry(14, 14), new T.ShadowMaterial({ opacity: .3, color: 0x2a1c10 })); gnd.rotation.x = -Math.PI / 2; gnd.receiveShadow = true; sc.add(gnd);

  // Poses : ry = rotation, el = hauteur de la caméra, op = ouverture du capot (0 fermé, 1 ouvert)
  var cur = { ry: -.75, el: .5, op: 0 }, tg = { ry: -.75, el: .5, op: 0 }, raf = 0, dead = false, off = false, last = 0, cw = 0, ch = 0;
  var mq = window.matchMedia ? matchMedia('(prefers-reduced-motion: reduce)') : { matches: false };
  var v = new T.Vector3();
  function homography(p) { // rectangle PW x PH vers 4 points : hg, hd, bd, bg
    var dx1 = p[1].x - p[2].x, dx2 = p[3].x - p[2].x, dx3 = p[0].x - p[1].x + p[2].x - p[3].x;
    var dy1 = p[1].y - p[2].y, dy2 = p[3].y - p[2].y, dy3 = p[0].y - p[1].y + p[2].y - p[3].y, q = dx1 * dy2 - dx2 * dy1;
    var g = (dx3 * dy2 - dx2 * dy3) / q, h = (dx1 * dy3 - dx3 * dy1) / q;
    return [(p[1].x - p[0].x + g * p[1].x) / PW, (p[1].y - p[0].y + g * p[1].y) / PW, 0, g / PW,
      (p[3].x - p[0].x + h * p[3].x) / PH, (p[3].y - p[0].y + h * p[3].y) / PH, 0, h / PH, 0, 0, 1, 0, p[0].x, p[0].y, 0, 1];
  }
  function draw() {
    var w = stage.clientWidth, h = stage.clientHeight; if (!w || !h) return;
    if (w !== cw || h !== ch) { cw = w; ch = h; r.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2)); r.setSize(w, h, false); cam.aspect = w / h; }
    pc.rotation.y = cur.ry; lid.rotation.x = Math.PI / 2 * (1 - cur.op) - .2 * cur.op;
    var a = Math.abs(Math.sin(cur.ry)), need = 4.25 + a * 1.5, dist = need / cam.aspect / 2 / Math.tan(7.5 * Math.PI / 180) * Math.max(1, cam.aspect / 1.62);
    var ty = .2 + .73 * cur.op;
    cam.position.set(0, ty + Math.sin(cur.el) * dist, Math.cos(cur.el) * dist); cam.lookAt(0, ty, 0); cam.updateProjectionMatrix();
    r.render(sc, cam);
    var P = [[-1, 1], [1, 1], [1, -1], [-1, -1]].map(function (q) {
      v.set(q[0] * SW / 2, SY + SH / 2 - .01 + q[1] * SH / 2, .007); lid.localToWorld(v); v.project(cam);
      return { x: (v.x + 1) / 2 * w, y: (1 - v.y) / 2 * h };
    });
    var area = (P[1].x - P[0].x) * (P[3].y - P[0].y) - (P[1].y - P[0].y) * (P[3].x - P[0].x);
    var on = area > w * h * .02 && cur.op > .3;
    screen.style.visibility = on ? 'visible' : 'hidden'; screen.style.opacity = Math.max(0, Math.min(1, (cur.op - .35) * 2.5));
    if (on) screen.style.transform = 'matrix3d(' + homography(P).map(function (n) { return n.toFixed(9); }).join(',') + ')';
  }
  function tick(t) {
    raf = 0; if (dead || off) return;
    var dt = Math.min((t - last) / 1000, .05); last = t; var f = 1 - Math.exp(-dt * 4.2), go = false;
    ['ry', 'el', 'op'].forEach(function (n) { var d = tg[n] - cur[n]; if (Math.abs(d) < .0006 || mq.matches) cur[n] = tg[n]; else { cur[n] += d * f; go = true; } });
    draw(); if (go) raf = requestAnimationFrame(tick);
  }
  function kick() { if (!raf && !dead && !off) { last = performance.now(); raf = requestAnimationFrame(tick); } }
  function pose(p) { for (var n in p) tg[n] = p[n]; kick(); }
  // Glisser pour tourner
  var drag = null;
  function down(e) { drag = { x: e.clientX, y: e.clientY, ry: tg.ry, el: tg.el }; canvas.setPointerCapture && canvas.setPointerCapture(e.pointerId); canvas.style.cursor = 'grabbing'; }
  function move(e) {
    if (!drag) return;
    pose({ ry: Math.max(-3.2, Math.min(3.2, drag.ry + (e.clientX - drag.x) * .006)), el: Math.max(.05, Math.min(1.1, drag.el + (e.clientY - drag.y) * .003)) });
    opt.onMove && opt.onMove();
  }
  function up() { drag = null; canvas.style.cursor = 'grab'; }
  canvas.style.cursor = 'grab'; canvas.style.touchAction = 'pan-y';
  canvas.addEventListener('pointerdown', down); canvas.addEventListener('pointermove', move);
  canvas.addEventListener('pointerup', up); canvas.addEventListener('pointercancel', up);
  var ro = window.ResizeObserver ? new ResizeObserver(kick) : null; if (ro) ro.observe(stage);
  if (document.fonts && document.fonts.ready) document.fonts.ready.then(function () { kick(); });
  kick();
  return {
    pause: function (x) { off = x; if (!x) kick(); },
    pose: pose, jump: function (p) { for (var n in p) tg[n] = cur[n] = p[n]; draw(); },
    destroy: function () { dead = true; cancelAnimationFrame(raf); if (ro) ro.disconnect(); canvas.removeEventListener('pointerdown', down); canvas.removeEventListener('pointermove', move); canvas.removeEventListener('pointerup', up); canvas.removeEventListener('pointercancel', up); pm.dispose(); r.dispose(); }
  };
};
