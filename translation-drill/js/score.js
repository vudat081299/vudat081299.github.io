/* =============================================================================
   CHẤM ĐIỂM — câu người học gõ so với câu mẫu.

   1. Chuẩn hoá: chữ thường, bỏ dấu câu, mở dạng rút gọn (don't → do not, it's → it is), bỏ dấu ngăn
      hàng nghìn (250,000 = 250000).
   2. Tách từ. Hai từ khớp đủ khi giống hệt; khớp một phần khi cùng dài ≥ 3 chữ và độ giống
      (1 − khoảng cách sửa / độ dài từ dài hơn) ≥ 0,75 — bắt lỗi gõ (recieve) và đuôi (report/reports).
   3. Dóng hai câu theo thứ tự (LCS có trọng số): chọn tập cặp từ khớp, không bắt chéo, tổng điểm lớn nhất.
   4. Điểm = 2 × tổng điểm khớp / (số từ câu gõ + số từ câu mẫu)  — hệ số Dice, tức F1 của độ chính xác
      và độ phủ. Thiếu từ hay thừa từ đều bị trừ; đảo thứ tự từ cũng bị trừ.
   5. Câu mẫu có nhiều cách nói (ngăn bằng `|` hoặc xuống dòng): lấy cách cho điểm cao nhất.

   Chạy được trong trình duyệt (window.TDScore) và Node (module.exports) — cổng: tools/test-score.cjs.
   ========================================================================== */
