#!/usr/bin/env bash
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
python3 -B "$here/tools/boot.py" extract "${1:?Pass the S2021 boot_b.img path}"
python3 -B "$here/tools/recovery.py" prepare "${2:-$(dirname "$1")/odm_b.img}"
