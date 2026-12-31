/* Christmas on the Cafe Moya website: snow falling in the black header section (1 December – 6 January),
   and on the home page from 1 to 26 December a gingerbread man in a Santa hat who peeks out from behind
   the photo in the gold ring once per visit. It switches itself on and off. With reduced motion there is neither.
   The class vanoce (1. 12. – 6. 1.) and from 27 December novy-rok choose Jáňa's seasonal greeting (build.py JANA_TIPS). */
(function () {
  'use strict';

  var d = new Date(), m = d.getMonth() + 1, day = d.getDate();
  if (!(window.MOYA_VANOCE || m === 12 || (m === 1 && day <= 6))) return;
  var html = document.documentElement;
  html.classList.add('vanoce');
  if ((m === 12 && day > 26) || (m === 1 && day <= 6)) html.classList.add('novy-rok');   // Jáňa then wishes a happy new year
  if (window.matchMedia && matchMedia('(prefers-reduced-motion: reduce)').matches) return;
  var conn = navigator.connection;
  if (conn && conn.saveData) return;

  // ------------------------------------------------------------------ snow in the black header section
  function snow(hero) {
    var c = document.createElement('canvas');
    c.className = 'snih';
    c.setAttribute('aria-hidden', 'true');
    hero.insertBefore(c, hero.firstChild);
    var ctx = c.getContext('2d');
    if (!ctx) return;
    var flakes = [], w = 0, h = 0, r = 1, visible = true, last = 0;
    function resize() {
      var nw = hero.clientWidth, nh = hero.clientHeight;
      if (nw === w && nh === h) return;
      r = Math.min(window.devicePixelRatio || 1, 2);
      w = nw; h = nh;
      c.width = Math.round(w * r); c.height = Math.round(h * r);
      var n = w && h ? Math.max(24, Math.min(90, Math.round(w * h / 14000))) : 0;
      flakes = [];
      while (flakes.length < n) flakes.push(flake(true));
    }
    function flake(anywhere) {
      var s = .8 + Math.random() * 1.8;
      return {
        x: Math.random() * w, y: anywhere ? Math.random() * h : -10,
        s: s, v: 14 + s * 16 + Math.random() * 10,
        a: .35 + Math.random() * .55, f: .4 + Math.random() * .8, p: Math.random() * 6.3, k: 6 + Math.random() * 16,
        gold: Math.random() < .2
      };
    }
    function draw(ms) {
      requestAnimationFrame(draw);
      if (!visible || document.hidden || ms - last < 32) return;
      var dt = Math.min(.1, (ms - last) / 1000 || .033);
      last = ms;
      ctx.setTransform(r, 0, 0, r, 0, 0);
      ctx.clearRect(0, 0, w, h);
      var t = ms / 1000;
      for (var i = 0; i < flakes.length; i++) {
        var f = flakes[i];
        f.y += f.v * dt;
        if (f.y > h + 6) { flakes[i] = f = flake(false); }
        var x = f.x + Math.sin(t * f.f + f.p) * f.k;
        var fade = Math.min(1, (f.y + 6) / 40, (h - f.y) / 40);
        if (fade <= 0) continue;
        ctx.globalAlpha = f.a * fade;
        ctx.fillStyle = f.gold ? '#E8CB80' : '#FFFFFF';
        ctx.beginPath();
        ctx.arc(x, f.y, f.s, 0, 6.283);
        ctx.fill();
      }
    }
    resize();
    window.addEventListener('resize', resize);
    if ('IntersectionObserver' in window) {
      new IntersectionObserver(function (e) { visible = e[0].isIntersecting; if (visible) resize(); }).observe(hero);
    }
    if (!w) visible = false;
    requestAnimationFrame(draw);
  }
  [].slice.call(document.querySelectorAll('.hero, .page-hero')).forEach(snow);

  // ------------------------------------------------------------------ New Year fireworks in the home page header
  // From New Year's Eve to 3 January rockets fly up in the black header of the home page and burst behind
  // the text and the photo. The first home page view of a visit starts with a short show, then a rocket now
  // and then; nothing runs while the header is out of view. window.moyaOhnostroj() starts the show again.
  var COLORS = ['#F5D27A', '#F5D27A', '#FFE9A8', '#FFFFFF', '#FF5A5F', '#4FE39A', '#62B4FF', '#FF7AD9', '#B892FF', '#FFB347'];
  function fireworks(hero) {
    var c = document.createElement('canvas');
    c.className = 'ohnostroj';
    c.setAttribute('aria-hidden', 'true');
    hero.insertBefore(c, hero.firstChild);          // behind the snow and the content
    var ctx = c.getContext('2d');
    if (!ctx) return;
    html.classList.add('ohnostroj-on');
    var w = 0, h = 0, r = 1, visible = true, last = 0, clock = 0, next = .6, showUntil = 0, idle = 0;
    var rockets = [], sparks = [];
    function rnd(a, b) { return a + Math.random() * (b - a); }
    function pick(a) { return a[Math.floor(Math.random() * a.length)]; }
    function resize() {
      var nw = hero.clientWidth, nh = hero.clientHeight;
      if (nw === w && nh === h) return;
      r = Math.min(window.devicePixelRatio || 1, 1.5);
      w = nw; h = nh;
      c.width = Math.round(w * r); c.height = Math.round(h * r);
    }
    function launch() {
      var top = rnd(.08, .5) * h, x = rnd(.06, .94) * w, g = h * .9;
      rockets.push({ x: x, y: h + 8, px: x, py: h + 8, vx: rnd(-.05, .05) * w, vy: -Math.sqrt(2 * g * (h + 8 - top)), g: g,
                     color: pick(COLORS), kind: Math.random() });
    }
    function spark(x, y, vx, vy, color, life, drag, size, glitter) {
      sparks.push({ x: x, y: y, px: x, py: y, vx: vx, vy: vy, color: color, life: life, age: 0, drag: drag, size: size, glitter: glitter });
    }
    function burst(rk) {
      var base = Math.min(Math.max(w, 460), h * 1.4), x = rk.x, y = rk.y, kind = rk.kind, i, a, s;   // the size of a burst
      var color = rk.color, color2 = Math.random() < .4 ? pick(COLORS) : color;
      var many = sparks.length > 1200 ? .5 : 1;
      if (kind < .25) {                             // gold willow: slow, long, drooping
        for (i = Math.round(70 * many); i--;) {
          a = Math.random() * 6.283; s = base * .3 * Math.sqrt(Math.random());
          spark(x, y, Math.cos(a) * s, Math.sin(a) * s, '#F5D27A', rnd(2, 2.8), 1.5, 1.6, true);
        }
      } else if (kind < .42) {                      // ring, tilted
        var n = Math.round(56 * many), tilt = rnd(.45, 1), rot = rnd(0, 3.14), sp = base * .4;
        for (i = 0; i < n; i++) {
          a = i / n * 6.283;
          var ex = Math.cos(a) * sp, ey = Math.sin(a) * sp * tilt;
          spark(x, y, ex * Math.cos(rot) - ey * Math.sin(rot), ex * Math.sin(rot) + ey * Math.cos(rot), i % 2 ? color : color2,
                rnd(1.3, 1.7), 2.3, 1.8, false);
        }
      } else {                                      // peony: a sphere of stars
        for (i = Math.round(95 * many); i--;) {
          var u = rnd(-1, 1), ph = Math.random() * 6.283, k = Math.sqrt(1 - u * u);
          s = base * .44 * rnd(.86, 1);
          spark(x, y, k * Math.cos(ph) * s, k * Math.sin(ph) * s, Math.random() < .5 ? color : color2,
                rnd(1.1, 1.7), 2.5, 1.9, Math.random() < .3);
        }
      }
      ctx.globalCompositeOperation = 'lighter';     // the flash of the burst
      var fl = ctx.createRadialGradient(x, y, 0, x, y, base * .14);
      fl.addColorStop(0, 'rgba(255,240,200,.55)'); fl.addColorStop(1, 'rgba(255,240,200,0)');
      ctx.fillStyle = fl;
      ctx.fillRect(x - base * .14, y - base * .14, base * .28, base * .28);
    }
    function draw(ms) {
      requestAnimationFrame(draw);
      if (!visible || document.hidden) { last = 0; return; }
      var dt = last ? Math.min((ms - last) / 1000, .05) : 0;
      last = ms;
      if (!dt) return;
      clock += dt;
      if (clock >= next && w && h) {
        launch();
        if (clock < showUntil && Math.random() < .3) launch();
        next = clock + (clock < showUntil ? rnd(.25, .7) : rnd(2.2, 4.5));
      }
      ctx.setTransform(r, 0, 0, r, 0, 0);
      if (!rockets.length && !sparks.length) {      // all quiet: wipe the last faint traces
        if ((idle += dt) > 1.2) { ctx.clearRect(0, 0, w, h); idle = -1e9; }
        return;
      }
      idle = 0;
      ctx.globalCompositeOperation = 'destination-out';   // fading trails
      ctx.fillStyle = 'rgba(0,0,0,' + (1 - Math.pow(.8, dt * 60)).toFixed(3) + ')';
      ctx.fillRect(0, 0, w, h);
      ctx.globalCompositeOperation = 'lighter';
      ctx.lineCap = 'round';
      var i, p, sg = Math.min(w, h * 1.4) * .16;       // gravity for the stars
      for (i = rockets.length; i--;) {
        p = rockets[i];
        p.px = p.x; p.py = p.y;
        p.vy += p.g * dt; p.x += p.vx * dt; p.y += p.vy * dt;
        spark(p.x, p.y, rnd(-12, 12), rnd(10, 40), '#FFC979', rnd(.25, .5), 3, 1.2, false);   // the sparkling tail
        ctx.globalAlpha = 1;
        ctx.strokeStyle = '#FFF3D6';
        ctx.lineWidth = 2;
        ctx.beginPath(); ctx.moveTo(p.px, p.py); ctx.lineTo(p.x, p.y); ctx.stroke();
        if (p.vy >= -h * .05) { burst(p); rockets.splice(i, 1); }
      }
      for (i = sparks.length; i--;) {
        p = sparks[i];
        p.age += dt;
        if (p.age >= p.life) { sparks.splice(i, 1); continue; }
        var f = Math.exp(-p.drag * dt);
        p.px = p.x; p.py = p.y;
        p.vx *= f; p.vy = p.vy * f + sg * dt;
        p.x += p.vx * dt; p.y += p.vy * dt;
        var al = 1 - Math.pow(p.age / p.life, 2);
        if (p.glitter && p.age > p.life * .55 && Math.random() < .5) al *= .2;
        ctx.globalAlpha = al;
        ctx.strokeStyle = p.color;
        ctx.lineWidth = p.size;
        ctx.beginPath(); ctx.moveTo(p.px, p.py); ctx.lineTo(p.x, p.y); ctx.stroke();
      }
      ctx.globalAlpha = 1;
    }
    function show() { showUntil = clock + 9; next = Math.min(next, clock + .3); }
    window.moyaOhnostroj = show;
    if (!store('moya-ohnostroj')) { store('moya-ohnostroj', '1'); showUntil = 9.6; }
    resize();
    window.addEventListener('resize', resize);
    if ('IntersectionObserver' in window) {
      new IntersectionObserver(function (e) { visible = e[0].isIntersecting; if (visible) resize(); }).observe(hero);
    }
    if (!w) visible = false;
    requestAnimationFrame(draw);
  }
  var home = document.querySelector('.hero');
  if (home && (window.MOYA_OHNOSTROJ || (m === 12 && day === 31) || (m === 1 && day <= 3))) fireworks(home);

  // ------------------------------------------------------------------ a gingerbread man peeks out from behind the photo
  // Home page only, once per visit: when the photo in the gold ring is in view, he leans out from behind it
  // at the top right, sways, wishes a merry Christmas (data-pernicek of the ring) and hides again.
  // He does not start while Jáňa's bubble is open, and she waits for him (event moya:pernicek).
  // window.moyaPernicek() plays it again (for testing).
  var GINGER_MS = 5600;                             // the length of the animations in styles.css
  function store(k, v) {
    try {
      if (v === undefined) return sessionStorage.getItem(k);
      sessionStorage.setItem(k, v);
    } catch (e) {}
    return null;
  }
  function gingerbread(ring, photo) {
    var box = document.createElement('span');
    box.className = 'pernicek';
    box.setAttribute('aria-hidden', 'true');
    var img = document.createElement('img');
    img.alt = '';
    img.width = 341;
    img.height = 482;
    img.decoding = 'async';
    box.appendChild(img);
    box.addEventListener('animationend', function (e) { if (e.target === box) ring.classList.remove('pernicek-ven'); });
    var text = ring.getAttribute('data-pernicek'), bubble = null;
    if (text) {
      bubble = document.createElement('span');
      bubble.className = 'pernicek-rec';
      bubble.setAttribute('aria-hidden', 'true');
      bubble.textContent = text.replace(/(^|\s)([AaIiKkOoSsUuVvZz]) /g, '$1$2\u00a0');   // a one-letter word stays with the next one
    }
    var ready = null;
    function load() {
      if (!ready) {
        img.src = window.MOYA_PERNICEK || '/assets/foto/pernicek-cepice.webp';
        ring.insertBefore(box, photo);              // under the photo: it hides his lower half
        if (bubble) ring.appendChild(bubble);       // the speech bubble above everything
        ready = Promise.all([
          img.decode ? img.decode() : new Promise(function (ok, ko) { img.onload = ok; img.onerror = ko; }),
          photo.complete && photo.naturalWidth ? null : new Promise(function (ok) { photo.addEventListener('load', ok); })
        ]);
      }
      return ready;
    }
    function play() {
      return load().then(function () {
        ring.classList.remove('pernicek-ven');
        void ring.offsetWidth;                      // start the animation again
        ring.classList.add('pernicek-ven');
        try { document.dispatchEvent(new CustomEvent('moya:pernicek', { detail: { ms: GINGER_MS } })); } catch (e) {}
      });
    }
    function janaSpeaking() {
      var b = document.querySelector('.jana-bub');
      return !!(b && !b.hidden && b.getClientRects().length);
    }
    window.moyaPernicek = play;
    if (store('moya-pernicek') || !('IntersectionObserver' in window)) return;
    var timer = 0, seen = false;
    function arm() {
      clearTimeout(timer);
      timer = setTimeout(function () {
        if (!seen) return;
        if (janaSpeaking()) { arm(); return; }      // after her bubble closes
        if (document.hidden) {                      // a tab opened in the background: wait until it is looked at
          document.addEventListener('visibilitychange', function back() {
            if (document.hidden) return;
            document.removeEventListener('visibilitychange', back);
            arm();
          });
          return;
        }
        io.disconnect();
        store('moya-pernicek', '1');
        play().catch(function () {});
      }, 1400);
    }
    var io = new IntersectionObserver(function (e) {
      seen = e[e.length - 1].isIntersecting;
      if (seen) arm(); else clearTimeout(timer);
    }, { threshold: .6 });
    load().then(function () { io.observe(ring); }).catch(function () {});
  }
  // he wishes a merry Christmas, so he comes only until 26 December (the snow stays until 6 January)
  var ring = document.querySelector('.hero .ring'), photo = ring && ring.querySelector('img');
  if (photo && (window.MOYA_VANOCE || (m === 12 && day <= 26))) gingerbread(ring, photo);
})();
