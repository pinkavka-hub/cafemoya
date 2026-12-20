/* Christmas on the Cafe Moya website: snow falling in the black header section, and a gingerbread
   man carrying a Christmas tree who runs across the screen once per visit (Jáňa waves at him).
   It switches itself on from 1 December to 6 January. With reduced motion there is no snow or running. */
(function () {
  'use strict';

  var d = new Date(), m = d.getMonth() + 1, day = d.getDate();
  if (!(window.MOYA_VANOCE || m === 12 || (m === 1 && day <= 6))) return;
  var html = document.documentElement;
  html.classList.add('vanoce');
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

  // ------------------------------------------------------------------ a gingerbread man with a Christmas tree
  var SVG = '<svg viewBox="0 0 120 132" aria-hidden="true" focusable="false">' +
    '<ellipse cx="66" cy="127" rx="34" ry="4" fill="rgba(0,0,0,.18)"/>' +
    // legs (behind the body): outline, fill, icing at the ankle
    '<g class="noha"><path d="M57 84 L52 116" stroke="#7A3F17" stroke-width="17" stroke-linecap="round"/>' +
    '<path d="M57 84 L52 116" stroke="#C8803F" stroke-width="12" stroke-linecap="round"/>' +
    '<path d="M46 110 l3 3 l3 -3 l3 3 l3 -3" fill="none" stroke="#fff" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></g>' +
    '<g class="noha"><path d="M77 84 L82 116" stroke="#7A3F17" stroke-width="17" stroke-linecap="round"/>' +
    '<path d="M77 84 L82 116" stroke="#C8803F" stroke-width="12" stroke-linecap="round"/>' +
    '<path d="M76 110 l3 3 l3 -3 l3 3 l3 -3" fill="none" stroke="#fff" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></g>' +
    '<g class="telo">' +
    // the arm swinging back (behind the body)
    '<g class="ruka"><path d="M84 58 L104 46" stroke="#7A3F17" stroke-width="16" stroke-linecap="round"/>' +
    '<path d="M84 58 L104 46" stroke="#C8803F" stroke-width="11" stroke-linecap="round"/>' +
    '<path d="M97 45 l2 4 l3 -3 l2 4" fill="none" stroke="#fff" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></g>' +
    // body and head: one outline, then the fill on top
    '<g stroke="#7A3F17" stroke-width="5" fill="#7A3F17"><rect x="52" y="46" width="34" height="46" rx="15"/><circle cx="69" cy="29" r="17"/>' +
    '<path d="M55 59 L39 69" stroke-width="16" stroke-linecap="round"/></g>' +
    '<g fill="#C8803F"><rect x="52" y="46" width="34" height="46" rx="15"/><circle cx="69" cy="29" r="17"/>' +
    '<path d="M55 59 L39 69" stroke="#C8803F" stroke-width="11" stroke-linecap="round"/></g>' +
    // face: chocolate eyes, icing smile, cheeks
    '<circle cx="63" cy="26" r="2.6" fill="#3B1E0E"/><circle cx="75" cy="26" r="2.6" fill="#3B1E0E"/>' +
    '<circle cx="63.8" cy="25.2" r=".8" fill="#fff"/><circle cx="75.8" cy="25.2" r=".8" fill="#fff"/>' +
    '<circle cx="58" cy="33" r="2.8" fill="#E8907F" opacity=".75"/><circle cx="80" cy="33" r="2.8" fill="#E8907F" opacity=".75"/>' +
    '<path d="M62 34 Q69 41 76 34" fill="none" stroke="#fff" stroke-width="2.2" stroke-linecap="round"/>' +
    '<path d="M57 13 Q69 7 81 13" fill="none" stroke="#fff" stroke-width="2" stroke-linecap="round"/>' +
    // candy buttons
    '<circle cx="69" cy="58" r="3.4" fill="#C8302F" stroke="#fff" stroke-width="1.2"/>' +
    '<circle cx="69" cy="69" r="3.4" fill="#D9B45A" stroke="#fff" stroke-width="1.2"/>' +
    '<circle cx="69" cy="80" r="3.4" fill="#C8302F" stroke="#fff" stroke-width="1.2"/>' +
    // the Christmas tree, held in front
    '<g class="stromek">' +
    '<rect x="20" y="80" width="9" height="13" rx="2" fill="#7A4A22"/>' +
    '<path d="M24.5 50 L1 83 L48 83 Z M24.5 36 L5 64 L44 64 Z M24.5 22 L9 46 L40 46 Z" fill="#2E7D45" stroke="#1D5530" stroke-width="2" stroke-linejoin="round"/>' +
    '<path d="M9 62 Q25 70 41 60 M5 80 Q25 88 45 79" fill="none" stroke="#E8CB80" stroke-width="1.6" stroke-linecap="round"/>' +
    '<circle cx="17" cy="56" r="2.8" fill="#C8302F"/><circle cx="31" cy="42" r="2.6" fill="#D9B45A"/>' +
    '<circle cx="33" cy="73" r="2.8" fill="#D9B45A"/><circle cx="13" cy="76" r="2.6" fill="#C8302F"/><circle cx="27" cy="59" r="2.4" fill="#fff"/>' +
    '<path d="M24.5 9 l2.6 5.4 5.9 .9 -4.3 4.1 1 5.9 -5.2 -2.8 -5.2 2.8 1 -5.9 -4.3 -4.1 5.9 -.9 z" fill="#D9B45A" stroke="#8A6919" stroke-width="1" stroke-linejoin="round"/>' +
    '</g>' +
    // the hand that holds the tree (in front of it)
    '<circle cx="39" cy="69" r="7" fill="#C8803F" stroke="#7A3F17" stroke-width="2.5"/>' +
    '<path d="M35 64 l2 4 l3 -3 l2 4" fill="none" stroke="#fff" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>' +
    '</g></svg>';

  function run() {
    try { if (sessionStorage.getItem('pernicek')) return; sessionStorage.setItem('pernicek', '1'); } catch (e) {}
    var el = document.createElement('div');
    el.className = 'pernicek';
    el.innerHTML = SVG;
    document.body.appendChild(el);
    setTimeout(function () {
      try { document.dispatchEvent(new CustomEvent('moya:pernicek')); } catch (e) {}   // Jáňa waves at him
    }, 500);
    el.addEventListener('animationend', function (e) { if (e.target === el) el.parentNode.removeChild(el); });
  }

  function later() { setTimeout(run, window.MOYA_PREVIEW ? 6000 : 14000); }
  if (document.readyState === 'complete') later();
  else window.addEventListener('load', later);
})();
