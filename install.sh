#!/usr/bin/env bash
# Symlink skills/peerscope into Claude Code and Codex skill dirs (one source of truth).
set -euo pipefail
src="$(cd "$(dirname "$0")" && pwd)/skills/peerscope"
found_host=0
for host in "$HOME/.claude" "$HOME/.codex"; do
  [ -d "$host" ] || continue
  found_host=1
  dir="$host/skills"
  mkdir -p "$dir"
  dst="$dir/peerscope"
  if [ -e "$dst" ] && [ ! -L "$dst" ]; then
    echo "skip $dst (exists and is not a symlink)"; continue
  fi
  ln -sfn "$src" "$dst"
  echo "linked $dst -> $src"
done
if [ "$found_host" -eq 0 ]; then
  echo "No host configuration found. Initialize Claude Code or Codex, then rerun ./install.sh." >&2
  exit 1
fi