(function (root) {
  'use strict';

  var NEAR = 0.75;      // ngưỡng khớp một phần
  var NEAR_MIN = 3;     // từ ngắn hơn chỉ khớp khi giống hệt (a/an, is/it)

  // Thứ tự có nghĩa: dạng bất quy tắc trước dạng chung.
  var CONTRACTIONS = [
    [/\bwon't\b/g, 'will not'],
    [/\bcan't\b/g, 'can not'],
    [/\bcannot\b/g, 'can not'],
    [/\bshan't\b/g, 'shall not'],
    [/\bain't\b/g, 'is not'],
    [/\blet's\b/g, 'let us'],
    [/n't\b/g, ' not'],
    [/'re\b/g, ' are'],
    [/'ve\b/g, ' have'],
    [/'ll\b/g, ' will'],
    [/'m\b/g, ' am'],
    [/'d\b/g, ' would'],
    // 's chỉ mở với đại từ / từ hỏi; còn lại là sở hữu (John's) và giữ nguyên.
    [/\b(it|that|what|there|here|he|she|who|where|how|this)'s\b/g, '$1 is']
  ];

  /** Một từ gốc → các token đã chuẩn hoá (có thể 0, 1 hoặc nhiều). */
  function normWord(w) {
    var s = String(w).normalize('NFKC').toLowerCase().replace(/[‘’ʼ`´]/g, "'");
    for (var k = 0; k < CONTRACTIONS.length; k++) s = s.replace(CONTRACTIONS[k][0], CONTRACTIONS[k][1]);
    s = s.replace(/(\d)[,.](?=\d{3}\b)/g, '$1');   // 250,000 = 250.000 = 250000
    s = s.replace(/[^a-z0-9'À-ɏ]+/g, ' ');
    return s.split(' ')
      .map(function (t) { return t.replace(/^'+|'+$/g, ''); })
      .filter(Boolean);
  }

  /** Câu → { words: từ gốc để hiển thị, toks: [{ t: token, w: chỉ số từ gốc }] }. */
  function tokenize(text) {
    var words = String(text || '').trim().split(/\s+/).filter(Boolean);
    var toks = [];
    words.forEach(function (w, i) {
      normWord(w).forEach(function (t) { toks.push({ t: t, w: i }); });
    });
    return { words: words, toks: toks };
  }

  /** Khoảng cách sửa có tính đảo hai chữ cạnh nhau (Damerau, bản OSA). */
  function editDistance(a, b) {
    var n = a.length, m = b.length, d = [];
    for (var i = 0; i <= n; i++) { d[i] = [i]; }
    for (var j = 0; j <= m; j++) { d[0][j] = j; }
    for (i = 1; i <= n; i++) {
      for (j = 1; j <= m; j++) {
        var cost = a[i - 1] === b[j - 1] ? 0 : 1;
        d[i][j] = Math.min(d[i - 1][j] + 1, d[i][j - 1] + 1, d[i - 1][j - 1] + cost);
        if (i > 1 && j > 1 && a[i - 1] === b[j - 2] && a[i - 2] === b[j - 1]) {
          d[i][j] = Math.min(d[i][j], d[i - 2][j - 2] + 1);
        }
      }
    }
    return d[n][m];
  }

  /** Điểm khớp của hai token: 1, một phần trong [NEAR, 1), hoặc 0. */
  function tokenSim(a, b) {
    if (a === b) return 1;
    if (a.length < NEAR_MIN || b.length < NEAR_MIN) return 0;
    if (/\d/.test(a) || /\d/.test(b)) return 0;   // số sai là sai, không có "gần đúng"
    var s = 1 - editDistance(a, b) / Math.max(a.length, b.length);
    return s >= NEAR ? s : 0;
  }

  /** LCS có trọng số giữa hai dãy token → { weight, pairs: [[i, j, w]] }. */
  function align(u, s) {
    var n = u.length, m = s.length, dp = [], i, j;
    for (i = 0; i <= n; i++) { dp[i] = new Array(m + 1).fill(0); }
    var sim = [];
    for (i = 1; i <= n; i++) {
      sim[i] = [];
      for (j = 1; j <= m; j++) {
        var w = tokenSim(u[i - 1].t, s[j - 1].t);
        sim[i][j] = w;
        dp[i][j] = Math.max(dp[i - 1][j], dp[i][j - 1], w > 0 ? dp[i - 1][j - 1] + w : 0);
      }
    }
    var pairs = [];
    i = n; j = m;
    while (i > 0 && j > 0) {
      if (sim[i][j] > 0 && Math.abs(dp[i][j] - (dp[i - 1][j - 1] + sim[i][j])) < 1e-9) {
        pairs.push([i - 1, j - 1, sim[i][j]]); i--; j--;
      } else if (dp[i - 1][j] >= dp[i][j - 1]) { i--; }
      else { j--; }
    }
    pairs.reverse();
    return { weight: dp[n][m], pairs: pairs };
  }

  /** Chấm một câu gõ với một câu mẫu. */
  function score(user, sample) {
    var U = tokenize(user), S = tokenize(sample);
    var n = U.toks.length, m = S.toks.length;
    var al = n && m ? align(U.toks, S.toks) : { weight: 0, pairs: [] };
    var value = n + m ? (2 * al.weight) / (n + m) : 0;

    // Trạng thái từng từ gốc của câu mẫu: ok (khớp đủ), near (khớp một phần), miss (thiếu), plain (dấu câu).
    var sTok = new Array(m).fill(0), sGot = new Array(m).fill(-1), uHit = new Array(n).fill(false);
    al.pairs.forEach(function (p) { sTok[p[1]] = p[2]; sGot[p[1]] = p[0]; uHit[p[0]] = true; });

    var sampleWords = S.words.map(function (text) { return { text: text, status: 'plain', got: [] }; });
    var seen = S.words.map(function () { return []; });
    S.toks.forEach(function (tk, j) { seen[tk.w].push(j); });
    seen.forEach(function (js, wi) {
      if (!js.length) return;
      var ws = js.map(function (j) { return sTok[j]; });
      var all = ws.every(function (w) { return w === 1; });
      var none = ws.every(function (w) { return w === 0; });
      var sw = sampleWords[wi];
      sw.status = all ? 'ok' : none ? 'miss' : 'near';
      if (sw.status === 'near') {
        js.forEach(function (j) {
          if (sGot[j] < 0) return;
          var word = U.words[U.toks[sGot[j]].w];
          if (sw.got.indexOf(word) < 0) sw.got.push(word);
        });
      }
    });

    // Từ gốc của câu gõ không khớp token nào: thừa.
    var uw = U.words.map(function () { return { any: false, hit: false }; });
    U.toks.forEach(function (tk, i) { uw[tk.w].any = true; if (uHit[i]) uw[tk.w].hit = true; });
    var extra = U.words.filter(function (_, i) { return uw[i].any && !uw[i].hit; });

    return {
      score: Math.round(value * 100),
      value: value,
      matched: al.weight,
      userTokens: n,
      sampleTokens: m,
      sampleWords: sampleWords,
      extra: extra
    };
  }

  /** Tách các cách nói của câu mẫu. */
  function alternatives(en) {
    return String(en || '').split(/\s*\|\s*|\s*\n\s*/).map(function (s) { return s.trim(); }).filter(Boolean);
  }

  /** Chấm với mọi cách nói, giữ cách cho điểm cao nhất (bằng điểm thì giữ cách đứng trước). */
  function grade(user, en) {
    var alts = alternatives(en);
    var best = null, bestIdx = 0;
    alts.forEach(function (a, k) {
      var r = score(user, a);
      if (!best || r.value > best.value + 1e-12) { best = r; bestIdx = k; }
    });
    if (!best) best = score(user, '');
    best.alts = alts;
    best.best = bestIdx;
    return best;
  }

  var api = {
    NEAR: NEAR, normWord: normWord, tokenize: tokenize, editDistance: editDistance,
    tokenSim: tokenSim, align: align, score: score, alternatives: alternatives, grade: grade
  };
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  else root.TDScore = api;
})(this);
