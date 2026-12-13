#!/usr/bin/env bash
# Raspberry Pi OS (Debian 12/13) için tek komutluk kurulum girişi.
# Kullanım: sudo bash scripts/pi/install.sh [--hardware] [--activate] [...]
#           bash scripts/pi/install.sh --check      (yetki gerekmez, değişiklik yapmaz)
set -euo pipefail
cd "$(dirname "$0")/../.."
if [ "$(id -u)" -ne 0 ] && [[ " $* " != *" --check "* ]]; then
  echo "Run with sudo: sudo bash scripts/pi/install.sh $*" >&2
  exit 1
fi
if [[ " $* " == *" --check "* ]]; then
  exec /usr/bin/python3 scripts/pi/install.py "$@"
fi
exec /usr/bin/python3 scripts/pi/install.py --install-system-packages "$@"
