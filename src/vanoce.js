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
