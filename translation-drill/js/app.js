/* =============================================================================
   TRANSLATION DRILL — trạng thái, nạp bộ câu, vẽ chủ đề, chấm từng hàng.

   Dữ liệu
     deck   = { id, name, topics: [{ title, num, level, name, pairs: [{ n, k, vi, en }] }] }
              n là số thứ tự câu trong cả bộ (chỉ để hiện); k là khoá theo nội dung câu (băm vi + en).
              Tiến độ lưu theo k: thêm, bớt, đổi chỗ câu không làm lệch câu đã làm; sửa chữ một câu thì câu ấy làm lại.
     state  = localStorage['translation-drill'] = {
                topic:   { deckId: chỉ số chủ đề đang mở },
                answers: { deckId: { k: câu đã chấm } },
                drafts:  { deckId: { k: câu đang gõ, chưa chấm } },
                order:   { deckId: { chỉ số chủ đề: [thứ tự xáo trộn] } } }
     Bộ tự nạp: localStorage['translation-drill:deck'] (bộ mặc định thì không lưu, đọc lại từ file).

   Phím trong ô gõ: Enter chấm rồi xuống câu sau; ↑ ở đầu ô / ↓ ở cuối ô đổi câu; Esc rời ô.
   Rời ô (blur) cũng chấm.
   ========================================================================== */
