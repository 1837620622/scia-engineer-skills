#!/usr/bin/env bash
# Install the skills of this repository for one or more coding agents (macOS / Linux / WSL / Git Bash).
#
#   ./install.sh                 # user level, all agents (~/.claude/skills and ~/.agents/skills)
#   ./install.sh claude          # Claude Code only            -> ~/.claude/skills
#   ./install.sh agents          # Codex, Cursor, Copilot, Gemini CLI, OpenCode ... -> ~/.agents/skills
#   ./install.sh gemini cursor   # also tool-specific folders  -> ~/.gemini/skills, ~/.cursor/skills
#   ./install.sh --project DIR   # project level instead: DIR/.claude/skills and DIR/.agents/skills
#   ./install.sh --link          # symlink instead of copy (updates with git pull)
#   ./install.sh --uninstall     # remove the installed copies
set -euo pipefail

SRC="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/skills"
MODE=copy
BASE="$HOME"
UNINSTALL=0
TARGETS=()

while [ $# -gt 0 ]; do
  case "$1" in
    --link) MODE=link ;;
    --uninstall) UNINSTALL=1 ;;
    --project) shift; BASE="$(cd "${1:?--project needs a folder}" && pwd)" ;;
    -h|--help) sed -n '2,11p' "$0"; exit 0 ;;
    claude|agents|codex|cursor|gemini|copilot|opencode|all) TARGETS+=("$1") ;;
    *) echo "unknown option: $1" >&2; exit 2 ;;
  esac
  shift
done
[ ${#TARGETS[@]} -eq 0 ] && TARGETS=(all)

dirs=()
for t in "${TARGETS[@]}"; do
  case "$t" in
    all) dirs+=("$BASE/.claude/skills" "$BASE/.agents/skills") ;;
    claude) dirs+=("$BASE/.claude/skills") ;;
    agents|codex) dirs+=("$BASE/.agents/skills") ;;
    cursor) dirs+=("$BASE/.cursor/skills") ;;
    gemini) dirs+=("$BASE/.gemini/skills") ;;
    copilot) if [ "$BASE" = "$HOME" ]; then dirs+=("$HOME/.copilot/skills"); else dirs+=("$BASE/.github/skills"); fi ;;
    opencode) if [ "$BASE" = "$HOME" ]; then dirs+=("$HOME/.config/opencode/skills"); else dirs+=("$BASE/.opencode/skills"); fi ;;
  esac
done

for d in $(printf '%s\n' "${dirs[@]}" | awk '!seen[$0]++'); do
  for skill in "$SRC"/*/; do
    name="$(basename "$skill")"
    [ -f "$skill/SKILL.md" ] || continue
    dest="$d/$name"
    if [ "$UNINSTALL" -eq 1 ]; then
      rm -rf "$dest" && echo "removed $dest"
      continue
    fi
    mkdir -p "$d"
    rm -rf "$dest"
    if [ "$MODE" = link ]; then
      ln -s "${skill%/}" "$dest"
    else
      cp -R "${skill%/}" "$dest"
    fi
    echo "installed $name -> $dest ($MODE)"
  done
done

if [ "$UNINSTALL" -eq 0 ]; then
  if ! python3 -c "import openpyxl, yaml" 2>/dev/null; then
    echo "Python packages missing. Run: python3 -m pip install -r $(dirname "$SRC")/requirements.txt"
  fi
  echo "Done. Restart your agent so it picks up the new skills."
fi
