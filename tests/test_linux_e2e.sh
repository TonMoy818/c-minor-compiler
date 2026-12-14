#!/usr/bin/env bash
# Linux x86-64 End-to-End Verification Script (CM-VER-003, CM-VER-004)
# Runs cminorcc -> .s -> gcc -c -> .o -> gcc -no-pie -> executable -> checks exit status 0
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
CMINORCC="$ROOT_DIR/cminorcc"
WORK_DIR="$(mktemp -d)"
trap 'rm -rf "$WORK_DIR"' EXIT

chmod +x "$CMINORCC"

echo "=== Tool Versions ==="
python3 --version
gcc --version | head -n 1
if command -v llc >/dev/null 2>&1; then llc --version | head -n 2; fi
if command -v qbe >/dev/null 2>&1; then qbe -v; fi

BACKENDS=()
command -v llc >/dev/null 2>&1 && BACKENDS+=("llvm")
command -v qbe >/dev/null 2>&1 && BACKENDS+=("qbe")

if [ ${#BACKENDS[@]} -eq 0 ]; then
    echo "ERROR: Neither llc nor qbe is installed in PATH." >&2
    exit 1
fi

for backend in "${BACKENDS[@]}"; do
    echo "=== Testing backend: $backend ==="
    for src in "$ROOT_DIR"/tests/examples/*.cm; do
        name="$(basename "$src" .cm)"
        s_file="$WORK_DIR/${name}_${backend}.s"
        o_file="$WORK_DIR/${name}_${backend}.o"
        exe_file="$WORK_DIR/${name}_${backend}"

        "$CMINORCC" --backend="$backend" "$src" -o "$s_file"
        gcc -c "$s_file" -o "$o_file"
        gcc -no-pie "$o_file" -o "$exe_file"
        "$exe_file"
        rc=$?
        if [ "$rc" -ne 0 ]; then
            echo "FAIL: $name ($backend) exited with $rc" >&2
            exit 1
        fi
        echo "PASS: $name ($backend) -> exit=$rc"
    done
done

echo "All Linux x86-64 end-to-end tests passed!"
