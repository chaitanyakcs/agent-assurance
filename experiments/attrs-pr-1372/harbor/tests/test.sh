#!/usr/bin/env bash
set -euo pipefail

cd /app
git apply /tests/golden-test.patch

if pytest tests/test_assurance_optional_converter.py tests/test_converters.py -q; then
    echo 1 > /logs/verifier/reward.txt
else
    echo 0 > /logs/verifier/reward.txt
    exit 1
fi
