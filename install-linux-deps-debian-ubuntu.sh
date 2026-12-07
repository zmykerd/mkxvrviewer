#!/usr/bin/env bash
set -euo pipefail

if ! command -v apt-get >/dev/null 2>&1; then
  echo "Questo script supporta Debian/Ubuntu e derivate con apt-get." >&2
  echo "Installare i pacchetti equivalenti della propria distribuzione." >&2
  exit 2
fi

if [[ "${EUID:-$(id -u)}" -eq 0 ]]; then
  SUDO=()
else
  SUDO=(sudo)
fi

"${SUDO[@]}" apt-get update
"${SUDO[@]}" apt-get install -y --no-install-recommends \
  libegl1 \
  libgl1 \
  libopengl0 \
  libglib2.0-0 \
  libdbus-1-3 \
  libxkbcommon0 \
  libxkbcommon-x11-0 \
  libxcb-cursor0 \
  libpulse0 \
  libpulse-mainloop-glib0

echo "Dipendenze native XVR Viewer installate."