(function () {
  'use strict';

  var S = window.TDScore;
  var KEY = 'translation-drill';
  var DECK_KEY = 'translation-drill:deck';
  var DEFAULT = { id: 'vi-en', url: 'data/vi-en.md', name: 'Câu tiếng Anh thực hành' };
  var HI = 85, MID = 60;          // ngưỡng tô điểm: ≥ 85 xanh, ≥ 60 đen, còn lại xám
  var CHUNK = 50;                 // bảng không có tiêu đề chủ đề thì cắt mỗi 50 câu một chủ đề
  var SHEETJS = 'https://cdn.sheetjs.com/xlsx-0.20.3/package/dist/xlsx.full.min.js';

  var $ = function (id) { return document.getElementById(id); };
  var fine = window.matchMedia && window.matchMedia('(pointer: fine)').matches;
  var motion = !(window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches);

  var state = loadState();
  var deck = null;
  var cur = 0;                     // chủ đề đang mở
  var order = null;                // thứ tự hiển thị khi xáo trộn (chỉ số trong topic.pairs)
  var results = {};                // n → kết quả chấm (bộ nhớ đệm)

  /* ---------------------------------------------------------------- lưu ---- */
  function loadState() {
    try {
      var s = JSON.parse(localStorage.getItem(KEY));
      if (s && typeof s === 'object') {
        return { topic: s.topic || {}, answers: s.answers || {}, drafts: s.drafts || {}, order: s.order || {} };
      }
    } catch (e) { /* bộ nhớ hỏng: bắt đầu lại */ }
    return { topic: {}, answers: {}, drafts: {}, order: {} };
  }
  var saveTimer = 0;
  function writeState() {
    clearTimeout(saveTimer); saveTimer = 0;
    try { localStorage.setItem(KEY, JSON.stringify(state)); }
    catch (e) { toast('Không lưu được tiến độ: bộ nhớ trình duyệt đầy.'); }
  }
  function save() {
    clearTimeout(saveTimer);
    saveTimer = setTimeout(writeState, 150);
  }
  function answers() { return state.answers[deck.id] || (state.answers[deck.id] = {}); }
  function drafts() { return state.drafts[deck.id] || (state.drafts[deck.id] = {}); }
  function orders() { return state.order[deck.id] || (state.order[deck.id] = {}); }

  /* ----------------------------------------------------------- đọc file ---- */
  function clean(s) {
    return String(s == null ? '' : s)
      .replace(/<br\s*\/?>/gi, ' ')
      .replace(/\*\*|__|`/g, '')
      .replace(/\s+/g, ' ')
      .trim();
  }
  function isSep(cells) { return cells.length && cells.every(function (c) { return /^:?-{2,}:?$/.test(c.trim()); }); }
  function splitRow(line) {
    var s = line.trim().replace(/^\|/, '').replace(/\|$/, '');
    var out = [], buf = '';
    for (var i = 0; i < s.length; i++) {
      if (s[i] === '\\' && s[i + 1] === '|') { buf += '|'; i++; }
      else if (s[i] === '|') { out.push(buf.trim()); buf = ''; }
      else buf += s[i];
    }
    out.push(buf.trim());
    return out;
  }

  var VI_HEAD = /^(tiếng việt|tieng viet|vietnamese|việt|viet|vi|vn|câu|cau)$/i;
  var EN_HEAD = /^(english|tiếng anh|tieng anh|anh|en|eng|answer|đáp án|dap an)$/i;

  /** Chọn cột Việt / Anh: theo tên cột nếu có, không thì hai cột đầu không phải toàn số. */
  function pickCols(rows) {
    var head = rows[0] || [];
    var vi = -1, en = -1;
    head.forEach(function (c, i) {
      var t = clean(c);
      if (vi < 0 && VI_HEAD.test(t)) vi = i;
      else if (en < 0 && EN_HEAD.test(t)) en = i;
    });
    if (vi >= 0 && en >= 0) return { vi: vi, en: en, skipHead: true };
    var width = rows.reduce(function (w, r) { return Math.max(w, r.length); }, 0);
    var cols = [];
    for (var c = 0; c < width && cols.length < 2; c++) {
      var any = false, allNum = true;
      rows.forEach(function (r) {
        var v = clean(r[c]);
        if (v) { any = true; if (!/^[\d.,#\s]+$/.test(v)) allNum = false; }
      });
      if (any && !allNum) cols.push(c);
    }
    return { vi: cols[0], en: cols[1], skipHead: false };
  }

  function rowsToPairs(rows) {
    rows = rows.filter(function (r) { return r && r.some(function (c) { return clean(c); }); });
    if (!rows.length) return { pairs: [], skipped: 0 };
    var cols = pickCols(rows);
    if (cols.vi == null || cols.en == null) return { pairs: [], skipped: rows.length };
    var pairs = [], skipped = 0;
    rows.slice(cols.skipHead ? 1 : 0).forEach(function (r) {
      var vi = clean(r[cols.vi]), en = clean(r[cols.en]);
      if (vi && en) pairs.push({ vi: vi, en: en });
      else skipped++;
    });
    return { pairs: pairs, skipped: skipped };
  }

  /** Markdown: `#` đầu là tên bộ, `##`… là chủ đề, bảng hai cột là câu. */
  function parseMarkdown(text, fallback) {
    var lines = text.split(/\r?\n/);
    var name = null, topics = [], t = null, table = [], skipped = 0;
    function flush() {
      if (!table.length) return;
      var r = rowsToPairs(table);
      skipped += r.skipped;
      if (r.pairs.length) {
        if (!t) { t = { title: fallback, pairs: [] }; topics.push(t); }
        t.pairs = t.pairs.concat(r.pairs);
      }
      table = [];
    }
    for (var i = 0; i < lines.length; i++) {
      var L = lines[i].trim();
      var h = /^(#{1,6})\s+(.+?)\s*#*$/.exec(L);
      if (h) {
        flush();
        if (h[1].length === 1 && name == null && !topics.length) { name = clean(h[2]); continue; }
        t = { title: clean(h[2]), pairs: [] }; topics.push(t);
        continue;
      }
      if (L.charAt(0) === '|') {
        var cells = splitRow(L);
        if (!isSep(cells)) table.push(cells);
      } else if (L) flush();
    }
    flush();
    return { name: name, topics: topics.filter(function (x) { return x.pairs.length; }), skipped: skipped };
  }

  /** CSV / TSV có ngoặc kép. */
  function parseDelimited(text, d) {
    var rows = [], row = [], f = '', q = false;
    for (var i = 0; i < text.length; i++) {
      var ch = text[i];
      if (q) {
        if (ch === '"' && text[i + 1] === '"') { f += '"'; i++; }
        else if (ch === '"') q = false;
        else f += ch;
      } else if (ch === '"' && f === '') q = true;
      else if (ch === d) { row.push(f); f = ''; }
      else if (ch === '\n' || ch === '\r') {
        if (ch === '\r' && text[i + 1] === '\n') i++;
        row.push(f); rows.push(row); row = []; f = '';
      } else f += ch;
    }
    if (f !== '' || row.length) { row.push(f); rows.push(row); }
    return rows;
  }

  function chunk(pairs, label) {
    if (!pairs.length) return [];
    if (pairs.length <= CHUNK * 2) return [{ title: label, pairs: pairs }];
    var out = [];
    for (var i = 0; i < pairs.length; i += CHUNK) {
      out.push({ title: 'Câu ' + (i + 1) + '–' + Math.min(i + CHUNK, pairs.length), pairs: pairs.slice(i, i + CHUNK) });
    }
    return out;
  }

  /** Chữ bất kỳ (file .md/.csv/.tsv/.txt hoặc chữ dán) → { name, topics, skipped }. */
  function parseText(text, label) {
    text = String(text).replace(/^﻿/, '');
    var lines = text.split(/\r?\n/).filter(function (l) { return l.trim(); });
    if (lines.some(function (l) { return /^\s*(\||#{1,6}\s)/.test(l); })) return parseMarkdown(text, label);
    var r;
    if (/\t/.test(text)) r = rowsToPairs(parseDelimited(text, '\t'));
    else if (lines.some(function (l) { return l.indexOf('|') > 0; })) {
      // "câu Việt | câu Anh | cách nói khác": phần đầu là Việt, phần còn lại là các cách nói tiếng Anh.
      r = { pairs: [], skipped: 0 };
      lines.forEach(function (l) {
        var p = l.split('|');
        var vi = clean(p.shift()), en = clean(p.join('|'));
        if (vi && en) r.pairs.push({ vi: vi, en: en }); else r.skipped++;
      });
    } else {
      var semi = (text.match(/;/g) || []).length, comma = (text.match(/,/g) || []).length;
      r = rowsToPairs(parseDelimited(text, semi > comma ? ';' : ','));
    }
    return { name: null, topics: chunk(r.pairs, label), skipped: r.skipped };
  }

  function loadScript(src) {
    return new Promise(function (ok, bad) {
      var s = document.createElement('script');
      s.src = src; s.onload = ok; s.onerror = function () { bad(new Error('Không tải được thư viện đọc Excel (cần mạng).')); };
      document.head.appendChild(s);
    });
  }

  function readFile(file) {
    var base = file.name.replace(/\.[^.]+$/, '');
    if (/\.xlsx?$/i.test(file.name)) {
      return (window.XLSX ? Promise.resolve() : loadScript(SHEETJS)).then(function () { return file.arrayBuffer(); })
        .then(function (buf) {
          var wb = window.XLSX.read(buf, { type: 'array' });
          var topics = [], skipped = 0;
          wb.SheetNames.forEach(function (sn) {
            var rows = window.XLSX.utils.sheet_to_json(wb.Sheets[sn], { header: 1, raw: false, defval: '' });
            var r = rowsToPairs(rows);
            skipped += r.skipped;
            // Nhiều sheet: mỗi sheet một chủ đề. Một sheet: cắt theo CHUNK.
            if (r.pairs.length) topics = topics.concat(wb.SheetNames.length > 1 ? [{ title: sn, pairs: r.pairs }] : chunk(r.pairs, base));
          });
          return { name: base, topics: topics, skipped: skipped };
        });
    }
    return file.text().then(function (t) {
      var d = parseText(t, base);
      if (!d.name) d.name = base;
      return d;
    });
  }

  /* ------------------------------------------------------------- bộ câu ---- */
  function hash(str) {
    var h = 5381;
    for (var i = 0; i < str.length; i++) h = ((h << 5) + h + str.charCodeAt(i)) | 0;
    return (h >>> 0).toString(36);
  }

  var TITLE = /^(\d+)[.)]\s*(?:([ABC][12](?:\s*[-–]\s*[ABC][12])?)\s*[-–:]\s*)?(.*?)(?:\s*\((?:câu|cau)[^)]*\))?$/i;

  /** Gắn số câu, tách số / cấp độ / tên từ tiêu đề chủ đề. */
  function build(id, name, rawTopics) {
    var n = 0;
    var topics = rawTopics.map(function (t, i) {
      var m = TITLE.exec(t.title) || [];
      return {
        title: t.title,
        num: m[1] ? m[1] : String(i + 1).padStart(2, '0'),
        level: m[2] ? m[2].replace(/\s*[-–]\s*/, '–').toUpperCase() : '',
        name: m[3] || t.title,
        pairs: t.pairs.map(function (p) { return { n: ++n, k: hash(p.vi + '\u0001' + p.en), vi: p.vi, en: p.en }; })
      };
    });
    return { id: id, name: name, topics: topics, total: n };
  }

  function useDeck(d) {
    deck = d;
    results = {};
    var a = answers();
    deck.topics.forEach(function (t) {
      t.pairs.forEach(function (p) { if (a[p.k]) results[p.k] = S.grade(a[p.k], p.en); });
    });
    var t = state.topic[deck.id];
    cur = typeof t === 'number' && t >= 0 && t < deck.topics.length ? t : 0;
    $('notice').hidden = true;
    renderSide();
    openTopic(cur, { focus: fine });
    updateTotal();
  }

  function loadDefault() {
    // file:// không fetch được; báo ngay thay vì để trình duyệt ghi lỗi vào console.
    if (location.protocol === 'file:') return Promise.reject(new Error('file'));
    return fetch(DEFAULT.url).then(function (r) {
      if (!r.ok) throw new Error('HTTP ' + r.status);
      return r.text();
    }).then(function (text) {
      var p = parseMarkdown(text, DEFAULT.name);
      useDeck(build(DEFAULT.id, p.name || DEFAULT.name, p.topics));
    });
  }

  function importDeck(p, label) {
    if (!p.topics.length) { toast('Không tìm thấy cặp câu nào. Cần hai cột: tiếng Việt, tiếng Anh.'); return false; }
    var raw = p.topics.map(function (t) { return { title: t.title, pairs: t.pairs.map(function (x) { return [x.vi, x.en]; }) }; });
    var id = 'u-' + hash(JSON.stringify(raw));
    var name = p.name || label;
    try { localStorage.setItem(DECK_KEY, JSON.stringify({ id: id, name: name, topics: raw })); }
    catch (e) { toast('Bộ câu quá lớn để lưu lại; lần sau mở trang phải nạp lại file.'); }
    useDeck(build(id, name, p.topics));
    var count = deck.total;
    toast('Đã nạp ' + count + ' câu, ' + deck.topics.length + ' chủ đề' + (p.skipped ? ' · bỏ ' + p.skipped + ' dòng thiếu cột' : '') + '.');
    return true;
  }

  function storedDeck() {
    try {
      var d = JSON.parse(localStorage.getItem(DECK_KEY));
      if (d && d.id && Array.isArray(d.topics) && d.topics.length) {
        return build(d.id, d.name, d.topics.map(function (t) {
          return { title: t.title, pairs: t.pairs.map(function (x) { return { vi: x[0], en: x[1] }; }) };
        }));
      }
    } catch (e) { /* bỏ bộ hỏng */ }
    return null;
  }

  /* ------------------------------------------------------- cột chủ đề ---- */
  function topicStats(t) {
    var done = 0, sum = 0, hi = 0;
    t.pairs.forEach(function (p) {
      var r = results[p.k];
      if (r) { done++; sum += r.score; if (r.score >= HI) hi++; }
    });
    return { done: done, total: t.pairs.length, avg: done ? Math.round(sum / done) : 0, hi: hi };
  }

  function renderSide() {
    $('deckname').textContent = deck.name;
    $('deckmeta').textContent = deck.total.toLocaleString('vi-VN') + ' câu · ' + deck.topics.length + ' chủ đề';
    $('deckcur').textContent = deck.name;
    var nav = $('topics');
    nav.textContent = '';
    var groups = [], byKey = {};
    deck.topics.forEach(function (t, i) {
      var k = t.level ? t.level.slice(0, 2) : '';
      if (!byKey[k]) { byKey[k] = { key: k, items: [] }; groups.push(byKey[k]); }
      byKey[k].items.push(i);
    });
    var single = groups.length === 1 && !groups[0].key;
    groups.forEach(function (g) {
      var box = document.createElement('div');
      box.className = 'td-grp';
      if (!single) {
        var l = document.createElement('p');
        l.className = 'td-grp__l';
        l.textContent = (g.key || 'Khác') + ' · ' + g.items.length;
        box.appendChild(l);
      }
      g.items.forEach(function (i) {
        var t = deck.topics[i];
        var b = document.createElement('button');
        b.type = 'button'; b.className = 'td-ti'; b.dataset.t = i;
        b.innerHTML = '<span class="td-ti__n"></span><span class="td-ti__t"></span><span class="td-ti__c"></span>';
        b.children[0].textContent = t.num;
        b.children[1].textContent = t.name;
        if (t.level) {
          var lv = document.createElement('span');
          lv.className = 'td-ti__lv'; lv.textContent = t.level;
          b.children[1].appendChild(lv);
        }
        box.appendChild(b);
      });
      nav.appendChild(box);
    });
    deck.topics.forEach(function (_, i) { paintSideItem(i); });
  }

  function paintSideItem(i) {
    var b = document.querySelector('.td-ti[data-t="' + i + '"]');
    if (!b) return;
    var s = topicStats(deck.topics[i]);
    b.setAttribute('aria-current', i === cur ? 'true' : 'false');
    b.classList.toggle('is-started', s.done > 0);
    b.classList.toggle('is-done', s.done === s.total);
    b.style.setProperty('--p', (100 * s.done / s.total) + '%');
    b.children[2].textContent = s.done === s.total ? s.avg + '%' : s.done ? s.done + '/' + s.total : s.total;
    b.setAttribute('aria-label', deck.topics[i].num + '. ' + deck.topics[i].name + ' — ' +
      (s.done === s.total ? 'xong, trung bình ' + s.avg + '%' : s.done + ' trên ' + s.total + ' câu'));
  }

  function updateTotal() {
    var done = 0, sum = 0;
    Object.keys(results).forEach(function (n) { done++; sum += results[n].score; });
    var avg = done ? Math.round(sum / done) : 0;
    $('total').innerHTML = '<span><b></b> / <span></span> câu</span>' + (done ? '<span>TB <b></b></span>' : '');
    var bs = $('total').querySelectorAll('b');
    bs[0].textContent = done.toLocaleString('vi-VN');
    $('total').querySelector('span span').textContent = deck.total.toLocaleString('vi-VN');
    if (done) bs[1].textContent = avg + '%';
    $('totalbar').style.width = (100 * done / deck.total) + '%';
  }

  /* --------------------------------------------------------- một chủ đề ---- */
  function pad(n) { return String(n).padStart(String(deck.total).length, '0'); }

  function openTopic(i, opt) {
    opt = opt || {};
    cur = i;
    var saved = orders()[i];
    var size = deck.topics[i].pairs.length;
    order = Array.isArray(saved) && saved.length === size &&
      saved.slice().sort(function (x, y) { return x - y; }).every(function (v, k) { return v === k; }) ? saved : null;
    state.topic[deck.id] = i; save();
    var t = deck.topics[i];
    $('topic').hidden = false; $('how').hidden = false;
    $('t-eyebrow').textContent = 'Chủ đề ' + t.num + (t.level ? ' · ' + t.level : '');
    $('t-title').textContent = t.name;
    $('topicbtn-n').textContent = t.num;
    $('topicbtn-t').textContent = t.name;
    $('shuffle').setAttribute('aria-pressed', order ? 'true' : 'false');
    document.title = 'Translation Drill — ' + t.num + '. ' + t.name;
    renderList();
    deck.topics.forEach(function (_, k) { paintSideItem(k); });
    var cb = document.querySelector('.td-ti[data-t="' + i + '"]');
    if (cb && cb.scrollIntoView) cb.scrollIntoView({ block: 'nearest' });
    closeSide();
    if (opt.scroll !== false) window.scrollTo({ top: 0, behavior: 'instant' in window ? 'instant' : 'auto' });
    if (opt.focus) focusFirstOpen();
  }

  function rows() { return Array.prototype.slice.call($('list').children); }

  function renderList() {
    var t = deck.topics[cur];
    var idx = order || t.pairs.map(function (_, k) { return k; });
    var list = $('list'), tpl = $('row-tpl').content;
    var a = answers(), dr = drafts();
    list.textContent = '';
    idx.forEach(function (k) {
      var p = t.pairs[k];
      var li = tpl.firstElementChild.cloneNode(true);
      li.dataset.k = p.k;
      li.querySelector('.td-row__n').textContent = pad(p.n);
      li.querySelector('.td-vi').textContent = p.vi;
      var ta = li.querySelector('.td-input');
      ta.setAttribute('aria-label', 'Câu ' + p.n + ' bằng tiếng Anh: ' + p.vi);
      ta.dataset.committed = a[p.k] || '';
      ta.value = dr[p.k] != null ? dr[p.k] : ta.dataset.committed;
      list.appendChild(li);
      if (results[p.k]) paint(li, results[p.k], false);
      if (results[p.k] && ta.value.trim() !== ta.dataset.committed) li.classList.add('is-stale');
    });
    requestAnimationFrame(function () { list.querySelectorAll('.td-input').forEach(autosize); });
    updateTopic();
  }

  function autosize(ta) {
    ta.style.height = 'auto';
    ta.style.height = (ta.scrollHeight + ta.offsetHeight - ta.clientHeight) + 'px';
  }

  function pairOf(li) {
    var key = li.dataset.k;
    var t = deck.topics[cur];
    for (var k = 0; k < t.pairs.length; k++) if (t.pairs[k].k === key) return t.pairs[k];
    return null;
  }

  function level(score) { return score >= HI ? 'hi' : score >= MID ? 'mid' : 'lo'; }
  function verdict(score) {
    return score >= 95 ? 'chuẩn' : score >= HI ? 'rất sát' : score >= MID ? 'gần đúng' : score >= 30 ? 'còn xa' : 'lệch';
  }

  /** Vẽ kết quả của một hàng: điểm, câu mẫu tô từng từ, từ thừa, cách nói khác. */
  function paint(li, r, fresh) {
    li.classList.add('is-done');
    li.classList.remove('is-stale');
    li.dataset.lv = level(r.score);
    var v = li.querySelector('.td-score__v');
    v.innerHTML = '';
    v.appendChild(document.createTextNode(r.score));
    var sm = document.createElement('small'); sm.textContent = '%'; v.appendChild(sm);
    li.querySelector('.td-score__bar i').style.width = r.score + '%';
    li.querySelector('.td-score__lbl').textContent = verdict(r.score);

    var res = li.querySelector('.td-res');
    var sample = res.querySelector('.td-sample');
    sample.textContent = '';
    r.sampleWords.forEach(function (w, k) {
      if (k) sample.appendChild(document.createTextNode(' '));
      var s = document.createElement('span');
      s.className = 'td-w ' + w.status;
      s.textContent = w.text;
      if (w.status === 'near') s.title = 'Bạn gõ: ' + w.got.join(' ');
      if (w.status === 'miss') s.title = 'Thiếu';
      sample.appendChild(s);
    });
    res.querySelectorAll('.td-res__line.is-extra').forEach(function (x) { x.remove(); });
    if (r.extra.length) {
      var ex = line('Thừa', 'td-extra');
      r.extra.forEach(function (w, k) {
        if (k) ex.p.appendChild(document.createTextNode(' '));
        var s = document.createElement('s'); s.textContent = w; ex.p.appendChild(s);
      });
      res.appendChild(ex.el);
    }
    var others = r.alts.filter(function (_, k) { return k !== r.best; });
    if (others.length) {
      var al = line('Hoặc', 'td-alts');
      al.p.textContent = others.join('  ·  ');
      al.p.lang = 'en';
      res.appendChild(al.el);
    }
    res.hidden = false;
    res.classList.toggle('is-new', !!fresh);
  }
  function line(k, cls) {
    var el = document.createElement('div');
    el.className = 'td-res__line is-extra';
    var key = document.createElement('span'); key.className = 'td-res__k'; key.textContent = k;
    var p = document.createElement('p'); p.className = cls;
    el.appendChild(key); el.appendChild(p);
    return { el: el, p: p };
  }

  function unpaint(li) {
    li.classList.remove('is-done', 'is-stale');
    delete li.dataset.lv;
    li.querySelector('.td-res').hidden = true;
  }

  /** Chấm một hàng nếu chữ đã đổi kể từ lần chấm trước. */
  function commit(li) {
    var ta = li.querySelector('.td-input');
    var text = ta.value.trim();
    if (text === ta.dataset.committed && (text === '' || results[li.dataset.k])) {
      li.classList.remove('is-stale');
      if (drafts()[li.dataset.k] != null) { delete drafts()[li.dataset.k]; save(); }
      return;
    }
    var p = pairOf(li);
    if (!p) return;
    ta.dataset.committed = text;
    var a = answers();
    delete drafts()[p.k];
    if (!text) {
      delete a[p.k]; delete results[p.k];
      unpaint(li);
    } else {
      a[p.k] = text;
      results[p.k] = S.grade(text, p.en);
      paint(li, results[p.k], true);
    }
    save();
    updateTopic();
    paintSideItem(cur);
    updateTotal();
  }

  function updateTopic() {
    var s = topicStats(deck.topics[cur]);
    var meta = $('t-meta');
    meta.innerHTML = '<b></b> câu';
    meta.firstChild.textContent = s.total;
    if (s.done) {
      meta.appendChild(document.createTextNode(' · đã làm ' + s.done + ' · TB '));
      var b = document.createElement('b'); b.textContent = s.avg + '%'; meta.appendChild(b);
    }
    $('sum').hidden = !s.done;
    $('sum').classList.toggle('is-complete', s.done === s.total);
    $('s-done').textContent = s.done + '/' + s.total;
    $('s-avg').textContent = s.avg + '%';
    $('s-hi').textContent = s.hi;
    var low = s.done - s.hi;
    $('retry-low').hidden = !low;
    $('retry-low').textContent = 'Làm lại ' + low + ' câu dưới ' + HI + '%';
    $('export').hidden = !low && !wrongPairs(true).length;
    $('next').hidden = cur >= deck.topics.length - 1;
  }

  /* ------------------------------------------------------- di chuyển ---- */
  function setActive(li) {
    rows().forEach(function (r) { r.classList.toggle('is-active', r === li); });
  }
  function focusRow(li, toEnd) {
    var ta = li.querySelector('.td-input');
    ta.focus({ preventScroll: true });
    if (toEnd !== false) { var e = ta.value.length; ta.setSelectionRange(e, e); }
    li.scrollIntoView({ block: 'center', behavior: motion ? 'smooth' : 'auto' });
  }
  function focusFirstOpen() {
    var list = rows();
    var li = list.filter(function (r) { return !r.querySelector('.td-input').value.trim(); })[0] || list[0];
    if (li) {
      li.querySelector('.td-input').focus({ preventScroll: true });
      if (list.indexOf(li) > 0) li.scrollIntoView({ block: 'center' });
    }
  }

  var list = $('list');
  list.addEventListener('keydown', function (e) {
    var ta = e.target.closest('.td-input');
    if (!ta || e.isComposing || e.keyCode === 229) return;
    var li = ta.closest('.td-row');
    var all = rows(), i = all.indexOf(li);
    if (e.key === 'Enter' && (e.shiftKey || e.altKey)) {
      e.preventDefault();               // câu trả lời là một dòng: không chèn xuống dòng
    } else if (e.key === 'Enter' && !e.ctrlKey && !e.metaKey) {
      e.preventDefault();
      commit(li);
      if (i + 1 < all.length) focusRow(all[i + 1]);
      else {
        ta.blur();
        var nx = $('next');
        var target = nx.hidden ? $('sum') : nx;
        $('sum').scrollIntoView({ block: 'center', behavior: motion ? 'smooth' : 'auto' });
        if (!nx.hidden) nx.focus({ preventScroll: true });
        else target.setAttribute('tabindex', '-1'), target.focus({ preventScroll: true });
      }
    } else if (e.key === 'ArrowUp' && ta.selectionStart === 0 && ta.selectionEnd === 0 && i > 0) {
      e.preventDefault(); focusRow(all[i - 1]);
    } else if (e.key === 'ArrowDown' && ta.selectionStart === ta.value.length && i + 1 < all.length) {
      e.preventDefault(); focusRow(all[i + 1]);
    } else if (e.key === 'Escape') {
      ta.blur();
    }
  });
  list.addEventListener('input', function (e) {
    var ta = e.target.closest('.td-input');
    if (!ta) return;
    if (/[\r\n]/.test(ta.value)) {    // dán chữ nhiều dòng: gộp thành một dòng
      var at = ta.selectionStart;
      ta.value = ta.value.replace(/\s*[\r\n]+\s*/g, ' ');
      ta.setSelectionRange(Math.min(at, ta.value.length), Math.min(at, ta.value.length));
    }
    autosize(ta);
    var li = ta.closest('.td-row');
    if (li.classList.contains('is-done')) li.classList.toggle('is-stale', ta.value.trim() !== ta.dataset.committed);
    // Lưu câu đang gõ dở ngay khi gõ: tải lại trang, tắt tab hay hết pin vẫn còn.
    var dr = drafts();
    if (ta.value.trim() === ta.dataset.committed) delete dr[li.dataset.k]; else dr[li.dataset.k] = ta.value;
    save();
  });
  list.addEventListener('focusin', function (e) {
    var li = e.target.closest('.td-row');
    if (li) setActive(li);
  });
  list.addEventListener('focusout', function (e) {
    var ta = e.target.closest('.td-input');
    if (!ta) return;
    commit(ta.closest('.td-row'));
    var li = ta.closest('.td-row');
    setTimeout(function () { if (!list.contains(document.activeElement)) li.classList.remove('is-active'); }, 0);
  });
  window.addEventListener('resize', function () { list.querySelectorAll('.td-input').forEach(autosize); });
  // Đóng / tải lại trang: ghi ngay phần còn chờ. Câu đang gõ ở lại là bản nháp, không bị chấm.
  window.addEventListener('pagehide', function () { if (saveTimer) writeState(); });

  /* ------------------------------------------------------------ nút ---- */
  $('topics').addEventListener('click', function (e) {
    var b = e.target.closest('.td-ti');
    if (b) openTopic(+b.dataset.t, { focus: fine });
  });
  $('next').addEventListener('click', function () { if (cur + 1 < deck.topics.length) openTopic(cur + 1, { focus: true }); });
  $('shuffle').addEventListener('click', function () {
    var on = this.getAttribute('aria-pressed') !== 'true';
    var t = deck.topics[cur];
    if (on) {
      order = t.pairs.map(function (_, k) { return k; });
      for (var k = order.length - 1; k > 0; k--) {
        var j = Math.floor(Math.random() * (k + 1)), x = order[k]; order[k] = order[j]; order[j] = x;
      }
    } else order = null;
    if (order) orders()[cur] = order; else delete orders()[cur];
    save();
    this.setAttribute('aria-pressed', on ? 'true' : 'false');
    renderList();
    if (fine) focusFirstOpen();
  });
  function clearRows(filter, ask) {
    var t = deck.topics[cur], a = answers(), dr = drafts();
    var hit = t.pairs.filter(function (p) { return results[p.k] && filter(results[p.k]); });
    if (!hit.length) return;
    if (ask && !window.confirm(ask.replace('{n}', hit.length))) return;
    hit.forEach(function (p) { delete a[p.k]; delete dr[p.k]; delete results[p.k]; });
    save();
    renderList(); paintSideItem(cur); updateTotal();
    var first = rows().filter(function (r) { return !r.querySelector('.td-input').value; })[0];
    if (first) focusRow(first);
  }
  $('reset').addEventListener('click', function () {
    clearRows(function () { return true; }, 'Xoá {n} câu đã làm trong chủ đề này?');
  });
  $('retry-low').addEventListener('click', function () {
    clearRows(function (r) { return r.score < HI; }, null);
  });

  /* Ngăn kéo chủ đề ở màn hẹp. */
  function openSide() {
    if (!deck) { openDlg(); return; }   // chưa có bộ câu: ngăn kéo rỗng vô ích, mở hộp nạp file
    $('side').classList.add('is-open'); $('scrim').hidden = false;
    $('topicbtn').setAttribute('aria-expanded', 'true');
    document.documentElement.classList.add('td-locked');
    var c = document.querySelector('.td-ti[aria-current="true"]');
    if (c) { c.scrollIntoView({ block: 'center' }); c.focus({ preventScroll: true }); }
  }
  function closeSide() {
    if (!$('side').classList.contains('is-open')) return;
    $('side').classList.remove('is-open'); $('scrim').hidden = true;
    $('topicbtn').setAttribute('aria-expanded', 'false');
    document.documentElement.classList.remove('td-locked');
    if ($('side').contains(document.activeElement)) $('topicbtn').focus({ preventScroll: true });
  }
  $('topicbtn').addEventListener('click', openSide);
  $('sideclose').addEventListener('click', closeSide);
  $('scrim').addEventListener('click', closeSide);
  document.addEventListener('keydown', function (e) { if (e.key === 'Escape') closeSide(); });

  /* Theme: nút chỉ thắng sau khi người dùng bấm (REPO-024). */
  $('theme').addEventListener('click', function () {
    var dark = document.documentElement.classList.toggle('dark');
    try { localStorage.setItem('hub-theme', dark ? 'dark' : 'light'); } catch (e) {}
    $('theme-color').setAttribute('content', dark ? '#090b0a' : '#f5f6f3');
  });

  /* ------------------------------------------------- xuất câu sai ---- */
  // Câu "sai" = đã chấm và dưới HI, cùng ngưỡng với nút "Làm lại câu dưới 85%".
  var PROMPT = 'Đây là các câu tôi dịch từ tiếng Việt sang tiếng Anh bị sai. Hãy đọc từng câu, chỉ ra lỗi của tôi ' +
    '(ngữ pháp, từ vựng, cách diễn đạt), giải thích vì sao sai và đưa ra câu đúng, tự nhiên. Cuối cùng tóm tắt ' +
    'những lỗi tôi hay lặp lại.';
  var PROMPT_SAMPLE = ' Cột "Câu mẫu" chỉ là một cách dịch tham khảo: câu nào tôi dịch vẫn đúng thì nói rõ.';
  var exp = { all: false };
  var errdlg = $('errdlg');

  function wrongPairs(all) {
    var out = [];
    (all ? deck.topics : [deck.topics[cur]]).forEach(function (t) {
      t.pairs.forEach(function (p) { var r = results[p.k]; if (r && r.score < HI) out.push(p); });
    });
    return out;
  }
  function mdCell(s) { return String(s).replace(/\s*\n\s*/g, ' ').replace(/\|/g, '\\|').trim(); }
  function wrongTable() {
    var withSample = $('exp-sample').checked, a = answers();
    var rowsMd = wrongPairs(exp.all).map(function (p) {
      var c = [p.vi, a[p.k]];
      if (withSample) { var r = results[p.k]; c.push(r.alts[r.best] || p.en); }
      return '| ' + c.map(mdCell).join(' | ') + ' |';
    });
    if (!rowsMd.length) return '';
    var head = withSample ? ['Tiếng Việt', 'Tôi dịch', 'Câu mẫu'] : ['Tiếng Việt', 'Tôi dịch'];
    return ['| ' + head.join(' | ') + ' |', '|' + head.map(function () { return '---'; }).join('|') + '|']
      .concat(rowsMd).join('\n');
  }
  function paintExport() {
    $('exp-topic').setAttribute('aria-pressed', exp.all ? 'false' : 'true');
    $('exp-all').setAttribute('aria-pressed', exp.all ? 'true' : 'false');
    $('exp-topic').textContent = 'Chủ đề này · ' + wrongPairs(false).length;
    $('exp-all').textContent = 'Cả bộ · ' + wrongPairs(true).length;
    var md = wrongTable();
    $('exp-out').value = md || 'Không có câu nào dưới ' + HI + '%.';
    $('exp-copy').disabled = $('exp-prompt').disabled = !md;
  }
  function copyText(text, n) {
    function done() { toast('Đã chép ' + n + ' câu.'); }
    if (navigator.clipboard && window.isSecureContext) {
      navigator.clipboard.writeText(text).then(done, fallback);
    } else fallback();
    function fallback() {
      var ta = $('exp-out'), keep = ta.value;
      ta.value = text; ta.select();
      var ok = false; try { ok = document.execCommand('copy'); } catch (e) { ok = false; }
      ta.value = keep;
      if (ok) done(); else toast('Trình duyệt chặn chép: bôi đen bảng rồi bấm Ctrl+C.');
    }
  }
  $('export').addEventListener('click', function () {
    exp.all = !wrongPairs(false).length;
    paintExport();
    if (errdlg.showModal) errdlg.showModal(); else errdlg.setAttribute('open', '');
  });
  $('exp-topic').addEventListener('click', function () { exp.all = false; paintExport(); });
  $('exp-all').addEventListener('click', function () { exp.all = true; paintExport(); });
  $('exp-sample').addEventListener('change', paintExport);
  $('exp-copy').addEventListener('click', function () { copyText(wrongTable(), wrongPairs(exp.all).length); });
  $('exp-prompt').addEventListener('click', function () {
    var p = PROMPT + ($('exp-sample').checked ? PROMPT_SAMPLE : '');
    copyText(p + '\n\n' + wrongTable(), wrongPairs(exp.all).length);
  });
  function closeErr() { if (errdlg.close) errdlg.close(); else errdlg.removeAttribute('open'); }
  $('expclose').addEventListener('click', closeErr);
  errdlg.addEventListener('click', function (e) { if (e.target === errdlg) closeErr(); });

  /* ------------------------------------------------------ nạp bộ câu ---- */
  var dlg = $('deckdlg');
  function openDlg() { if (dlg.showModal) dlg.showModal(); else dlg.setAttribute('open', ''); }
  function closeDlg() { if (dlg.close) dlg.close(); else dlg.removeAttribute('open'); }
  $('deckbtn').addEventListener('click', openDlg);
  $('dlgclose').addEventListener('click', closeDlg);
  dlg.addEventListener('click', function (e) { if (e.target === dlg) closeDlg(); });

  function takeFile(file) {
    if (!file) return;
    readFile(file).then(function (p) {
      if (importDeck(p, file.name.replace(/\.[^.]+$/, ''))) closeDlg();
    }).catch(function (err) { toast(err.message || 'Không đọc được file.'); });
  }
  $('file').addEventListener('change', function () { takeFile(this.files[0]); this.value = ''; });
  $('pastego').addEventListener('click', function () {
    var text = $('paste').value;
    if (!text.trim()) { $('paste').focus(); return; }
    if (importDeck(parseText(text, 'Bộ câu đã dán'), 'Bộ câu đã dán')) { $('paste').value = ''; closeDlg(); }
  });
  $('usedefault').addEventListener('click', function () {
    try { localStorage.removeItem(DECK_KEY); } catch (e) {}
    loadDefault().then(closeDlg, function () { showFileNotice(); closeDlg(); });
  });

  var drop = $('drop');
  ['dragenter', 'dragover'].forEach(function (ev) {
    drop.addEventListener(ev, function () { drop.classList.add('is-over'); });
  });
  ['dragleave', 'drop'].forEach(function (ev) {
    drop.addEventListener(ev, function () { drop.classList.remove('is-over'); });
  });

  // Thả file bất kỳ đâu trên trang.
  var depth = 0;
  function hasFiles(e) { return e.dataTransfer && Array.prototype.indexOf.call(e.dataTransfer.types || [], 'Files') >= 0; }
  window.addEventListener('dragenter', function (e) { if (hasFiles(e) && !dlg.open) { depth++; $('dropall').hidden = false; } });
  window.addEventListener('dragleave', function () { if (--depth <= 0) { depth = 0; $('dropall').hidden = true; } });
  window.addEventListener('dragover', function (e) { if (hasFiles(e)) e.preventDefault(); });
  window.addEventListener('drop', function (e) {
    if (!hasFiles(e)) return;
    e.preventDefault(); depth = 0; $('dropall').hidden = true;
    takeFile(e.dataTransfer.files[0]);
  });

  var toastTimer = 0;
  function toast(msg) {
    var t = $('toast');
    t.textContent = msg; t.classList.add('is-on');
    clearTimeout(toastTimer);
    toastTimer = setTimeout(function () { t.classList.remove('is-on'); }, 3600);
  }

  /* ------------------------------------------------------- khởi động ---- */
  function showFileNotice() {
    var n = $('notice');
    n.hidden = false;
    n.innerHTML = '<h2>Chưa nạp được bộ câu mặc định</h2>' + (location.protocol === 'file:'
      ? '<p>Trang đang mở bằng <code>file://</code> nên trình duyệt chặn đọc file dữ liệu. Chạy ' +
        '<code>python3 -m http.server</code> ở gốc repo rồi mở <code>http://localhost:8000/translation-drill/</code>, ' +
        'hoặc nạp file của bạn ngay.</p>'
      : '<p>Không tải được <code>' + DEFAULT.url + '</code>. Kiểm tra mạng rồi tải lại trang, hoặc nạp file của bạn ngay.</p>');
    var b = document.createElement('button');
    b.className = 'td-btn is-primary'; b.type = 'button'; b.textContent = 'Nạp file bộ câu';
    b.addEventListener('click', openDlg);
    n.appendChild(b);
    $('deckname').textContent = 'Chưa có bộ câu';
  }

  var mine = storedDeck();
  if (mine) useDeck(mine);
  else loadDefault().catch(showFileNotice);

  // Cho cổng / smoke gọi thẳng.
  window.TDApp = { parseText: parseText, parseMarkdown: parseMarkdown, rowsToPairs: rowsToPairs };
})();
