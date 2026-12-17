#!/bin/bash
# Regression suite for the llm-wiki scripts. No network, standard library only.
cd "$(dirname "$0")/.." || exit 1
python3 -I -m unittest discover -s tests -p "test_*.py" -v 2>&1 | tee /tmp/llm-wiki-tests.log | grep -E "^(test_|Ran |OK|FAILED|ERROR|FAIL)"
status=${PIPESTATUS[0]}
passed=$(grep -c " ok$" /tmp/llm-wiki-tests.log)
echo "casos que passaram: $passed"
exit $status
