#!/bin/bash
# Isolation test: reproduce the scoring environment as closely as
# possible and confirm the renderer exits 0 and is byte-deterministic.
# Scoring conditions: no network, read-only root, cwd /, 1 CPU,
# 512 MB, 60 s, output to $MAKEFUN_OUTPUT_DIR/entry.png.
set -e
BUILD="$HOME/workspace/makefun/news-image-20261204-v3-build"
OUT1="$HOME/workspace/.tmp/iso-run1"
OUT2="$HOME/workspace/.tmp/iso-run2"
rm -rf "$OUT1" "$OUT2"
mkdir -p "$OUT1" "$OUT2"
run_once() {
    local out="$1"
    timeout 60 taskset -c 0 bwrap \
        --unshare-pid --unshare-ipc \
        --ro-bind / / \
        --tmpfs /tmp \
        --bind "$out" /output \
        --chdir / \
        --setenv MAKEFUN_OUTPUT_DIR /output \
        --setenv PYTHONDONTWRITEBYTECODE 1 \
        python3 "$BUILD/main.py"
}
echo '--- run 1 ---'
run_once "$OUT1"
echo '--- run 2 ---'
run_once "$OUT2"
echo '--- compare ---'
sha256sum "$OUT1/entry.png" "$OUT2/entry.png"
cmp "$OUT1/entry.png" "$OUT2/entry.png" && echo 'BYTE-IDENTICAL'
ls -la "$OUT1/entry.png"
python3 -c "
import struct
with open('$OUT1/entry.png','rb') as f:
    d=f.read(33)
print('size', struct.unpack('>II', d[16:24]))
"
