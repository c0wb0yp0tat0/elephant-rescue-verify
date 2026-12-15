#!/bin/sh
# RUN.sh — the one-line door for the dual-purpose hybrid instrument.
#
#   sh kit/RUN.sh
#
# The read-restore kit's contract, verbatim: plain python3, no deployment,
# no network, runs anywhere python 3.8+ lives. Receipts are files, not just
# stdout. Removal is rm -rf of this directory. A different digest means a
# different pin, a different cycle count, or a real finding — check them
# in that order.
set -u
HERE=$(cd "$(dirname "$0")" && pwd)
KITROOT="$HERE"
cd "$KITROOT" || exit 1
TS=$(date -u +%Y-%m-%dT%H:%M:%SZ)
echo "[hybrid-door] $TS — the dual-purpose hybrid instrument"
echo

# 1. the instrument's tests (5/5 + 5/5 + 5/5)
echo "--- 1. instrument tests ---"
python3 test_kernel_latch.py 2>&1 | tail -1
python3 test_kernel_unify.py 2>&1 | tail -1
python3 test_hybrid.py 2>&1 | tail -1
echo

# 2. the gate sweep in 3oltan-seo's shape (the elephant's own ledger)
echo "--- 2. the LEAN instrument run (real data from real runs, 3oltan-seo's shape) ---"
python3 lean_arm.py 2>&1 | tail -10
echo

# 3. the receipts
echo "--- 3. receipts ---"
for f in results/lean_verdict.json; do
    if [ -f "$f" ]; then
        echo "$f: $(sha256sum "$f" | cut -c1-16)"
    else
        echo "$f: MISSING"
    fi
done
echo
echo "[hybrid-door] done $TS — receipts in results/, removal is rm -rf of this directory"
