#!/usr/bin/env python3
"""Kiểm phép tính, danh mục và trạng thái biên của các mô phỏng. Cần Node.js trong PATH."""

import json
import subprocess
from pathlib import Path

PAGES = ['pages/probability-statistics.html']
ROOT = Path(__file__).resolve().parents[2]
PAGE = ROOT / PAGES[0]
CATALOGUE = PAGE.parent / 'data/probability-statistics.json'
html = PAGE.read_text(encoding='utf-8')
start = html.index("    'use strict';")
end = html.index('    // Navigation, language tooltips')
data = json.loads(CATALOGUE.read_text(encoding='utf-8'))
CHECKS = r"""
const assert = require('node:assert/strict');

const chapters = PS_LESSONS;
const lessons = chapters.flatMap(chapter => chapter.lessons);
assert.deepEqual(lessons.map(lesson => lesson.id).sort(), Object.keys(labs).sort());
// Lesson text may hold math as $…$; formula entries and formulas[].tex are TeX alone.
const DIACRITIC = /[À-ɏḀ-ỿ]/u;
function checkTex(tex, where) {
  assert.ok(!tex.includes('$'), where + ': TeX chứa $: ' + tex);
  let depth = 0;
  for (const char of tex.replace(/\\[{}]/g, '')) {
    depth += char === '{' ? 1 : char === '}' ? -1 : 0;
    assert.ok(depth >= 0, where + ': ngoặc nhọn lệch: ' + tex);
  }
  assert.equal(depth, 0, where + ': ngoặc nhọn lệch: ' + tex);
  // A bare % starts a TeX comment and hides the rest of the formula.
  assert.doesNotMatch(tex, /(^|[^\\])%/, where + ': % phải viết \\%: ' + tex);
  // Words go in \text{…}: a bare Vietnamese letter in math is set as an italic variable.
  const bare = tex.replace(/\\(?:text|mathrm|operatorname)\{[^{}]*\}/g, '');
  assert.doesNotMatch(bare, DIACRITIC, where + ': chữ tiếng Việt ngoài \\text{}: ' + tex);
}
function checkText(text, where) {
  assert.equal((text.match(/\$/g) || []).length % 2, 0, where + ': $ lẻ: ' + text);
  for (const part of text.split(MATH_SPLIT)) if (/^\$[^$]+\$$/.test(part)) checkTex(part.slice(1, -1), where);
}
const TEXT_FIELDS = ['brief', 'line', 'problem', 'explain', 'example', 'read', 'try', 'use', 'question', 'answer'];
for (const lesson of lessons) {
  // A text field is a string or a list of strings.
  const filled = value => (Array.isArray(value) ? value.length && value.every(filled) : typeof value === 'string' && value.trim());
  for (const field of ['name', 'vi', ...TEXT_FIELDS]) assert.ok(filled(lesson[field]), lesson.id + ' ' + field);
  assert.ok(filled(lesson.formula), lesson.id + ' formula');
  assert.ok(Array.isArray(lesson.concepts) && lesson.concepts.length, lesson.id + ' concepts');
  assert.ok(Array.isArray(lesson.formulas) && lesson.formulas.length, lesson.id + ' formulas');
  for (const { term, text } of lesson.concepts) assert.ok(filled(term) && filled(text), lesson.id + ' concepts');
  for (const { tex, text } of lesson.formulas) assert.ok(filled(tex) && filled(text), lesson.id + ' formulas');
  assert.equal(lesson.detail, undefined, lesson.id + ': detail đã tách thành concepts và formulas');
  for (const tex of [].concat(lesson.formula, lesson.formulas.map(f => f.tex))) checkTex(tex, lesson.id);
  const texts = [];
  for (const field of TEXT_FIELDS) for (const text of [].concat(lesson[field])) texts.push([field, text]);
  for (const { term, text } of lesson.concepts) for (const t of [term].concat(text)) texts.push(['concepts', t]);
  for (const { text } of lesson.formulas) for (const t of [].concat(text)) texts.push(['formulas', t]);
  for (const [field, text] of texts) checkText(text, lesson.id + ' ' + field);
  // The outside view stays short: context and key idea fit in a glance.
  assert.ok(plainText(lesson.brief).length <= 200, lesson.id + ' brief dài ' + plainText(lesson.brief).length);
  assert.ok(plainText(lesson.line).length <= 180, lesson.id + ' line dài ' + plainText(lesson.line).length);
  // No sentence is printed twice: the detail panel adds to the outside view, never repeats it.
  const sentences = new Map();
  for (const [field, text] of texts) {
    if (field === 'question') continue;
    for (const sentence of plainText(text).split(/(?<=[.!?])\s+/).map(s => s.trim()).filter(s => s.length > 30)) {
      assert.ok(!sentences.has(sentence) || sentences.get(sentence) === field, lesson.id + ': câu lặp ở ' + sentences.get(sentence) + ' và ' + field + ': ' + sentence);
      sentences.set(sentence, field);
    }
  }
}
function near(actual, expected, tolerance = 1e-8) {
  assert.ok(Math.abs(actual - expected) < tolerance, actual + ' != ' + expected);
}
assert.deepEqual(binomial(2, .5), [.25, .5, .25]);
assert.deepEqual(binomial(2, 0), [1, 0, 0]);
assert.deepEqual(binomial(2, 1), [0, 0, 1]);
near(sum(binomial(32, .99)), 1);
near(bayesCounts(.001, .05).precision, 90 / (90 + 4995));
near(cdf(1) - cdf(-1), .682689492, 2e-7);
near(cdf(-3.5), .000232629, 8e-8);
near(critical95, 1.959963985, 2e-6);
near(pearson([[-1, 1], [0, 0], [1, 1]]), 0);
near(acf([1, -1, 1, -1], 1), -.75);
assert.deepEqual(boxSummary([0, 1, 2, 3, 4, 5, 6, 17]), {
  q1: 1.75, median: 3.5, q3: 5.25, iqr: 3.5, low: 0, high: 6, out: [17]
});
assert.deepEqual(histogram([0, 1, 2, 3, 4], 0, 4, 2), [[0, 2, 2], [2, 4, 3]]);
near(twoSidedP(0), 1);
near(twoSidedP(2), .045500264, 2e-7);
near(twoSidedP(-2), twoSidedP(2));
near(testPower(0, 100), .05);
near(testPower(.7, 4), .288141765, 2e-6);
assert.deepEqual([relativeLikelihood(0, 20, 0), relativeLikelihood(6, 20, .3), relativeLikelihood(20, 20, 1)], [1, 1, 1]);
near(relativeLikelihood(1, 2, .2), .64);
assert.deepEqual(confusion([[.8, true], [.8, false], [.2, true], [.1, false]], .8),
  {tp: 1, fp: 1, fn: 1, tn: 1, recall: .5, fpr: .5, precision: .5});
assert.ok(Number.isNaN(confusion([[.8, true], [.9, false]], 1).precision));
const interval = abInterval(500, 1.4);
assert.deepEqual([interval.conversionsA, interval.conversionsB], [50, 57]);
near(interval.delta, .014);
near(interval.low, -.024307545, 2e-6);
near(interval.high, .052307545, 2e-6);

const messages = [];
function finite(values) {
  for (const value of values) assert.ok(Number.isFinite(value), String(value));
}
const context = {
  scale() {}, beginPath() {}, moveTo(...args) { finite(args); }, lineTo(...args) { finite(args); },
  arc(...args) { finite(args); }, fillRect(...args) { finite(args); }, rect(...args) { finite(args); },
  fillText(label, ...args) {
    finite(args);
    assert.doesNotMatch(String(label), /NaN|Infinity|undefined/);
    messages.push(String(label));
  },
  // Rough text metrics: enough to place the bar or hat of x̄ / p̂ at a finite position.
  measureText: label => ({ width: 7 * String(label).length, actualBoundingBoxAscent: 8 }),
  strokeText(label, ...args) { finite(args); },
  fill() {}, stroke() {}, closePath() {}, setLineDash() {}, save() {}, restore() {}, clip() {}
};
globalThis.window = { devicePixelRatio: 1 };
globalThis.getComputedStyle = () => ({ getPropertyValue: () => '#222' });

const canvasAt = width => ({ getContext: () => context, clientWidth: width, clientHeight: 280 });
const sample = (id, patch = {}) => {
  const lab = labs[id];
  const defaults = Object.fromEntries(lab.controls.map(spec => [spec.key, spec.value]));
  return Object.fromEntries(lab.render(graphics(canvasAt(258)), { ...defaults, ...patch }));
};
assert.equal(sample('binomial', {n: 1, p: .5})['Cột cao nhất'], 'k = 0 và 1 · 50,0%');
assert.equal(sample('conditional-probability', {mode: 'all'})['Xác suất'], '16,0%');
assert.equal(sample('conditional-probability', {mode: 'folder'})['Xác suất'], '50,0%');
assert.equal(sample('conditional-probability', {mode: 'spam'})['Xác suất'], '75,0%');
// Random variables, EDA and sampling labs: the numbers the lesson text quotes.
assert.equal(sample('pdf-cdf')['F(x) = P(X ≤ x)'], '0,8413');
assert.equal(sample('pdf-cdf', {cutoff: 25})['F(x) = P(X ≤ x)'], '0,1587');
near(erlangTail(3, 2), 5 * Math.exp(-2));
assert.equal(sample('continuous-families')['P(X > 10 phút)'], '13,5%');
assert.equal(sample('continuous-families', {family: 'uniform'})['P(X > 10 phút)'], '0,0%');
assert.equal(sample('continuous-families', {family: 'gamma'})['P(X > 10 phút)'], '67,7%');
assert.equal(sample('continuous-families', {family: 'gamma', shape: 1})['P(X > 10 phút)'], '13,5%');
assert.equal(sample('transformation', {transform: 'z'})['Độ lệch (skewness)'], sample('transformation')['Độ lệch (skewness)']);
assert.equal(sample('transformation', {transform: 'log'})['Độ lệch (skewness)'], '0,04');
assert.equal(sample('joint-distributions')['P(Y = 1 | X = 1)'], '24 / 40 = 60,0%');
assert.equal(sample('joint-distributions', {mode: 'marginal'})['P(Y = 1)'], '36 / 100 = 36,0%');
assert.equal(sample('joint-distributions', {rate: .2})['P(Y = 1)'], '20 / 100 = 20,0%');
assert.equal(sample('covariance')['Cov(X, Y)'], '2,619');
assert.equal(sample('covariance', {unit: '100'})['Cov(X, Y)'], '26,194');
assert.equal(sample('covariance', {unit: '100'})['Pearson r'], sample('covariance', {unit: '4'})['Pearson r']);
assert.equal(sample('sum-of-variables', {relation: 'independent'})['Var(X + Y)'], '5,83');
assert.equal(sample('sum-of-variables', {relation: 'same'})['Var(X + Y)'], '11,67');
near(referenceCutoff('student', 4), 2.776445105, 2e-6);
near(referenceCutoff('student', 9), 2.262157163, 2e-6);
near(referenceCutoff('chi', 4), 9.487729037, 2e-3);
near(referenceCutoff('f', 4), 3.478049691, 2e-6);
assert.equal(sample('histogram-kde')['Số đỉnh của KDE'], 2);
assert.equal(sample('histogram-kde', {bandwidth: 2})['Số đỉnh của KDE'], 1);
assert.equal(sample('box-plot')['Hàng rào trên A'], '28,5 phút');
assert.equal(sample('box-plot')['Ngoài hàng rào A'], 1);
assert.equal(sample('box-plot', {extreme: 62})['Median A'], '14,0 phút');
assert.equal(sample('box-plot', {extreme: 28})['Ngoài hàng rào A'], 0);
assert.equal(sample('scatter-correlation', {shape: 'curve'})['Pearson r'], '0,00');
assert.equal(sample('correlation-heatmap')['r(Giờ tự học, Điểm thi)'], '0,73');
assert.equal(sample('lag-plot', {shape: 'seasonal', lag: 12})['ACF mẫu (12)'], '0,85');
assert.equal(sample('lag-plot', {shape: 'seasonal', lag: 6})['ACF mẫu (6)'], '−0,88');
assert.deepEqual(contourDescent(.7, 1)[1].map(v => +v.toFixed(9)), [.7, -3.5]);
assert.equal(sample('contour-plot', {rho: .7})['Số bước để J < 0,01'], 11);
assert.equal(sample('contour-plot', {rho: 0})['Số bước để J < 0,01'], 1);
assert.equal(sample('sampling-distribution', {n: 9})['SE = 8/√n'], '2,67 cm');
assert.equal(sample('central-limit-theorem', {n: 4})['Độ lệch (skewness) lý thuyết'], '1,00');
assert.equal(sample('estimator-properties', {n: 2})['MSE x̄ / MSE 0,6·x̄'], '0,500 / 0,340');
assert.equal(sample('estimator-properties', {n: 4})['MSE x̄ / MSE 0,6·x̄'], '0,250 / 0,250');
assert.equal(sample('roc-pr', {threshold: 1}).Precision, 'Không xác định');
assert.equal(sample('roc-pr', {threshold: 0, balance: '49'}).Precision, '2,0%');
assert.equal(sample('statistical-power', {delta: .7, n: 100}).Power, '>99,9%');
assert.equal(sample('statistical-power')['n cần cho power 80%'], '65');
assert.equal(sample('statistical-power', {n: 65}).Power, '80,6%');
assert.equal(sample('likelihood')['Tỷ số hai xác suất'], '0,193');
assert.equal(sample('proportion-interval')['Wilson 95%'], '0,0% → 7,1%');
assert.equal(sample('hypothesis-test')['p-value hai phía'], '0,0455');
assert.equal(sample('hypothesis-test', {alpha: '1'})['Kết luận'], 'Chưa bác bỏ H₀');
assert.equal(sample('type-errors')['β (Type II)'], '19,6%');
const paired = sample('t-tests', {mode: 'paired'});
assert.deepEqual([paired['t = chênh lệch / SE'], paired['p hai phía'], paired['Cùng dữ liệu, bỏ ghép cặp (Welch)']], ['2,39', '0,0356', 'SE 11,4 · p 0,2329']);
assert.equal(sample('two-proportions')['p hai phía'], '0,2343');
const table = sample('chi-square-fisher');
assert.deepEqual([table['p theo χ²(1)'], table['p Fisher chính xác']], ['0,1596', '0,3498']);
assert.equal(sample('normality-checks')['χ² (df = 5)'], '13,40');
assert.equal(sample('anova')['F (2, 39)'], '5,20');
assert.deepEqual(['Cực đoan ít nhất bằng vậy', 'p hai phía'].map(key => sample('permutation-rank')[key]), [34, '0,1349']);
assert.equal(sample('multiple-testing')['Thô / Bonferroni / BH'], '3 / 1 / 2');
assert.equal(sample('multiple-testing', {mode: 'raw', m: 60})['Đúng / báo động sai'], '3 / 2');
assert.equal(sample('confounding')['B − A gộp'], '−10,75 đpt');
assert.equal(sample('confounding', {share: .55})['B − A gộp'], '+5,00 đpt');
assert.equal(sample('experiment-design')['Chỉ kiểm ở lần cuối'], '4,9%');
assert.equal(sample('ab-test')['Khoảng 95%'], '−0,16 đến 2,96 đpt');
assert.match(sample('ab-test', {n: 10000})['Đọc khoảng'], /^B tốt hơn, chưa chắc vượt 1 đpt/);
assert.equal(sample('test-selection', {scenario: 'small'})['Phép kiểm'], 'Fisher’s exact test');
messages.length = 0;
sample('law-of-large-numbers', {n: 10});
assert.ok(messages.includes('Số lần tung') && messages.every(label => label !== '2,5' && label !== '7,5'));


near(studentP(2.228138852, 10), .05, 2e-8);
near(studentPDF(0, 1), 1 / Math.PI, 2e-8);
near(betaCDF(.5, 2, 2), .5, 2e-8);
near(betaCDF(.4, 2, 1), .16, 2e-8);
near(betaQuantile(.975, 1, 1), .975, 2e-8);
near(sum(range(31, k => hyperMass(30, 8, 15, k))), 1, 2e-8);
near(hyperMass(30, 8, 30, 8), 1);
near(contingency(1, 9, 11, 3).fisher, .002759456, 2e-8);
near(contingency(2, 8, 2, 8).chi, 0);
near(wilsonBounds(0, 50)[0], 0);
near(wilsonBounds(0, 50)[1], .0713476, 2e-6);
near(twoProportionTest(800, 96, 96).z, 0);
near(anovaSummary([[0, 1, 2], [1, 2, 3], [2, 3, 4]]).p, .125);
assert.deepEqual(crossingThresholds([.001, .012, .04, .7], .05), {raw: 3, bonf: 2, bh: 2});
near(kaplanMeier([1, 2, 2, 4], 2).survival, .25);
assert.equal(kaplanMeier([1, 2, 2, 4], 2).censored, 1);
assert.equal(sample('confusion-matrix', {threshold: 1, balance: '49'}).Accuracy, '98,0%');
assert.equal(sample('confusion-matrix', {threshold: 1, balance: '49'}).Precision, 'Không xác định');
assert.equal(sample('confusion-matrix', {threshold: 0, balance: '49'}).Specificity, '0,0%');

assert.equal(sample('waiting-counts', {p: .2, r: 1})['P(K = 3)'], '12,8%');
assert.equal(sample('waiting-counts', {p: .2, r: 1})['Ngoài khung (K > 21)'], '0,9%');
assert.equal(sample('waiting-counts', {p: .5, r: 4})['P(K = 3)'], '0,0%');

// Chapter 1 and the probability chapter: the numbers the lesson text quotes.
assert.equal(sample('sampling-bias')['Tỷ lệ thật'], '23,0%');
assert.equal(sample('sampling-bias')['Mẫu tiến tới'], '27,8%');
assert.equal(sample('sampling-bias', {design: 'representative'})['Mẫu tiến tới'], '23,0%');
assert.deepEqual(sample('descriptive-statistics'), {Mean: '19,00', Median: '16,00', 'Sample SD': '9,93', IQR: '6,00'});
assert.deepEqual(sample('descriptive-statistics', {extreme: 100}), {Mean: '24,50', Median: '16,00', 'Sample SD': '26,81', IQR: '6,00'});
assert.equal(sample('ecdf').Ngưỡng, '365 giây');
assert.equal(sample('ecdf')['Khách chờ ≤ ngưỡng'], '76 / 80');
assert.equal(sample('ecdf', {q: 50}).Ngưỡng, '132 giây');
assert.equal(sample('distribution-moments')['Phần của tổng z⁴ do một điểm'], '33,7%');
assert.equal(sample('distribution-moments', {outlier: 13})['Phần của tổng z⁴ do một điểm'], '98,2%');
{
  // MAR: adjusting by class recovers the true mean; MNAR: it does not.
  const mar = missingSummary('mar', .75);
  const mnar = missingSummary('mnar', .75);
  assert.ok(mar.kept - mar.full > 4 && Math.abs(mar.adjusted - mar.full) < .5);
  assert.ok(mnar.adjusted - mnar.full > 3);
  assert.ok(Math.abs(missingSummary('mcar', .75).kept - mar.full) < .5);
  // The default (MAR) shows the two class means the blue line averages, as the text cites them.
  assert.equal(sample('missing-data')['Phiếu thu được A / B'], '147 / 32');
  assert.equal(sample('missing-data')['Mean A / B từ phiếu thu được'], '68,9 / 52,9');
  assert.equal(sample('missing-data', {mechanism: 'mnar'})['Mean A / B từ phiếu thu được'], '71,4 / 57,3');
}
assert.equal(sample('event-algebra', {operation: 'or'})['Số email'], '28 / 100');
assert.equal(sample('event-algebra', {operation: 'and'})['Số email'], '12 / 100');
assert.equal(sample('event-algebra', {operation: 'not'})['Số email'], '84 / 100');
assert.equal(sample('event-algebra', {operation: 'fOnly'})['Số email'], '12 / 100');
assert.equal(sample('combinatorics')['Có thứ tự P(n, k)'], '60');
assert.equal(sample('combinatorics')['Không thứ tự C(n, k)'], '10');
assert.equal(sample('combinatorics', {n: 7, k: 4})['Có thứ tự P(n, k)'], '840');
assert.equal(sample('combinatorics', {n: 3, k: 4})['Không thứ tự C(n, k)'], '1');
assert.equal(sample('independence')['Kết luận'], 'Độc lập');
assert.deepEqual([sample('independence', {relation: 'exclusive'})['P(A ∩ B)'], sample('independence', {relation: 'exclusive'})['P(A) · P(B)']], ['0,0%', '7,5%']);
assert.equal(sample('independence', {relation: 'exclusive'})['Kết luận'], 'Phụ thuộc');
assert.equal(sample('total-probability')['P(spam)'], '16,0%');
assert.equal(sample('total-probability')['P(người lạ | spam)'], '62,5%');
assert.equal(sample('bayes')['P(bệnh | dương tính)'], '1,8%');
assert.equal(sample('bayes')['Dương tính thật : giả'], '90 : 4.995');
assert.equal(sample('bayes', {prevalence: 5})['P(bệnh | dương tính)'], '48,6%');

// Random variables chapter.
assert.equal(sample('random-variable')['Var(X)'], '0,2275');
assert.equal(sample('binomial')['Cột cao nhất'], 'k = 4 · 23,7%');
assert.equal(sample('expectation-variance')['P(K trong dải)'], '57,6%');
assert.equal(sample('expectation-variance')['Phương sai Var(K)'], '3,50');
assert.deepEqual([sample('hypergeometric')['SD không trả lại'], sample('hypergeometric')['SD có trả lại']], ['1,23', '1,71']);
assert.equal(sample('hypergeometric', {n: 30})['SD không trả lại'], '0,00');
assert.equal(sample('poisson')['P(K = 0)'], '1,8%');
assert.equal(sample('poisson')['P(K > 6)'], '11,1%');
assert.equal(sample('normal-distribution', {band: '2'})['Diện tích tô'], '95,45%');
assert.equal(sample('normal-distribution')['P(X > 180 cm)'], '7,7%');
assert.equal(sample('sum-of-variables', {relation: 'independent'})['Cov(X, Y)'], '0,00');
assert.equal(sample('validation-resampling', {mode: 'kfold', fold: 4}).Validation, 9);
assert.equal(sample('validation-resampling', {mode: 'kfold', fold: 1})['Train lấy từ tương lai'], 27);
assert.equal(sample('validation-resampling', {mode: 'time', fold: 1})['Không dùng'], 18);
assert.equal(sample('validation-resampling', {mode: 'time', fold: 3})['Train lấy từ tương lai'], 0);
assert.equal(sample('posterior-beta', {}).Posterior, 'Beta(9, 5)');
assert.equal(sample('logistic-regression', {})['MLE: b / w'], '−6,69 / 0,96');
assert.equal(sample('roc-pr', {})['AUC ROC'], '0,899');
assert.equal(sample('roc-pr', {balance: '49'})['AUC ROC'], '0,899');
assert.equal(sample('roc-pr', {balance: '49'}).Precision, '8,5%');
assert.equal(sample('calibration', {})['Độ lệch TB theo cỡ nhóm (ECE)'], '15,8%');
assert.equal(sample('classification-case', {})['Chi phí thấp nhất'], '239');
assert.equal(sample('classification-case', {})['Ngưỡng rẻ nhất'], '0,58');
assert.equal(sample('classification-case', {falseNegativeCost: 1})['Ngưỡng rẻ nhất'], '0,79');
assert.equal(sample('probability-inequalities', {kind: 'markov', k: 2})['Cận trên'], '50,0%');
assert.equal(sample('probability-inequalities', {kind: 'chebyshev', k: 2})['Cận trên'], '25,0%');
assert.equal(sample('probability-inequalities', {kind: 'chebyshev', k: 2})['Phân phối mũ'], '5,0%');
assert.equal(sample('markov-chain', {})['P(mưa) dừng'], '40,0%');
assert.equal(sample('survival-analysis', {})['Trung vị giữ gói: Kaplan–Meier / cách sai'], '7 tháng / 4 tháng');
assert.equal(sample('survival-analysis', {cutoff: 6})['S tại mốc dừng (Kaplan–Meier)'], '58,3%');
assert.ok(lessons.some(lesson => lesson.id === 'confusion-matrix' && lesson.focus));
assert.ok(lessons.every(lesson => typeof lesson.focus === 'boolean'));
let variants = 0;
for (const [id, {controls, render}] of Object.entries(labs)) {
  const defaultState = Object.fromEntries(controls.map(spec => [spec.key, spec.value]));
  const states = [defaultState];
  for (const spec of controls) {
    const choices = spec.type === 'slider' ? [spec.min, spec.max] :
      spec.type === 'select' ? Object.keys(spec.choices) : [defaultState.seed + 2789];
    for (const choice of choices) states.push({...defaultState, [spec.key]: choice});
  }
  const axisCases = controls.map(spec => spec.type === 'slider' ? [spec.min, spec.max] :
    spec.type === 'select' ? Object.keys(spec.choices) : [spec.value]);
  function combine(i, state) {
    if (i === controls.length) {
      states.push(state);
      return;
    }
    for (const option of axisCases[i]) combine(i + 1, {...state, [controls[i].key]: option});
  }
  combine(0, {});
  for (const width of [258, 850]) {
    for (const state of states) {
      messages.length = 0;
      const metrics = render(graphics(canvasAt(width)), state);
      assert.ok(metrics.length, id);
      for (const [key, value] of metrics) {
        assert.ok(key && value !== undefined, id);
        assert.doesNotMatch(String(value), /NaN|Infinity|undefined/, id);
      }
      variants++;
    }
  }
}
console.log('verify-probability-statistics: ' + lessons.length + ' bài, ' + variants + ' lượt vẽ mô phỏng, OK.');
"""

if __name__ == '__main__':
    # The catalogue goes in through stdin: as an environment variable it outgrows the 128 KB limit.
    lessons = 'const PS_LESSONS = ' + json.dumps(data, ensure_ascii=False) + ';\n'
    raise SystemExit(subprocess.run(['node', '-'], input=html[start:end] + lessons + CHECKS, text=True).returncode)
