#!/bin/sh
# Cổng của translation-drill/: thuật toán chấm, bộ câu mặc định, cú pháp JS.
set -u
cd "$(git rev-parse --show-toplevel)"
FAIL=0
node translation-drill/tools/test-score.cjs || FAIL=1
python3 translation-drill/tools/lint-deck.py || FAIL=1
for f in translation-drill/js/*.js; do
  node --check "$f" || { echo "translation-drill: lỗi cú pháp $f"; FAIL=1; }
done
exit $FAIL
