/* Cafe Moya – drobné skripty webu */
(function () {
  var d = document;
  d.documentElement.classList.add('js');

  /* Mobilní menu */
  var toggle = d.querySelector('.nav-toggle');
  var nav = d.getElementById('hlavni-menu');
  if (toggle && nav) {
    toggle.addEventListener('click', function () {
      var open = toggle.getAttribute('aria-expanded') === 'true';
      toggle.setAttribute('aria-expanded', String(!open));
      nav.classList.toggle('is-open', !open);
    });
  }

  /* Český čas bez ohledu na to, odkud se návštěvník dívá */
  function pragueNow() {
    if (window.MOYA_NOW) return window.MOYA_NOW;
    var o = {};
    new Intl.DateTimeFormat('en-GB', {
      timeZone: 'Europe/Prague', year: 'numeric', month: '2-digit', day: '2-digit',
      hour: '2-digit', minute: '2-digit', hourCycle: 'h23'
    }).formatToParts(new Date()).forEach(function (p) { o[p.type] = p.value; });
    return { date: o.year + '-' + o.month + '-' + o.day, minutes: Number(o.hour) * 60 + Number(o.minute) };
  }
  function utc(iso) { var a = iso.split('-'); return Date.UTC(+a[0], +a[1] - 1, +a[2]); }
  function weekday(iso) { return new Date(utc(iso)).getUTCDay(); }          /* 0 = neděle */
  function addDays(iso, n) { return new Date(utc(iso) + n * 86400000).toISOString().slice(0, 10); }
  var DAY_IN = ['V neděli', 'V pondělí', 'V úterý', 'Ve středu', 'Ve čtvrtek', 'V pátek', 'V sobotu'];

  /* Otevírací doba o svátcích: vidět jen od data-show-from do data-show-until (český čas),
     takže po svátcích zmizí sama i bez nového nahrání webu */
  var updateSvatky = function () {
    var today = pragueNow().date;
    [].forEach.call(d.querySelectorAll('[data-show-until]'), function (el) {
      el.hidden = today < (el.getAttribute('data-show-from') || '') || today > el.getAttribute('data-show-until');
    });
  };
  updateSvatky();
  window.moyaUpdateSvatky = updateSvatky;

  /* Úvodní stránka: polední menu podle dne a hodiny
     Po–Pá do konce výdeje  → dnešní menu
     po skončení výdeje      → menu na další den, kdy vaříme
     Pá odpoledne a víkend   → víkendový blok (a pondělní menu, pokud už je zveřejněné) */
  var weekdaySec = d.querySelector('[data-lunch-section="weekday"]');
  var weekendSec = d.querySelector('[data-lunch-section="weekend"]');
  if (weekdaySec && weekendSec) {
    var blocks = [].slice.call(d.querySelectorAll('[data-day-block]'));
    var closedDays = [].slice.call(d.querySelectorAll('[data-day-closed]'));
    var slotWeekday = weekdaySec.querySelector('[data-menu-slot]');
    var slotWeekend = weekendSec.querySelector('[data-menu-slot]');
    var photo = weekendSec.querySelector('[data-weekend-photo]');
    var fallback = d.querySelector('[data-day-fallback]');
    var end = (weekdaySec.getAttribute('data-lunch-end') || '14:00').split(':');
    var endMin = Number(end[0]) * 60 + Number(end[1]);

    var update = function () {
      var now = pragueNow();
      var today = now.date;
      var wd = weekday(today);
      var servingToday = blocks.filter(function (b) {
        return b.getAttribute('data-date') === today;
      })[0];
      var pick = null;
      var label = '';

      if (servingToday && now.minutes < endMin) {
        pick = servingToday;
        label = 'Dnes v poledne';
      } else {
        pick = blocks.filter(function (b) { return b.getAttribute('data-date') > today; })[0] || null;
        if (pick) {
          var next = pick.getAttribute('data-date');
          label = next === addDays(today, 1) ? 'Zítra vaříme' : DAY_IN[weekday(next)] + ' vaříme';
        }
      }

      var weekend = wd === 6 || wd === 0 || (wd === 5 && now.minutes >= endMin);
      var showWeekend = weekend && pick !== servingToday;
      weekdaySec.hidden = showWeekend;
      weekendSec.hidden = !showWeekend;

      blocks.forEach(function (b) { b.hidden = b !== pick; });
      if (pick) {
        (showWeekend ? slotWeekend : slotWeekday).appendChild(pick);
        var when = pick.querySelector('[data-when]');
        if (when) { when.textContent = label; when.className = 'today-badge'; }
      }
      /* Už v týdnu nevaříme a dnes nebo v další dny je v menu zavřeno (svátek): ukázat to místo „připravujeme“ */
      var closedPick = null;
      if (!pick && !showWeekend) {
        closedPick = closedDays.filter(function (b) { return b.getAttribute('data-date') >= today; })[0] || null;
      }
      closedDays.forEach(function (b) { b.hidden = b !== closedPick; });
      if (closedPick) {
        var cd = closedPick.getAttribute('data-date');
        var cw = closedPick.querySelector('[data-when]');
        slotWeekday.appendChild(closedPick);
        if (cw) {
          cw.textContent = cd === today ? 'Dnes' : cd === addDays(today, 1) ? 'Zítra' : DAY_IN[weekday(cd)];
          cw.className = 'today-badge';
        }
      }

      if (photo) photo.hidden = !!pick;
      if (fallback) fallback.hidden = showWeekend || !!pick || !!closedPick;
    };

    update();
    setInterval(update, 5 * 60 * 1000);
    window.moyaUpdateLunch = update;
  }

  /* Stránka s menu: skrýt týdny, které už skončily (když je zveřejněný další), a označit dnešní den.
     Když skončily všechny, zůstane poslední týden s poznámkou, že nové menu připravujeme. */
  var todayIso = pragueNow().date;
  var weekSecs = [].slice.call(d.querySelectorAll('[data-week-end]'));
  var over = weekSecs.filter(function (s) { return s.getAttribute('data-week-end') < todayIso; });
  var allOver = weekSecs.length > 0 && over.length === weekSecs.length;
  over.forEach(function (s, i) { s.hidden = !(allOver && i === over.length - 1); });
  var oldNote = d.querySelector('[data-menu-old]');
  if (oldNote) oldNote.hidden = !allOver;

  var day = d.querySelector('[data-menu-date="' + todayIso + '"]');
  if (day) {
    var badge = day.querySelector('.today-badge');
    if (badge) badge.hidden = false;
  }

  /* Lišta „Máte vybráno?“ na stránce s menu: vyjede, až je nadpis týdne celý nad ní, aby ho nezakrývala */
  [].slice.call(d.querySelectorAll('.order-bar')).forEach(function (bar) {
    var head = bar.parentElement.querySelector('.week-head');
    if (!head) return;
    var ticking = false;
    var place = function () {
      ticking = false;
      bar.classList.toggle('is-waiting', head.getBoundingClientRect().bottom > window.innerHeight - bar.offsetHeight - 16);
    };
    var later = function () { if (!ticking) { ticking = true; window.requestAnimationFrame(place); } };
    place();
    window.addEventListener('scroll', later, { passive: true });
    window.addEventListener('resize', later);
  });

  /* Objednávka mís: počty kusů tlačítky −/+, souhrn a cena celkem */
  [].slice.call(d.querySelectorAll('[data-platter-picker]')).forEach(function (picker) {
    var inputs = [].slice.call(picker.querySelectorAll('input[data-price]'));
    var sum = picker.querySelector('[data-picker-sum]');
    var empty = sum.textContent;
    function count(input) {
      var n = parseInt(input.value, 10);
      return isNaN(n) || n < 0 ? 0 : Math.min(n, 50);
    }
    function update() {
      var items = [], total = 0;
      inputs.forEach(function (input) {
        var n = count(input);
        input.parentNode.parentNode.classList.toggle('is-on', n > 0);
        input.parentNode.querySelector('[data-step="-1"]').disabled = n === 0;
        if (n > 0) {
          items.push(n + '× ' + input.getAttribute('data-name'));
          total += n * Number(input.getAttribute('data-price'));
        }
      });
      [].slice.call(picker.querySelectorAll('.picker-type')).forEach(function (card) {
        card.classList.toggle('is-on', !!card.querySelector('.picker-row.is-on'));
      });
      var text = items.length ? items.join(', ') + '. ' + picker.getAttribute('data-total') + ' ' + kc(total) : '';
      picker.setAttribute('data-summary', text);
      sum.textContent = text || empty;
      sum.classList.remove('is-error');
    }
    [].slice.call(picker.querySelectorAll('[data-step]')).forEach(function (btn) {
      btn.hidden = false;
      btn.addEventListener('click', function () {
        var input = btn.parentNode.querySelector('input');
        input.value = Math.max(0, Math.min(50, count(input) + Number(btn.getAttribute('data-step'))));
        update();
      });
    });
    inputs.forEach(function (input) { input.addEventListener('input', update); });
    picker.form.addEventListener('reset', function () { setTimeout(update, 0); });
    update();
  });

  function kc(n) {
    return String(n).replace(/\B(?=(\d{3})+(?!\d))/g, ' ') + ' Kč';
  }

  /* Do e-mailu s poptávkou: pole pojmenovaná jako na webu, bez prázdných a s datem 20. 1. 2027.
     Technická pole Web3Forms a „email“ (z něj se bere adresa pro odpověď) zůstávají, jak jsou. */
  var KEEP = ['access_key', 'subject', 'from_name', 'botcheck', 'email'];
  function readable(form, data) {
    var out = new FormData();
    data.forEach(function (value, key) {
      if (typeof value === 'string' && !value.trim()) return;
      var el = form.elements.namedItem(key);
      if (el && el.id && KEEP.indexOf(key) < 0) {
        var label = form.querySelector('label[for="' + el.id + '"]');
        if (label) key = label.textContent.replace('*', '').replace(/\u00a0/g, ' ').replace(/\u2060/g, '').trim();
        if (el.type === 'date' && /^\d{4}-\d{2}-\d{2}$/.test(value)) {
          var p = value.split('-');
          value = Number(p[2]) + '. ' + Number(p[1]) + '. ' + p[0];
        }
      }
      out.append(key, value);
    });
    return out;
  }

  /* Formuláře: poptávka dortu, objednávka mís, rezervace stolu */
  [].slice.call(d.querySelectorAll('form[data-form]')).forEach(function (form) {
    form.addEventListener('submit', function (e) {
      e.preventDefault();
      if (!form.reportValidity()) return;
      var msg = form.querySelector('.form-msg');
      var picker = form.querySelector('[data-platter-picker]');
      var order = picker ? picker.getAttribute('data-summary') : '';
      if (picker && !order) {           /* objednávka bez jediné mísy */
        var sum = picker.querySelector('[data-picker-sum]');
        sum.textContent = picker.getAttribute('data-required');
        sum.classList.add('is-error');
        picker.querySelector('[data-step="1"]').focus();
        return;
      }

      if (window.MOYA_PREVIEW) {
        show(msg, 'Ukázka: na hotovém webu se formulář odešle na info@cafemoya.cz.');
        return;
      }

      var endpoint = form.getAttribute('data-endpoint');
      if (endpoint) {
        var data = new FormData(form);
        if (picker) {                   /* místo devíti políček jeden řádek s mísami, na jejich místě */
          var names = [].slice.call(picker.querySelectorAll('input[data-price]')).map(function (i) { return i.name; });
          var all = data, placed = false;
          data = new FormData();
          all.forEach(function (value, key) {
            if (names.indexOf(key) < 0) return data.append(key, value);
            if (!placed) data.append(picker.getAttribute('data-label'), order);
            placed = true;
          });
        }
        data = readable(form, data);
        fetch(endpoint, { method: 'POST', body: data, headers: { Accept: 'application/json' } })
          .then(function (r) {
            if (!r.ok) throw new Error('send');
            show(msg, 'Děkujeme, máme to. Brzy se vám ozveme.');
            form.reset();
          })
          .catch(function () {
            show(msg, 'Odeslání se nepovedlo. Zavolejte nám prosím na 605 226 781.');
          });
        return;
      }

      /* Bez odesílací služby: otevřít e-mail s vyplněnými údaji */
      var lines = [];
      [].slice.call(form.elements).forEach(function (el) {
        if (picker && picker.contains(el)) {
          if (el === picker) lines.push(picker.getAttribute('data-label') + ': ' + order);
          return;
        }
        if (!el.name || !el.value) return;
        var label = form.querySelector('label[for="' + el.id + '"]');
        lines.push((label ? label.textContent.replace('*', '').trim() : el.name) + ': ' + el.value);
      });
      window.location.href = 'mailto:info@cafemoya.cz?subject=' +
        encodeURIComponent(form.getAttribute('data-subject') || 'Zpráva z webu') +
        '&body=' + encodeURIComponent(lines.join('\n'));
      show(msg, 'Otevřeli jsme vám e-mail s vyplněnými údaji. Stačí ho odeslat.');
    });
  });

  // Měření návštěvnosti: Google Analytics se načte, až když návštěvník v liště klikne na „Povolit měření“.
  // Volba se pamatuje v prohlížeči; v patičce ji jde změnit přes „Nastavení cookies“.
  var consent = document.querySelector('[data-consent]');
  var CONSENT_KEY = 'moya-mereni';
  window.dataLayer = window.dataLayer || [];
  function gtag() { window.dataLayer.push(arguments); }
  gtag('consent', 'default', { ad_storage: 'denied', ad_user_data: 'denied', ad_personalization: 'denied', analytics_storage: 'denied' });
  var gaLoaded = false;
  function savedChoice() { try { return localStorage.getItem(CONSENT_KEY); } catch (e) { return null; } }
  function saveChoice(v) { try { localStorage.setItem(CONSENT_KEY, v); } catch (e) {} }
  function loadGA(id) {
    if (gaLoaded || !id || window.MOYA_PREVIEW) return;
    gaLoaded = true;
    gtag('consent', 'update', { analytics_storage: 'granted' });
    var s = document.createElement('script');
    s.async = true;
    s.src = 'https://www.googletagmanager.com/gtag/js?id=' + encodeURIComponent(id);
    document.head.appendChild(s);
    gtag('js', new Date());
    gtag('config', id);
  }
  function dropGA() {
    gtag('consent', 'update', { analytics_storage: 'denied' });
    var parts = location.hostname.split('.');
    document.cookie.split(';').forEach(function (c) {
      var name = c.split('=')[0].trim();
      if (!/^_ga/.test(name)) return;
      document.cookie = name + '=; Max-Age=0; path=/';
      for (var i = 0; i < parts.length - 1; i++) {
        document.cookie = name + '=; Max-Age=0; path=/; domain=.' + parts.slice(i).join('.');
      }
    });
  }
  if (consent) {
    var gaId = consent.getAttribute('data-ga');
    var choice = savedChoice();
    if (choice === 'ano') loadGA(gaId);
    else if (choice !== 'ne') consent.hidden = false;
    consent.querySelector('[data-consent-yes]').addEventListener('click', function () {
      saveChoice('ano');
      consent.hidden = true;
      loadGA(gaId);
    });
    consent.querySelector('[data-consent-no]').addEventListener('click', function () {
      var had = gaLoaded || savedChoice() === 'ano';
      saveChoice('ne');
      consent.hidden = true;
      if (had) dropGA();
    });
    [].slice.call(document.querySelectorAll('[data-consent-open]')).forEach(function (b) {
      b.addEventListener('click', function () {
        consent.hidden = false;
        consent.querySelector('[data-consent-yes]').focus();
      });
    });
  }

  // E-jídelníček na Facebooku: Facebook se načte, až když návštěvník klikne na tlačítko
  [].slice.call(document.querySelectorAll('[data-fb-embed]')).forEach(function (box) {
    var btn = box.querySelector('[data-fb-load]');
    if (!btn) return;
    btn.addEventListener('click', function () {
      [].slice.call(box.children).forEach(function (el) {
        if (!el.classList.contains('fb-fallback')) box.removeChild(el);
      });
      box.classList.add('is-loaded');
      var w = Math.max(180, Math.min(500, Math.floor(box.clientWidth)));
      var frame = document.createElement('iframe');
      frame.src = box.getAttribute('data-src').replace(/width=\d+/, 'width=' + w);
      frame.width = w;
      frame.height = 640;
      frame.title = box.getAttribute('data-title') || '';
      frame.className = 'fb-frame';
      frame.setAttribute('allow', 'encrypted-media; picture-in-picture; web-share');
      box.insertBefore(frame, box.firstChild);
      var fallback = box.querySelector('.fb-fallback');
      if (fallback) fallback.hidden = false;
    });
  });

  /* Vyskakovací okno (pop-up, build.py popup()): jednou za návštěvu, jen od data-popup-from do data-popup-until
     (český čas) a jen když je jeho stránka vidět (v náhledu se stránky přepínají bez načtení). */
  [].slice.call(d.querySelectorAll('dialog[data-popup]')).forEach(function (dlg) {
    if (typeof dlg.showModal !== 'function') return;
    var key = 'moya-popup-' + dlg.id;
    var seen = function () { try { return !!sessionStorage.getItem(key); } catch (e) { return false; } };
    var open = function () {
      var today = pragueNow().date;
      if (dlg.open || seen() || today < (dlg.getAttribute('data-popup-from') || '') ||
          today > (dlg.getAttribute('data-popup-until') || '9999')) return;
      if (!dlg.parentElement || !dlg.parentElement.getClientRects().length) return;
      dlg.showModal();
    };
    dlg.addEventListener('click', function (e) { if (e.target === dlg) dlg.close(); });   // klik vedle okna
    dlg.addEventListener('close', function () { try { sessionStorage.setItem(key, '1'); } catch (e) {} });
    setTimeout(open, 600);
    window.addEventListener('hashchange', function () { setTimeout(open, 600); });
  });

  function show(el, text) {
    if (!el) return;
    el.textContent = text;
    el.hidden = false;
  }
})();
