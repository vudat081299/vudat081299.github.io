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
for (const lesson of lessons) {
  // A text field is a string or a list of strings.
  const filled = value => (Array.isArray(value) ? value.length && value.every(filled) : typeof value === 'string' && value.trim());
  for (const field of ['name', 'vi', 'line', 'detail', 'use', 'question', 'answer']) assert.ok(filled(lesson[field]), lesson.id + ' ' + field);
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
assert.equal(sample('conditional-probability', {mode: 'flagged'})['Xác suất'], '50,0%');
assert.equal(sample('conditional-probability', {mode: 'spam'})['Xác suất'], '75,0%');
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

assert.equal(sample('waiting-counts', {p: .2, r: 1})['P(K > 50)'], '<0,1%');
assert.equal(sample('sum-of-variables', {relation: 'independent'})['Cov(X, Y)'], '0,00');
assert.equal(sample('validation-resampling', {mode: 'kfold', fold: 4})['Validation (xanh)'], 9);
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
    # The catalogue goes in through stdin: an environment variable is capped at 128 KB.
    checks = CHECKS.replace('PS_LESSONS', json.dumps(data, ensure_ascii=False), 1)
    raise SystemExit(subprocess.run(['node', '-'], input=html[start:end] + checks, text=True).returncode)
