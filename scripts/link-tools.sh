#!/bin/bash
# Links the language servers installed by setup-node-tools.sh and setup-dotnet-tools.sh into a
# directory on the system PATH (cloud mode). Claude Code starts plugin language servers from its
# own PATH, which never reads ~/.zshrc. Leaves an existing file that is not a symlink alone.
# Idempotent.
set -euo pipefail

BIN_DIR="${DOTFILES_BIN_DIR:-/usr/local/bin}"

mkdir -p "$BIN_DIR"

for tool in "$HOME/.npm-global/bin/"* "$HOME/.dotnet/tools/"*; do
  if [[ ! -f "$tool" || ! -x "$tool" ]]; then
    continue
  fi

  link="$BIN_DIR/$(basename "$tool")"
  if [[ -e "$link" && ! -L "$link" ]]; then
    echo "link-tools: $link exists and is not a symlink, leaving it"
    continue
  fi

  ln -sfn "$tool" "$link"
  echo "link-tools: linked $(basename "$tool")"
done
