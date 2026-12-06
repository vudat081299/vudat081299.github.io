/* Cổng của thuật toán chấm (js/score.js): mỗi phép thử là một lời hứa trong chú thích đầu file ấy
 * hoặc trong mục "Cách chấm" của index.html. Sửa thuật toán mà đổi lời hứa thì sửa cả hai chỗ.
 *
 * Chạy:  node translation-drill/tools/test-score.cjs
 */
'use strict';

const path = require('path');
const S = require(path.join(__dirname, '..', 'js', 'score.js'));

let fail = 0;
function check(name, ok, got) {
  if (!ok) { fail++; console.log('ĐỎ  ' + name + (got !== undefined ? '  → ' + JSON.stringify(got) : '')); }
}
const sc = (u, s) => S.score(u, s).score;

// Chuẩn hoá: hoa thường, dấu câu, dạng rút gọn không làm mất điểm.
check('giống hệt = 100', sc('I sent the report.', 'I sent the report.') === 100);
check('hoa thường + dấu câu = 100', sc('i sent the report', 'I sent the report!') === 100);
check("don't = do not", sc('Do not forget', "Don't forget") === 100);
check("it's = it is", sc("It's raining", 'It is raining') === 100);
check("can't = cannot = can not", sc("I can't", 'I cannot') === 100 && sc('I can not', "I can't") === 100);
check('nháy cong = nháy thẳng', sc('I don’t know', "I don't know") === 100);
check('sở hữu giữ nguyên', S.normWord("John's").join(' ') === "john's");
check('gạch nối tách từ', S.normWord('well-known').join(' ') === 'well known');

check('dấu ngăn hàng nghìn không tính', sc('It costs 250000 dong', 'It costs 250,000 dong.') === 100);
check('số thập phân giữ nguyên', S.normWord('3.5').join(' ') === '3 5');

// Rỗng.
check('câu gõ rỗng = 0', sc('', 'Hello world') === 0);
check('chỉ dấu câu = 0', sc('...', 'Hello world') === 0);

// Hệ số Dice: 2 × khớp / (từ gõ + từ mẫu).
check('thiếu nửa câu: 2·4/(4+8) = 67', sc('I sent the report', 'I sent the report to my manager yesterday') === 67,
  sc('I sent the report', 'I sent the report to my manager yesterday'));
check('thừa từ: 2·3/(5+3) = 75', sc('the very big red dog', 'the big dog') === 75, sc('the very big red dog', 'the big dog'));
check('khác hẳn = 0', sc('apples are red', 'we need more time') === 0);

// Thứ tự từ: đảo chỗ bị trừ.
const order = sc('yesterday I sent the report', 'I sent the report yesterday');
check('đảo thứ tự < 100 và ≥ 70', order < 100 && order >= 70, order);

// Khớp một phần.
check('độ giống ≥ 0,75 thì khớp một phần', S.tokenSim('recieve', 'receive') > 0.8 && S.tokenSim('recieve', 'receive') < 1);
check('từ ngắn chỉ khớp khi giống hệt', S.tokenSim('is', 'it') === 0 && S.tokenSim('an', 'a') === 0);
check('số sai không khớp một phần', S.tokenSim('2025', '2026') === 0);
check('từ khác hẳn không khớp', S.tokenSim('cat', 'dog') === 0);
const typo = sc('I recieve the email', 'I receive the email');
check('một lỗi gõ: 90–99', typo >= 90 && typo < 100, typo);
check('khoảng cách sửa tính đảo chữ là 1', S.editDistance('recieve', 'receive') === 1);

// Trạng thái từng từ để tô câu mẫu.
const r = S.score('I recieve email', 'I receive the email.');
const st = r.sampleWords.map((w) => w.status).join(',');
check('trạng thái từ: ok, near, miss, ok', st === 'ok,near,miss,ok', st);
check('near ghi từ đã gõ', r.sampleWords[1].got[0] === 'recieve', r.sampleWords[1]);
check('từ thừa', S.score('I really like it', 'I like it').extra.join() === 'really');
check('dấu câu đứng riêng là plain', S.score('a b', 'a — b').sampleWords[1].status === 'plain');

// Nhiều cách nói.
check('tách cách nói bằng | và xuống dòng', S.alternatives('A | B\nC').length === 3);
const g = S.grade('I have worked as an iOS developer for five years',
  'I have been an iOS developer for five years | I have worked as an iOS developer for five years');
check('chọn cách nói điểm cao nhất', g.score === 100 && g.best === 1, [g.score, g.best]);
check('mẫu rỗng không vỡ', S.grade('hello', '').score === 0);

// Điểm luôn trong [0, 100] và đối xứng.
check('đối xứng', sc('the big dog', 'the very big red dog') === sc('the very big red dog', 'the big dog'));

if (fail) { console.log(fail + ' phép thử đỏ.'); process.exit(1); }
console.log('test-score: xanh.');
