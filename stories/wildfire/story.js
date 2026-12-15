/* Wildfire story: builds every chart from data.json, then mounts the engine.
   Nothing numeric is typed into the page by hand. */
(function () {
  'use strict';

  var reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;
  var $ = function (s, r) { return (r || document).querySelector(s); };
  var $$ = function (s, r) { return Array.prototype.slice.call((r || document).querySelectorAll(s)); };
  var NS = 'http://www.w3.org/2000/svg';
  var M = function (v, k) { return (v / 1e6).toFixed(k == null ? 1 : k); };
  var clamp = function (v, a, b) { return Math.max(a, Math.min(b, v)); };
  var smooth = function (t) { t = clamp(t, 0, 1); return t * t * (3 - 2 * t); };
  var ord = function (n) { var s = ['th', 'st', 'nd', 'rd'], v = n % 100; return n + (s[(v - 20) % 10] || s[v] || s[0]); };
  var MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
  var CUM = [0, 31, 59, 90, 120, 151, 181, 212, 243, 273, 304, 334];
  function doyLabel(d) { var m = 11; while (m > 0 && CUM[m] >= d) m--; return MONTHS[m] + ' ' + (d - CUM[m]); }
  function el(tag, attrs, parent, text) {
    var n = document.createElementNS(NS, tag);
    for (var k in attrs) n.setAttribute(k, attrs[k]);
    if (text != null) n.textContent = text;
    if (parent) parent.appendChild(n);
    return n;
  }
  function clear(svg) { $$(':scope > :not(title)', svg).forEach(function (n) { n.remove(); }); }
  function bind(name, v) { $$('[data-bind="' + name + '"]').forEach(function (n) { n.textContent = v; }); }

  fetch('data.json').then(function (r) { return r.json(); }).then(start);

  function start(d) {
    var Y = d.y2026;
    var annual = d.annual;
    var byYear = {}; annual.forEach(function (a) { byYear[a.year] = a.acres; });
    var avg = annual.filter(function (a) { return a.year <= 2025; }).reduce(function (s, a) { return s + a.acres; }, 0) / annual.filter(function (a) { return a.year <= 2025; }).length;
    var st26 = {}; Y.states.forEach(function (s) { st26[s.state] = s; });

    // ------------------------------------------------------------ bindings
    bind('recordYear', d.record.year);
    $('[data-bind="recordM"]').setAttribute('data-sc-count', '0 ' + M(d.record.acres));
    $('[data-bind-count="corrSnow"]').setAttribute('data-sc-count', '0 ' + d.corr.snow.toFixed(2));
    $('[data-bind-count="corrHeat"]').setAttribute('data-sc-count', '0 ' + d.corr.heat.toFixed(2));
    bind('nSeasons', d.scatter.length);
    bind('snow26', Y.westSnowPct);
    bind('prevLow', Y.prevLowSnowPct + '%');
    bind('prevLowYear', Y.prevLowSnowYear);
    bind('spring26', Y.springAnomF.toFixed(1));
    bind('years', Y.years);
    bind('fcM', M(Y.forecastTotal));
    bind('acM', M(Y.actualTotal));
    bind('rank', ord(Y.actualRank));

    // ---------------------------------------------------------------- maps
    var vb = d.map.viewBox.join(' ');
    function drawStates(svg, labels) {
      svg.setAttribute('viewBox', vb);
      svg.setAttribute('preserveAspectRatio', 'xMidYMid meet');
      Object.keys(d.map.states).forEach(function (k) { el('path', { d: d.map.states[k] }, svg); });
      if (labels) Object.keys(d.map.labels).forEach(function (k) {
        var p = d.map.labels[k]; el('text', { x: p[0], y: p[1] + 6, class: 'lbl' }, svg, k);
      });
    }
    drawStates($('#map2020 svg'), false);
    drawStates($('#mapDecades svg:not(.labels)'), false);
    var lab = $('#mapDecades svg.labels'); lab.setAttribute('viewBox', vb);
    Object.keys(d.map.labels).forEach(function (k) {
      var p = d.map.labels[k];
      el('text', { x: p[0], y: p[1] + 6, class: 'lbl', style: 'fill:rgba(243,236,226,.82);paint-order:stroke;stroke:#120f0d;stroke-width:5px' }, lab, k);
    });

    // --------------------------------------------------------------- trend
    var eras = d.eras;
    var top10 = annual.slice().sort(function (a, b) { return b.acres - a.acres; }).slice(0, 10);
    var since05 = top10.filter(function (a) { return a.year >= 2005; }).length;
    $('#trendText').innerHTML = 'From ' + eras[0].from + ' to ' + eras[0].to + ' the West averaged <strong>' + eras[0].mean.toFixed(1) +
      ' million</strong> burned acres a year. Since ' + eras[2].from + ' it has averaged <strong>' + eras[2].mean.toFixed(1) +
      ' million</strong>. ' + (since05 === 9 ? 'Nine' : since05) + ' of the ten worst years on this chart came after 2004.';

    function drawTrend() {
      var svg = $('#trendChart'); clear(svg);
      var W = Math.max(svg.parentNode.clientWidth, 300), small = W < 640;
      var H = small ? 300 : 420, m = { l: small ? 34 : 48, r: 8, t: 34, b: 28 };
      svg.setAttribute('viewBox', '0 0 ' + W + ' ' + H); svg.setAttribute('height', H);
      var n = annual.length, iw = W - m.l - m.r, ih = H - m.t - m.b, bw = iw / n, ymax = 10e6;
      var x = function (i) { return m.l + i * bw; }, y = function (v) { return m.t + ih * (1 - v / ymax); };
      [0, 2.5e6, 5e6, 7.5e6, 10e6].forEach(function (v) {
        el('line', { x1: m.l, x2: W - m.r, y1: y(v), y2: y(v), class: v ? 'grid' : 'axis' }, svg);
        el('text', { x: m.l - 8, y: y(v) + 4, 'text-anchor': 'end' }, svg, v ? (v / 1e6) + 'M' : '0');
      });
      annual.forEach(function (a, i) {
        var hot = a.year === d.record.year || a.year === 2026;
        el('rect', { x: x(i) + bw * 0.14, y: y(a.acres), width: bw * 0.72, height: y(0) - y(a.acres), rx: 1.5, fill: hot ? '#f0662a' : '#9a4019' }, svg);
        if (a.year % (small ? 10 : 5) === 0) el('text', { x: x(i) + bw / 2, y: H - 8, 'text-anchor': 'middle' }, svg, a.year);
        if (hot) el('text', { x: x(i) + bw / 2, y: y(a.acres) - 8, 'text-anchor': a.year === 2026 ? 'end' : 'middle', class: 'hi' }, svg, (small ? "'" + String(a.year).slice(2) : a.year) + ' · ' + M(a.acres) + 'M');
      });
      eras.forEach(function (e) {
        var i0 = annual.findIndex(function (a) { return a.year === e.from; }), i1 = annual.findIndex(function (a) { return a.year === e.to; });
        var yy = y(e.mean * 1e6);
        el('line', { x1: x(i0) + 2, x2: x(i1) + bw - 2, y1: yy, y2: yy, stroke: '#f3ece2', 'stroke-width': 2, 'stroke-dasharray': '6 4' }, svg);
        el('text', { x: x(i0) + 4, y: yy - 7, class: 'hi', style: 'paint-order:stroke;stroke:#120f0d;stroke-width:4px' }, svg, (small ? '' : 'avg ') + e.mean.toFixed(1) + 'M');
      });
    }

    // ------------------------------------------------------------ calendar
    var te = d.timingEras;
    $('#calText').innerHTML = 'From 1992 to 2004, a tenth of each year’s large fires had started by <strong>' + doyLabel(te.earlyStart) +
      '</strong>, on average. Since 2015 that mark arrives by <strong>' + doyLabel(te.lateStart) + '</strong>.';
    $('#calText2').textContent = 'The end of the season hasn’t moved: nine in ten have started by about ' + doyLabel(te.lateEnd) +
      ', then and now. The shift at the front is borderline in statistical terms (p = 0.05), but it points the same way as the acres.';

    function drawCal() {
      var svg = $('#calChart'); clear(svg);
      var W = Math.max(svg.parentNode.clientWidth, 280), small = W < 520;
      var rows = d.timing.length, rh = small ? 9 : 11, m = { l: 40, r: 8, t: 26, b: 6 };
      var H = m.t + rows * rh + m.b;
      svg.setAttribute('viewBox', '0 0 ' + W + ' ' + H); svg.setAttribute('height', H);
      var d0 = 91, d1 = 305, iw = W - m.l - m.r;
      var x = function (v) { return m.l + iw * (v - d0) / (d1 - d0); };
      [91, 121, 152, 182, 213, 244, 274, 305].forEach(function (v, i) {
        el('line', { x1: x(v), x2: x(v), y1: m.t - 6, y2: H - m.b, class: 'grid' }, svg);
        if (v < 305) el('text', { x: x(v) + 4, y: m.t - 10 }, svg, ['Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct'][i]);
      });
      [[te.earlyStart, '1992–2004'], [te.lateStart, 'since 2015']].forEach(function (a, k) {
        el('line', { x1: x(a[0]), x2: x(a[0]), y1: m.t - 2, y2: H - m.b, stroke: k ? '#f0662a' : '#f3ece2', 'stroke-opacity': k ? 0.9 : 0.55, 'stroke-dasharray': '3 3' }, svg);
      });
      d.timing.forEach(function (t, i) {
        var yy = m.t + i * rh + rh / 2;
        el('line', { x1: x(t.p10), x2: x(t.p90), y1: yy, y2: yy, stroke: '#b3a797', 'stroke-opacity': 0.5, 'stroke-width': small ? 2 : 2.5, 'stroke-linecap': 'round' }, svg);
        el('circle', { cx: x(t.p10), cy: yy, r: small ? 2.6 : 3.2, fill: '#f0662a' }, svg);
        if ((t.year % 5 === 0 && t.year < 2025) || t.year === 1992 || t.year === 2026) el('text', { x: m.l - 6, y: yy + 4, 'text-anchor': 'end' }, svg, t.year);
      });
    }

    // --------------------------------------------------------------- where
    var DEC = [[1992, 1999], [2000, 2009], [2010, 2019], [2020, 2026]];
    var decSum = DEC.map(function (r) { var s = 0; for (var yy = r[0]; yy <= r[1]; yy++) s += byYear[yy] || 0; return s; });
    $$('[data-dec]').forEach(function (n) {
      var k = +n.getAttribute('data-dec'), r = DEC[k];
      n.textContent = M(decSum[k]) + 'M acres' + (r[1] - r[0] < 9 ? ' in ' + (r[1] - r[0] + 1) + ' yrs' : '');
    });
    var S = {}; d.states.forEach(function (s) { S[s.state] = s; });
    var x2 = function (k) { return (S[k].late / S[k].early).toFixed(1) + '×'; };
    $('#whereText').innerHTML = 'The 2020s have burned <strong>' + M(decSum[3]) + ' million acres</strong> in seven years, close to the ' + M(decSum[2]) +
      ' million of the whole 2010s. Since 2010, the share of its land Oregon burns in an average year is <strong>' + x2('OR') + '</strong> what it was from 1992 to 2008. Washington: ' + x2('WA') +
      '. California: ' + x2('CA') + '. Nevada burns less than it used to.';

    // ------------------------------------------------------------- scatter
    function drawScatter(svg, key, xr, ticks, fmt, color) {
      clear(svg);
      var W = Math.max(svg.parentNode.clientWidth, 260), H = Math.round(W * 0.66), m = { l: 44, r: 8, t: 8, b: 26 };
      svg.setAttribute('viewBox', '0 0 ' + W + ' ' + H); svg.setAttribute('height', H);
      var iw = W - m.l - m.r, ih = H - m.t - m.b, yr = [-2.5, 1.6];
      var x = function (v) { return m.l + iw * (v - xr[0]) / (xr[1] - xr[0]); };
      var y = function (v) { return m.t + ih * (1 - (v - yr[0]) / (yr[1] - yr[0])); };
      [[-2, '÷100'], [-1, '÷10'], [0, 'usual'], [1, '×10']].forEach(function (t) {
        el('line', { x1: m.l, x2: W - m.r, y1: y(t[0]), y2: y(t[0]), class: t[0] ? 'grid' : 'axis' }, svg);
        el('text', { x: m.l - 6, y: y(t[0]) + 4, 'text-anchor': 'end' }, svg, t[1]);
      });
      ticks.forEach(function (t) { el('text', { x: x(t), y: H - 6, 'text-anchor': 'middle' }, svg, fmt(t)); });
      var g = el('g', { fill: color, 'fill-opacity': 0.5 }, svg);
      d.scatter.forEach(function (p) {
        var v = p[key]; if (v < xr[0] || v > xr[1]) return;
        el('circle', { cx: x(v).toFixed(1), cy: y(clamp(p.a, yr[0], yr[1])).toFixed(1), r: 2.6 }, g);
      });
    }
    function drawWhy() {
      drawScatter($('#scSnow'), 's', [0, 250], [0, 50, 100, 150, 200, 250], function (t) { return t + '%'; }, '#6f9fe0');
      drawScatter($('#scHeat'), 'h', [-4, 7], [-4, -2, 0, 2, 4, 6], function (t) { return (t > 0 ? '+' : '') + t + '°'; }, '#f0662a');
    }
    var bars = $('#bars');
    [['baseline', 'Long-run trend + state', 'the starting point'],
     ['spring', '+ spring conditions', 'snowpack, spring heat, winter rain, drought'],
     ['hindsight', '+ summer heat', 'hindsight: only known once summer is over']].forEach(function (b, i) {
      var v = d.skill[b[0]].cv_r2;
      var row = document.createElement('div'); row.className = 'bar' + (i === 2 ? ' bar--hot' : '');
      row.innerHTML = '<div class="bar__name">' + b[1] + '<small>' + b[2] + '</small></div><div class="bar__track"><div class="bar__fill" style="--v:' + v + '"></div></div><div class="bar__val">' + v.toFixed(2) + '</div>';
      bars.appendChild(row);
    });

    // ----------------------------------------------------------------- bet
    var range = $('#betRange'), out = $('#betOut'), locked = $('#betLocked');
    var saved = parseFloat(sessionStorage.getItem('wf-bet'));
    range.value = isNaN(saved) ? (avg / 1e6).toFixed(1) : saved;
    var ticks = $('#betTicks');
    [[avg, 'avg ' + M(avg) + 'M'], [d.record.acres, d.record.year + ' · ' + M(d.record.acres) + 'M']].forEach(function (t) {
      var s = document.createElement('span'); s.className = 'tick';
      s.style.left = ((t[0] / 1e6 - 0.5) / 9.5 * 100) + '%'; s.textContent = t[1]; ticks.appendChild(s);
    });
    function syncBet() {
      var v = parseFloat(range.value);
      out.textContent = v.toFixed(1);
      range.style.setProperty('--fill', ((v - 0.5) / 9.5 * 100) + '%');
      drawRuler();
    }
    range.addEventListener('input', syncBet);
    $('#bet').addEventListener('submit', function (e) {
      e.preventDefault();
      sessionStorage.setItem('wf-bet', range.value);
      locked.textContent = 'Locked in at ' + parseFloat(range.value).toFixed(1) + ' million. The answer is below.';
    });
    if (!isNaN(saved)) locked.textContent = 'Locked in at ' + saved.toFixed(1) + ' million.';

    // --------------------------------------------------------------- ruler
    var rf = function (s) { return s.actualRatio.toFixed(1) + '×'; };
    var ff = function (s) { return s.forecastRatio.toFixed(1) + '×'; };
    $('#revealText').innerHTML = 'The ' + ord(Y.actualRank) + '-worst year of ' + Y.years + ', but the fire went somewhere else. Arizona (' + rf(st26.AZ) + ' normal) and California (' + rf(st26.CA) +
      ') burned less than in a normal year. Colorado (' + rf(st26.CO) + ') and Utah (' + rf(st26.UT) + ') burned far more. Washington and Oregon, forecast at ' + ff(st26.WA) + ' and ' + ff(st26.OR) +
      ', came in at ' + rf(st26.WA) + ' and ' + rf(st26.OR) + '.';
    function drawRuler() {
      var r = $('#ruler'); $$('.mark', r).forEach(function (n) { n.remove(); });
      var you = parseFloat(range.value) * 1e6, mod = Y.forecastTotal, act = Y.actualTotal;
      var pos = function (v) { return clamp(v / 10e6, 0, 1) * 100 + '%'; };
      var marks = [['you', 'YOU', you], ['model', 'MODEL', mod], ['real', 'REALITY', act]];
      marks.forEach(function (mk) {
        var low = mk[0] === 'real' || (mk[0] === 'you' && Math.abs(you - mod) < 1.6e6 && Math.abs(you - act) >= 1.6e6);
        var n = document.createElement('div'); n.className = 'mark mark--' + mk[0] + (low ? ' mark--low' : '');
        n.style.left = pos(mk[2]); n.innerHTML = '<b>' + mk[1] + '</b><span>' + M(mk[2]) + 'M</span>';
        r.appendChild(n);
      });
      var yo = Math.abs(you - act), mo = Math.abs(mod - act);
      $('#verdictText').innerHTML = 'Your call was <strong>' + M(yo) + ' million</strong> acres off. The model missed by <strong>' + M(mo) + ' million</strong>' +
        (yo < mo ? ', so you beat it.' : '.') + ' It was right that 2026 would be a big year and wrong about where, because the spring numbers it used say little about the summer that decides it.';
    }
    syncBet();

    // ---------------------------------------------------------- burn canvas
    var burn = makeBurn(d, st26);

    // ------------------------------------------------------------ redraws
    function drawAll() { drawTrend(); drawCal(); drawWhy(); burn.resize(); }
    drawAll();
    var rt; addEventListener('resize', function () { clearTimeout(rt); rt = setTimeout(drawAll, 150); });

    ScrollCraft.mount(document.body);
    slate();
    var actEl = $('#reveal');
    (function loop() {
      var p = parseFloat(actEl.style.getPropertyValue('--sc-p')) || 0;
      burn.set(p);
      requestAnimationFrame(loop);
    })();
  }

  // ===================================================================== burn
  function makeBurn(d, st26) {
    var host = $('#burn'), cv = $('#burnCanvas'), ctx = cv.getContext('2d');
    var W, H, N, F, A, outImg, last = -1, lblPts;
    var MID = [59, 54, 51], COLD = [79, 134, 212], HOT = [240, 102, 42];
    function col(r) {
      var t = clamp(Math.log10(r), -1, 1), k = Math.pow(Math.abs(t), 0.75), c = t < 0 ? COLD : HOT;
      return 'rgb(' + [0, 1, 2].map(function (i) { return Math.round(MID[i] + (c[i] - MID[i]) * k); }).join(',') + ')';
    }
    function mapLayer(key) {
      var c = document.createElement('canvas'); c.width = W; c.height = H;
      var g = c.getContext('2d'), s = W / d.map.viewBox[2];
      g.setTransform(s, 0, 0, s, 0, 0);
      Object.keys(d.map.states).forEach(function (k) {
        var p = new Path2D(d.map.states[k]);
        g.fillStyle = st26[k] ? col(st26[k][key]) : '#2a2522'; g.fill(p);
        g.lineWidth = 1.2 / s; g.strokeStyle = 'rgba(13,11,10,0.9)'; g.stroke(p);
      });
      return g.getImageData(0, 0, W, H).data;
    }
    function noise() {
      var seed = 7; var rnd = function () { seed = (seed * 16807) % 2147483647; return seed / 2147483647; };
      var G = 64, lat = new Float32Array(G * G); for (var i = 0; i < lat.length; i++) lat[i] = rnd();
      var v = function (x, y) {
        var xi = Math.floor(x), yi = Math.floor(y), xf = x - xi, yf = y - yi;
        var a = lat[(yi % G) * G + (xi % G)], b = lat[(yi % G) * G + ((xi + 1) % G)], c = lat[((yi + 1) % G) * G + (xi % G)], e = lat[((yi + 1) % G) * G + ((xi + 1) % G)];
        var u = xf * xf * (3 - 2 * xf), w = yf * yf * (3 - 2 * yf);
        return a + (b - a) * u + (c - a) * w + (a - b - c + e) * u * w;
      };
      var out = new Float32Array(W * H), lo = 1e9, hi = -1e9, base = 5 / W;
      for (var y = 0; y < H; y++) for (var x = 0; x < W; x++) {
        var f = 0, amp = 0.5, fr = base;
        for (var o = 0; o < 4; o++) { f += amp * v(x * fr + 3.1, y * fr + 1.7); amp *= 0.5; fr *= 2.03; }
        var n = 0.5 * f + 0.5 * (1 - y / H);
        out[y * W + x] = n; if (n < lo) lo = n; if (n > hi) hi = n;
      }
      for (var j = 0; j < out.length; j++) out[j] = (out[j] - lo) / (hi - lo);
      return out;
    }
    function resize() {
      var cssW = host.clientWidth || 400, dpr = Math.min(devicePixelRatio || 1, 2);
      W = Math.min(Math.round(cssW * dpr), 900); H = Math.round(W * d.map.viewBox[3] / d.map.viewBox[2]);
      cv.width = W; cv.height = H;
      N = noise(); F = mapLayer('forecastRatio'); A = mapLayer('actualRatio');
      outImg = ctx.createImageData(W, H);
      var s = W / d.map.viewBox[2];
      lblPts = Object.keys(d.map.labels).map(function (k) { var p = d.map.labels[k]; return [k, p[0] * s, p[1] * s]; });
      last = -1; paint(cur);
    }
    var cur = 0;
    function paint(b) {
      var O = outImg.data, E = 0.035;
      for (var i = 0, px = 0; i < N.length; i++, px += 4) {
        var dd = N[i] - b, src = dd < 0 ? A : F;
        var r = src[px], g = src[px + 1], bl = src[px + 2], a = Math.max(F[px + 3], A[px + 3]);
        if (dd > -E && dd < E && a > 0) {
          var k = 1 - Math.abs(dd) / E; k *= k;
          if (dd > 0) { r *= 1 - 0.7 * k; g *= 1 - 0.75 * k; bl *= 1 - 0.8 * k; }
          r += 255 * k; g += 128 * k * k + 40 * k; bl += 20 * k;
        }
        O[px] = r; O[px + 1] = g; O[px + 2] = bl; O[px + 3] = a;
      }
      ctx.putImageData(outImg, 0, 0);
      var fs = Math.max(11, Math.round(W * 0.024));
      ctx.font = '500 ' + fs + 'px "Geist Mono", ui-monospace, monospace';
      ctx.textAlign = 'center'; ctx.lineJoin = 'round';
      lblPts.forEach(function (L) {
        var s = st26[L[0]]; if (!s) return;
        var xi = clamp(Math.round(L[1]), 0, W - 1), yi = clamp(Math.round(L[2]), 0, H - 1);
        var done = N[yi * W + xi] < b, ratio = done ? s.actualRatio : s.forecastRatio;
        var t1 = L[0], t2 = ratio.toFixed(1) + '×';
        ctx.lineWidth = fs * 0.32; ctx.strokeStyle = 'rgba(11,9,8,0.92)'; ctx.fillStyle = '#f3ece2';
        ctx.strokeText(t1, L[1], L[2] - fs * 0.15); ctx.fillText(t1, L[1], L[2] - fs * 0.15);
        ctx.font = '600 ' + Math.round(fs * 1.12) + 'px "Geist Mono", ui-monospace, monospace';
        ctx.strokeText(t2, L[1], L[2] + fs * 1.05); ctx.fillText(t2, L[1], L[2] + fs * 1.05);
        ctx.font = '500 ' + fs + 'px "Geist Mono", ui-monospace, monospace';
      });
    }
    function set(p) {
      var b = smooth((p - 0.24) / (0.6 - 0.24)) * 1.1 - 0.05;
      b = Math.round(b * 400) / 400;
      cur = b;
      if (b === last || !N) return;
      last = b; paint(b);
      host.setAttribute('data-sc-verify-state', 'burn:' + clamp(b, 0, 1).toFixed(2));
    }
    return { resize: resize, set: set };
  }

  // ==================================================================== slate
  function slate() {
    var nav = $('#slate'), links = $$('a', nav);
    var secs = $$('main > section');
    var chapterOf = function (s) { return s.id || (s.previousElementSibling && chapterOf(s.previousElementSibling)); };
    var tick = false;
    function upd() {
      tick = false;
      var mid = innerHeight * 0.45, curId = null;
      for (var i = 0; i < secs.length; i++) {
        var r = secs[i].getBoundingClientRect();
        if (r.top <= mid && r.bottom > mid) { curId = chapterOf(secs[i]); break; }
      }
      nav.classList.toggle('is-on', !!curId && curId !== 'open');
      var overPlate = $$('.plate').some(function (pl) { var r = pl.getBoundingClientRect(); return r.top < innerHeight * 0.55 && r.bottom > innerHeight * 0.45; });
      nav.classList.toggle('is-over-plate', overPlate);
      links.forEach(function (a) { a.setAttribute('aria-current', a.getAttribute('href') === '#' + curId ? 'true' : 'false'); });
    }
    addEventListener('scroll', function () { if (!tick) { tick = true; requestAnimationFrame(upd); } }, { passive: true });
    upd();
  }
})();
