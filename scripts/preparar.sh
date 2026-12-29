#!/usr/bin/env bash
# Deja Ark listo en Linux o en WSL. Se puede repetir sin peligro.
set -euo pipefail
cd "$(dirname "$0")/.."
entorno="${ARK_ENTORNO:-$HOME/.venvs/ark}"

if [ ! -x "$entorno/bin/python" ]; then
  python3 -m venv "$entorno" || { echo "Falta venv. En Ubuntu: sudo apt install python3-venv"; exit 1; }
fi
"$entorno/bin/python" -m pip install --quiet -e '.[servidor,postgres,pruebas]'
command -v bwrap >/dev/null || echo "Aviso: sin bubblewrap los experimentos corren sin celda. En Ubuntu: sudo apt install bubblewrap"
if [ ! -d apps/dashboard/dist ] && command -v npm >/dev/null; then
  (cd apps/dashboard && npm ci && npm run build)
fi
echo "Listo. Abre el panel con: $entorno/bin/ark servir"
