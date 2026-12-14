#!/usr/bin/env bash
# Pemakaian: scripts/smoke_test.sh http://localhost:8001 1.0.0
# Memeriksa versi yang berjalan dan satu transaksi bisnis (pinjam lalu kembalikan).
set -euo pipefail
BASE="${1:?base url}"; EXPECTED="${2:?expected version}"

ver=$(curl -fsS "$BASE/version" | python3 -c "import sys,json;print(json.load(sys.stdin)['version'])")
[ "$ver" = "$EXPECTED" ] || { echo "FAIL versi: dapat $ver, harap $EXPECTED"; exit 1; }

curl -fsS "$BASE/ready" >/dev/null
id=$(curl -fsS -X POST "$BASE/loans" -H 'Content-Type: application/json' \
  -d '{"book_id":1,"borrower":"smoke-test"}' | python3 -c "import sys,json;print(json.load(sys.stdin)['id'])")
curl -fsS -X POST "$BASE/loans/$id/return" -H 'Content-Type: application/json' -d '{}' >/dev/null
echo "SMOKE OK: versi $ver, transaksi #$id berhasil dipinjam dan dikembalikan"
