#!/usr/bin/env bash
# Symlink skills/peerscope into Claude Code and Codex skill dirs (one source of truth).
set -euo pipefail
src="$(cd "$(dirname "$0")" && pwd)/skills/peerscope"
for dir in "$HOME/.claude/skills" "$HOME/.codex/skills"; do
  [ -d "$dir" ] || continue
  dst="$dir/peerscope"
  if [ -e "$dst" ] && [ ! -L "$dst" ]; then
    echo "skip $dst (exists and is not a symlink)"; continue
  fi
  ln -sfn "$src" "$dst"
  echo "linked $dst -> $src"
done
