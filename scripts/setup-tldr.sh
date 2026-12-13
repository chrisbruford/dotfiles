#!/bin/bash
# Install the tldr Python client in a user-level pipx environment.
set -euo pipefail

# The installer can run before .zshrc adds the pipx bin directory to PATH.
export PATH="${PIPX_BIN_DIR:-$HOME/.local/bin}:$PATH"
if command -v tldr &>/dev/null; then
  exit 0
fi

if ! command -v pipx &>/dev/null; then
  echo "setup-tldr: installing pipx..."
  if [[ "$(uname -s)" == "Darwin" ]]; then
    brew install pipx
  else
    sudo apt-get update -qq
    sudo apt-get install -y -qq pipx
  fi
fi

echo "setup-tldr: installing tldr..."
pipx install tldr
