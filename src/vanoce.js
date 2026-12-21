/* Christmas on the Cafe Moya website: snow falling in the black header section.
   It switches itself on from 1 December to 6 January. With reduced motion there is no snow. */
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
})();
