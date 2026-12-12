#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Launch the Hoff TUI. Works from any directory, and can be symlinked into PATH.
# Extra arguments are passed through, e.g.: ./hoff-tui.sh --file ~/notes.json
set -euo pipefail

dir="$(cd "$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")" && pwd)"

if command -v nix >/dev/null 2>&1; then
  exec nix run "path:$dir" -- "$@"
fi

# Fallback without Nix: use a local Python with textual installed
if python3 -c "import textual" >/dev/null 2>&1; then
  PYTHONPATH="$dir/tui${PYTHONPATH:+:$PYTHONPATH}" exec python3 -m hoff_tui "$@"
fi

echo "hoff-tui: needs either nix, or python3 with textual (pip install textual)" >&2
exit 1
