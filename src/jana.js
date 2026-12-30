/* Jáňa – an animated character in the bottom-right corner of the Cafe Moya website.
   Four images (hands on hips, waving low and high, thinking) are deformed in WebGL:
   breathing, swaying, blinking, a head tilt, waving and thinking. It loads only after the page,
   respects reduced motion and Save-Data, and steps aside from the cookie bar and the order bar.
   Small screens show her head and shoulders in a round icon. Where the window has room beside the
   content, she stands there as a whole figure (at most a fifth of the window height); closing her
   bubble puts her back into the round icon for the rest of the visit.
   Landmark coordinates are in pixels of the original images (1728 × 2304). */
(function () {
  'use strict';

  var root = document.querySelector('[data-jana]');
  if (!root) return;
  var conn = navigator.connection;
  if (conn && (conn.saveData || /(^|-)2g$/.test(conn.effectiveType || ''))) return;   // save data

  var TEX_ROUND = [240, 60, 960, 960];           // round icon: the textures cover this crop of the original (upper body)
  var VIEW = [547, 92, 580, 580];                // the round icon: head and shoulders
  var VIEW_WAVE = [250, -10, 900, 900];          // while waving: pulled back to show the hand
  var TEX_FULL = [250, 80, 1130, 2190];          // whole figure: textures (512 × 1024) of this crop, raised hand to feet
  var VIEW_FULL = TEX_FULL;
  var CONTENT = 1280;                            // the widest content column of the site (.wrap)
  var POSES = ['zaklad', 'mava1', 'mava2', 'premysli'];
  var SRC = window.MOYA_JANA_SRC || {};
  var reduce = window.matchMedia && matchMedia('(prefers-reduced-motion: reduce)').matches;

  // ------------------------------------------------------------------ character drawing (WebGL)
  var VS = 'attribute vec2 a;varying vec2 v;void main(){v=vec2(a.x*.5+.5,.5-a.y*.5);gl_Position=vec4(a,0.,1.);}';
  var FS = [
    'precision highp float;',
    'varying vec2 v;',
    'uniform sampler2D T0,T1,T2,T3;',
    'uniform vec4 uTex,uView;',
    'uniform float uSway,uBreath,uHead,uBrow,uBlink,uPx,uPoseW,uHigh,uWave,uWave2,uThink;',
    'uniform vec2 uShift;',
    'const vec2 FEET=vec2(780.,2245.);',
    'const vec2 NECK=vec2(837.,545.);',
    'const vec2 PIVOT=vec2(400.,760.);',
    'const vec2 WRIST=vec2(398.,640.);',
    'const vec3 LASH=vec3(.10,.06,.05);',
    'vec2 rot(vec2 p,vec2 c,float a){float s=sin(a),k=cos(a);p-=c;return c+vec2(k*p.x-s*p.y,s*p.x+k*p.y);}',
    'vec2 uvOf(vec2 p){return (p-uTex.xy)/uTex.zw;}',
    'float inside(vec2 u){return step(0.,u.x)*step(0.,u.y)*step(u.x,1.)*step(u.y,1.);}',
    'vec4 t0(vec2 p){vec2 u=uvOf(p);return texture2D(T0,u)*inside(u);}',
    'vec4 t1(vec2 p){vec2 u=uvOf(p);return texture2D(T1,u)*inside(u);}',
    'vec4 t2(vec2 p){vec2 u=uvOf(p);return texture2D(T2,u)*inside(u);}',
    'vec4 t3(vec2 p){vec2 u=uvOf(p);return texture2D(T3,u)*inside(u);}',
    'float bz(float a,float c,float b,float t){float i=1.-t;return i*i*a+2.*t*i*c+t*t*b;}',
    // eyelid: A and C are the eye corners, ct/cb the control points of the upper and lower line, s = closed 0..1
    'vec4 lid(vec4 col,vec2 p,vec2 A,vec2 C,float ct,float cb,float s,float fromC){',
    '  float u=(p.x-A.x)/(C.x-A.x);',
    '  if(s<.002||u<=0.||u>=1.)return col;',
    '  float yt=bz(A.y,ct,C.y,u),yb=bz(A.y,cb,C.y,u);',
    '  float aa=max(.9,uPx*.9);',
    '  float top=yt-.6;',
    '  float ye=mix(top+.4,yb+.8,s);',
    '  float sn=sin(3.14159*u);',
    '  float cov=smoothstep(top-aa*1.4,top+aa*.8,p.y)*(1.-smoothstep(ye-aa,ye+aa,p.y))*smoothstep(0.,.05,s);',
    '  vec2 su=uvOf(vec2(p.x,yb+7.+(yb-p.y)*.2));',
    '  vec3 skin=mix(texture2D(T0,su,1.6).rgb,texture2D(T3,su,1.6).rgb,fromC);',
    '  float k=clamp((p.y-top)/max(ye-top,1.),0.,1.);',
    '  skin*=mix(.88,.98,smoothstep(0.,.35,k))*mix(1.,.87,k*k);',
    '  float lw=mix(1.6,2.8,s)*(.45+.55*sn);',
    '  float lash=smoothstep(ye-lw-aa,ye-lw+aa*.5,p.y)*(1.-smoothstep(ye-aa*.4,ye+aa,p.y))*smoothstep(0.,.08,u)*smoothstep(1.,.9,u);',
    '  vec3 c=mix(skin,LASH,lash*.9);',
    '  return mix(col,vec4(c,1.),cov*col.a);',
    '}',
    // waving forearm and hand: a separate layer cut at y 757 and next to the upper arm
    'float mArm(vec2 q){',
    '  float xm=mix(smoothstep(512.,504.,q.x),smoothstep(452.,444.,q.x),smoothstep(630.,650.,q.y));',
    '  return smoothstep(763.,757.,q.y)*xm;',
    '}',
    'void main(){',
    '  vec2 p=uView.xy+v*uView.zw;',
    '  p=mix(p,rot(p,FEET,-uSway),smoothstep(2245.,1850.,p.y));',
    '  float wb=smoothstep(1260.,700.,p.y);',
    '  float wc=smoothstep(1250.,950.,p.y)*smoothstep(520.,760.,p.y);',
    '  p.y+=4.5*uBreath*wb;',
    '  p.x-=(p.x-790.)*.006*uBreath*wc;',
    '  float wh=smoothstep(600.,470.,p.y)*smoothstep(560.,630.,p.x);',
    '  p=mix(p,rot(p-uShift,NECK,-uHead),wh);',
    '  vec2 dl=(p-vec2(777.,281.))/vec2(40.,18.),dr=(p-vec2(894.,281.))/vec2(40.,18.);',
    '  vec2 pb=p;',
    '  pb.y+=5.*uBrow*(exp(-dot(dl,dl))+exp(-dot(dr,dr)));',
    '  vec4 col=t0(pb);',
    '  if(uPoseW>.001){',
    '    vec4 w=t1(pb);',
    '    if(uHigh>.001){',
    '      vec2 q=rot(pb,PIVOT,-uWave*smoothstep(760.,620.,pb.y));',
    '      q=mix(q,rot(q,WRIST,-uWave2),smoothstep(WRIST.y+25.,WRIST.y-35.,q.y));',
    '      vec4 tq=t2(q),tp=t2(pb);',
    '      vec4 arm=tq*mArm(q);',
    '      float mb=mArm(pb),dd=1.-mb*tp.a;',
    '      vec4 body=dd>.002?tp*(1.-mb)/dd:vec4(0.);',
    '      w=mix(w,arm+body*(1.-arm.a),uHigh);',
    '    }',
    '    col=mix(col,w,uPoseW);',
    '  }',
    '  col=lid(col,pb,vec2(754.3,335.7),vec2(810.,340.),294.75,353.55,uBlink,0.);',
    '  col=lid(col,pb,vec2(860.,340.),vec2(924.3,334.3),295.45,354.25,uBlink,0.);',
    '  if(uThink>.001){',
    '    vec4 c=t3(p);',
    '    c=lid(c,p,vec2(745.7,344.3),vec2(805.7,354.3),300.5,371.7,uBlink,1.);',
    '    c=lid(c,p,vec2(852.9,341.4),vec2(915.7,327.1),277.15,352.75,uBlink,1.);',
    '    col=mix(col,c,uThink);',
    '  }',
    '  gl_FragColor=col;',
    '}'
  ].join('\n');

  function load(url) {
    return new Promise(function (ok, fail) {
      var im = new Image();
      im.decoding = 'async';
      im.onload = function () { ok(im); };
      im.onerror = fail;
      im.src = url;
    });
  }

  function ease(x) { return x < 0 ? 0 : x > 1 ? 1 : x * x * (3 - 2 * x); }
  function inout(t, a, b, c, d) { return t < a || t > d ? 0 : t < b ? ease((t - a) / (b - a)) : t < c ? 1 : 1 - ease((t - c) / (d - c)); }
  function blinkCurve(d) {                        // close in 75 ms, hold, open in 130 ms
    if (d < 0) return 0;
    if (d < .075) return ease(d / .075);
    if (d < .115) return 1;
    if (d < .245) return 1 - ease((d - .115) / .13);
    return 0;
  }
  function now() { return performance.now() / 1000; }

  var J = {
    gl: null, u: null, c: null, imgs: [],
    seed: Math.random() * 100, nextBlink: 2, blinkAt: -1, double: false,
    greetAt: -10, waveAt: -10, thinkAt: -10, thinkDur: 2.4,

    setup: function (canvas) {
      var gl = null;
      this.c = canvas;
      try { gl = canvas.getContext('webgl', { premultipliedAlpha: true, alpha: true, antialias: false }); } catch (e) {}
      if (!gl) return false;
      function sh(type, src) {
        var s = gl.createShader(type); gl.shaderSource(s, src); gl.compileShader(s);
        if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(s));
        return s;
      }
      var pr = gl.createProgram();
      gl.attachShader(pr, sh(gl.VERTEX_SHADER, VS));
      gl.attachShader(pr, sh(gl.FRAGMENT_SHADER, FS));
      gl.linkProgram(pr);
      if (!gl.getProgramParameter(pr, gl.LINK_STATUS)) throw new Error(gl.getProgramInfoLog(pr));
      gl.useProgram(pr);
      gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer());
      gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 1, -1, -1, 1, 1, 1]), gl.STATIC_DRAW);
      var loc = gl.getAttribLocation(pr, 'a');
      gl.enableVertexAttribArray(loc);
      gl.vertexAttribPointer(loc, 2, gl.FLOAT, false, 0, 0);
      gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL, true);
      this.tex = [];
      for (var i = 0; i < 4; i++) {
        gl.activeTexture(gl.TEXTURE0 + i);
        this.tex.push(gl.createTexture());
        gl.bindTexture(gl.TEXTURE_2D, this.tex[i]);
        gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR_MIPMAP_LINEAR);
        gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
        gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
        gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
      }
      var u = {};
      ['T0', 'T1', 'T2', 'T3', 'uTex', 'uView', 'uSway', 'uBreath', 'uHead', 'uBrow', 'uBlink', 'uPx', 'uShift',
        'uPoseW', 'uHigh', 'uWave', 'uWave2', 'uThink'].forEach(function (n) { u[n] = gl.getUniformLocation(pr, n); });
      for (i = 0; i < 4; i++) gl.uniform1i(u['T' + i], i);
      this.gl = gl; this.u = u;
      this.use(this.imgs, this.texRect);
      return true;
    },

    use: function (imgs, rect) {                   // the four pictures and the crop of the original they cover
      this.imgs = imgs; this.texRect = rect;
      this.canWave = !!(imgs[1] && imgs[2]);
      this.canThink = !!imgs[3];
      var gl = this.gl;
      if (!gl) return;
      for (var i = 0; i < 4; i++) {
        gl.activeTexture(gl.TEXTURE0 + i);
        gl.bindTexture(gl.TEXTURE_2D, this.tex[i]);
        gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, imgs[i] || imgs[0]);
        gl.generateMipmap(gl.TEXTURE_2D);
      }
      gl.uniform4f(this.u.uTex, rect[0], rect[1], rect[2], rect[3]);
    },

    still: function (canvas) {                     // without WebGL: at least a still picture
      var ctx = null, img = this.imgs[0], T = this.texRect, v = this.full ? VIEW_FULL : VIEW;
      try { ctx = canvas.getContext('2d'); } catch (e) {}
      if (!ctx || !img) return false;
      size(canvas);
      var kx = img.width / T[2], ky = img.height / T[3];
      ctx.clearRect(0, 0, canvas.width, canvas.height);
      ctx.drawImage(img, (v[0] - T[0]) * kx, (v[1] - T[1]) * ky, v[2] * kx, v[3] * ky, 0, 0, canvas.width, canvas.height);
      return true;
    },

    state: function (t) {
      var s = this.seed, T = Math.PI * 2;
      var env = inout(t - this.greetAt, 0, .35, 1.7, 2.3);
      if (t > this.nextBlink && this.blinkAt < 0) { this.blinkAt = t; this.double = Math.random() < .18; }
      var blink = 0;
      if (this.blinkAt >= 0) {
        var d = t - this.blinkAt;
        blink = blinkCurve(d);
        if (this.double) blink = Math.max(blink, blinkCurve(d - .3));
        if (d > (this.double ? .6 : .3)) { this.blinkAt = -1; this.nextBlink = t + 2.2 + Math.random() * 3.6; }
      }
      var tw = t - this.waveAt, poseW = 0, high = 0, wave = 0, wave2 = 0, zoom = 0;
      if (this.canWave && tw >= 0 && tw < 2.4) {
        poseW = inout(tw, 0, .12, 1.8, 1.95);
        high = inout(tw, .08, .22, 1.66, 1.82);
        zoom = inout(tw, 0, .3, 1.85, 2.3);
        var e = ease((tw - .2) / .15) * (1 - ease((tw - 1.45) / .25));
        var ph = T * (tw - .2) / .48;
        wave = .15 * Math.sin(ph) * e;
        wave2 = .12 * Math.sin(ph - .9) * e;
      }
      var think = 0, tt = t - this.thinkAt;
      if (this.canThink && tt >= 0 && tt < this.thinkDur) think = inout(tt, 0, .25, this.thinkDur - .3, this.thinkDur);
      var head = .021 * Math.sin(T * t / 6.3 + s * .7) + .007 * Math.sin(T * t / 2.9 + s) - .06 * env;
      head = head * (1 - .6 * think) + .014 * Math.sin(T * tt / 1.7) * think;
      return {
        sway: .0042 * Math.sin(T * t / 7 + s) + .0014 * Math.sin(T * t / 3.3 + s * 1.7),
        breath: .5 - .5 * Math.cos(T * t / 4.1 + s),
        head: head, shiftX: 2.5 * Math.sin(T * t / 5.1 + s * 1.3) * (1 - think),
        brow: env * (1 - think), blink: blink,
        poseW: poseW, high: high, wave: wave, wave2: wave2, zoom: zoom, think: think
      };
    },

    frame: function (t) {
      var gl = this.gl, u = this.u;
      if (!gl) return;
      size(this.c);
      var st = reduce ? { sway: 0, breath: .3, head: 0, shiftX: 0, brow: 0, blink: 0, poseW: 0, high: 0, wave: 0, wave2: 0, zoom: 0, think: 0 } : this.state(t);
      var v = this.full ? VIEW_FULL : VIEW, z = this.full ? 0 : st.zoom;   // the whole figure needs no pulling back
      if (z > 0) v = [v[0] + (VIEW_WAVE[0] - v[0]) * z, v[1] + (VIEW_WAVE[1] - v[1]) * z, v[2] + (VIEW_WAVE[2] - v[2]) * z, v[3] + (VIEW_WAVE[3] - v[3]) * z];
      gl.viewport(0, 0, this.c.width, this.c.height);
      gl.clearColor(0, 0, 0, 0);
      gl.clear(gl.COLOR_BUFFER_BIT);
      gl.uniform4f(u.uView, v[0], v[1], v[2], v[3]);
      gl.uniform1f(u.uSway, st.sway);
      gl.uniform1f(u.uBreath, st.breath);
      gl.uniform1f(u.uHead, st.head);
      gl.uniform2f(u.uShift, st.shiftX, 0);
      gl.uniform1f(u.uBrow, st.brow);
      gl.uniform1f(u.uBlink, st.blink);
      gl.uniform1f(u.uPoseW, st.poseW);
      gl.uniform1f(u.uHigh, st.high);
      gl.uniform1f(u.uWave, st.wave);
      gl.uniform1f(u.uWave2, st.wave2);
      gl.uniform1f(u.uThink, st.think);
      gl.uniform1f(u.uPx, v[3] / Math.max(this.c.height, 1));
      gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);
    }
  };

  function size(c) {
    var r = Math.min(window.devicePixelRatio || 1, 2);
    var w = Math.round(c.clientWidth * r), h = Math.round(c.clientHeight * r);
    if (w && h && (c.width !== w || c.height !== h)) { c.width = w; c.height = h; }
  }

  // ------------------------------------------------------------------ the icon, bubble and tips
  var btn = root.querySelector('.jana-btn');
  var canvas = btn.querySelector('canvas');
  var bub = root.querySelector('.jana-bub');
  var txt = bub.querySelector('.jana-text');
  var link = bub.querySelector('.jana-link');
  var dots = bub.querySelector('.jana-dots');
  var all = [];
  try { all = JSON.parse(root.querySelector('[data-jana-tips]').textContent); } catch (e) {}
  var tips = all.filter(function (x) { return !x.season; });          // a seasonal greeting replaces tip 0 in its season
  if (!tips.length) return;
  function greeting() {
    var html = document.documentElement;
    return all.filter(function (x) { return x.season && html.classList.contains(x.season); })[0] || tips[0];
  }

  var preview = !!window.MOYA_PREVIEW;
  function here() { return preview ? (location.hash.slice(1) || '/') : location.pathname; }
  function store(k, v) {
    try {
      if (v === undefined) return sessionStorage.getItem(k);
      sessionStorage.setItem(k, v);
    } catch (e) {}
    return null;
  }

  var bubTimer = 0;                               // closing the bubble or the answer after thinking
  function later(fn, ms) { clearTimeout(bubTimer); bubTimer = setTimeout(fn, ms); }

  function open() { bub.hidden = false; btn.setAttribute('aria-expanded', 'true'); }
  function close() {
    clearTimeout(bubTimer);
    bub.hidden = true;
    btn.setAttribute('aria-expanded', 'false');
  }

  function say(tip, wave) {
    dots.hidden = true;
    txt.hidden = false;
    txt.textContent = tip.text;
    if (tip.link && tip.label) {
      link.hidden = false;
      link.textContent = tip.label;
      link.href = (preview ? '#' : '') + tip.link;
    } else {
      link.hidden = true;
    }
    open();
    J.greetAt = now();
    if (wave) J.waveAt = J.greetAt;
    later(close, 9000);
  }

  function thinkThenSay(tip) {
    txt.hidden = true;
    link.hidden = true;
    dots.hidden = false;
    open();
    J.thinkDur = 2.3;
    J.thinkAt = now();
    later(function () { say(tip, false); }, 2000);
  }

  // the next tip that does not point to the page the visitor is already on (the greeting is tip 0)
  function nextTip() {
    var n = tips.length - 1, i = +(store('jana-tip') || 0);
    for (var k = 0; k < n; k++) {
      i = i % n + 1;
      if (tips[i].link !== here()) break;
    }
    store('jana-tip', String(i));
    return tips[i];
  }

  btn.addEventListener('click', function () {
    if (!bub.hidden) { close(); return; }
    if (!store('jana-ahoj')) { store('jana-ahoj', '1'); say(greeting(), true); }
    else say(nextTip(), true);
  });
  bub.querySelector('.jana-close').addEventListener('click', function () {
    store('jana-ticho', '1');                    // the visitor closed it: no more tips by themselves on this visit
    close();
    if (J.full) { store('jana-mala', '1'); setMode(false); }   // and the whole figure goes back into the round icon
    btn.focus();
  });
  document.addEventListener('keydown', function (e) {
    if (e.key === 'Escape' && !bub.hidden) close();
  });

  // tips by themselves: a greeting on the first page of the visit, then at most one tip per page
  // while the Christmas gingerbread man is speaking (vanoce.js), Jáňa waits so they do not talk over each other
  var gingerUntil = 0;
  document.addEventListener('moya:pernicek', function (e) { gingerUntil = Date.now() + ((e.detail && e.detail.ms) || 0); });
  function auto(fn, ms) {
    setTimeout(function () {
      var wait = gingerUntil - Date.now();
      if (wait > 0) { auto(fn, wait + 800); return; }
      if (document.querySelector('dialog[open]')) { auto(fn, 1500); return; }   // pop-up okno: počkat, až ho návštěvník zavře
      if (!store('jana-ticho') && bub.hidden && !root.classList.contains('is-away')) fn();
    }, ms);
  }
  function schedule() {
    if (store('jana-ticho')) return;
    if (!store('jana-ahoj')) {
      store('jana-ahoj', '1');
      auto(function () { say(greeting(), true); }, 2500);
      auto(function () { thinkThenSay(nextTip()); }, 32000);
    } else {
      auto(function () { thinkThenSay(nextTip()); }, 15000);
    }
  }

  // ------------------------------------------------------------------ do not get in the way
  var consent = document.querySelector('[data-consent]');
  function overlaps(a, b) { return a.left < b.right && b.left < a.right && a.top < b.bottom && b.top < a.bottom; }
  function place() {
    var vh = window.innerHeight, lift = 0, b = btn.getBoundingClientRect();
    var away = false;
    [].slice.call(document.querySelectorAll('.order-bar:not(.is-waiting), .sim')).forEach(function (bar) {
      var r = bar.getBoundingClientRect();     // a bar at the bottom of the screen, under the icon
      if (r.height && r.top < vh && r.bottom > vh - 40 && r.left < b.right && b.left < r.right) {
        lift = Math.max(lift, vh - r.top + 4);
        if (window.innerWidth <= 600 && bar.classList.contains('order-bar')) away = true;   // on a phone she steps aside while ordering
      }
    });
    root.style.setProperty('--jana-lift', lift + 'px');
    if (consent && !consent.hidden && overlaps(consent.getBoundingClientRect(), btn.getBoundingClientRect())) away = true;
    root.classList.toggle('is-away', away);
  }
  var queued = false;
  function queue() { if (!queued) { queued = true; requestAnimationFrame(function () { queued = false; place(); }); } }
  window.addEventListener('scroll', queue, { passive: true });
  window.addEventListener('resize', queue);
  window.addEventListener('hashchange', function () { close(); queue(); });
  if ('MutationObserver' in window) {
    var mo = new MutationObserver(queue);
    if (consent) mo.observe(consent, { attributes: true, attributeFilter: ['hidden'] });
    [].slice.call(document.querySelectorAll('.order-bar')).forEach(function (bar) {
      mo.observe(bar, { attributes: true, attributeFilter: ['class'] });   // site.js shows and hides the bar
      bar.addEventListener('transitionend', queue);
    });
  }

  // ------------------------------------------------------------------ round icon, or the whole figure on large screens
  function share() { return window.MOYA_JANA_SIZE || .2; }   // height of the whole figure: a share of the window height
  function measure() {                            // true when the whole figure fits beside the content
    var vw = document.documentElement.clientWidth || window.innerWidth, vh = window.innerHeight;
    var h = Math.round(vh * share()), w = Math.round(h * VIEW_FULL[2] / VIEW_FULL[3]);
    root.style.setProperty('--jana-w', w + 'px');
    root.style.setProperty('--jana-h', h + 'px');
    return !store('jana-mala') && h >= 120 && w + 8 <= (vw - CONTENT) / 2 + 8;
  }
  var sets = {};
  function images(full) {                         // the first picture has to load, the others are optional
    var key = full ? 'full' : 'round';
    if (!sets[key]) {
      var urls = POSES.map(function (p) {
        var k = (full ? 'cela-' : '') + p;
        return SRC[k] || '/assets/foto/jana-' + k + '.webp';
      });
      var imgs = [];
      sets[key] = load(urls[0]).then(function (a) {
        imgs[0] = a;
        return Promise.all(urls.slice(1).map(function (u, i) {
          return load(u).then(function (im) { imgs[i + 1] = im; }, function () {});
        }));
      }).then(function () { return imgs; });
    }
    return sets[key];
  }
  var mode = null;                                // true = whole figure, false = round icon
  function redraw() {
    if (J.gl) J.frame(now());
    else if (J.imgs[0]) J.still(canvas);
  }
  function setMode(full) {
    if (full === mode) { redraw(); return; }
    mode = full;
    images(full).then(function (imgs) {
      if (mode !== full) return;                  // changed again while the pictures were loading
      J.full = full;
      root.classList.toggle('is-full', full);
      J.use(imgs, full ? TEX_FULL : TEX_ROUND);
      redraw();
      queue();
    }, function () { if (mode === full) mode = null; });
  }
  var resizing = 0;
  function relayout() {
    clearTimeout(resizing);
    resizing = setTimeout(function () { setMode(measure()); }, 150);
  }
  window.moyaJanaLayout = function () { setMode(measure()); };   // the preview's size switch

  // ------------------------------------------------------------------ start after the page has loaded
  var last = 0;
  function loop(ms) {
    requestAnimationFrame(loop);
    if (document.hidden || root.classList.contains('is-away') || ms - last < 32) return;   // ~30 frames/s
    last = ms;
    J.frame(ms / 1000);
  }

  function start() {
    var full = measure();
    mode = full;
    images(full).then(function (imgs) {
      mode = full;
      J.full = full;
      J.imgs = imgs;
      J.texRect = full ? TEX_FULL : TEX_ROUND;
      root.classList.toggle('is-full', full);
      root.hidden = false;
      var ok = false;
      try { ok = J.setup(canvas); } catch (e) { ok = false; }
      if (!ok) {                                  // no WebGL: a still picture on a fresh canvas
        var fresh = canvas.cloneNode(false);
        canvas.parentNode.replaceChild(fresh, canvas);
        canvas = fresh;
        if (!J.still(canvas)) { root.hidden = true; return; }
      } else {
        J.frame(now());
        if (!reduce) requestAnimationFrame(loop);
        canvas.addEventListener('webglcontextlost', function (e) { e.preventDefault(); J.gl = null; });
      }
      place();
      schedule();
      window.addEventListener('resize', relayout);
      setMode(measure());                         // the window may have changed while the pictures were loading
    }).catch(function () {});
  }

  function whenIdle() {
    if ('requestIdleCallback' in window) requestIdleCallback(start, { timeout: 3000 });
    else setTimeout(start, 1200);
  }
  if (document.readyState === 'complete') whenIdle();
  else window.addEventListener('load', whenIdle);
})();
