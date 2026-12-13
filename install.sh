#!/bin/bash
# Dotfiles installer for Coder engineer workspaces (Linux), local macOS machines and
# Claude Code cloud sessions. Runs on every workspace start and on manual refresh — must be idempotent.
#
# Usage: install.sh [--cloud]
#
# --cloud (also on when CLAUDE_CODE_REMOTE=true): for a Claude Code cloud environment's
# setup script. The session harness owns the git identity and commit signing, and Claude
# runs commands in bash, so only the Claude Code config and the tools its plugins need are
# applied. Those tools are linked into $DOTFILES_BIN_DIR (default /usr/local/bin), because
# Claude starts language servers from its own PATH, which never reads ~/.zshrc.
set -euo pipefail

DOTFILES_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

CLOUD=false
for arg in "$@"; do
  case "$arg" in
    --cloud)
      CLOUD=true
      ;;
    *)
      echo "dotfiles: unknown argument $arg (usage: install.sh [--cloud])" >&2
      exit 2
      ;;
  esac
done

if [[ "${CLAUDE_CODE_REMOTE:-}" == "true" ]]; then
  CLOUD=true
fi

if $CLOUD; then
  echo "dotfiles: cloud mode, applying Claude Code config and tools only"
fi

setup_homebrew() {
  if command -v brew &>/dev/null; then
    return 0
  fi

  local brew_prefix="${HOMEBREW_PREFIX:-/opt/homebrew}"
  if [[ -z "${HOMEBREW_PREFIX:-}" && ! -x "$brew_prefix/bin/brew" && -x /usr/local/bin/brew ]]; then
    brew_prefix=/usr/local
  fi

  if [[ ! -x "$brew_prefix/bin/brew" ]]; then
    echo "dotfiles: installing Homebrew..."
    local brew_installer
    brew_installer="$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"
    /bin/bash -c "$brew_installer"
  fi

  if [[ ! -x "$brew_prefix/bin/brew" ]]; then
    echo "dotfiles: Homebrew executable missing at $brew_prefix/bin/brew" >&2
    return 1
  fi
  export PATH="$brew_prefix/bin:$brew_prefix/sbin:$PATH"
}

if ! $CLOUD; then
  if [[ "$(uname -s)" == "Darwin" ]]; then
    setup_homebrew
  fi

  # --- Git identity ---
  git config --global user.name  "Chris Bruford"
  git config --global user.email "cbruford@jigsawcreate.com"
  # Personal repos (github.com/chrisbruford/*): personal email and SSH key, whatever folder they are in.
  cp "$DOTFILES_DIR/config/git/personal.gitconfig" "$HOME/.gitconfig-personal"
  git config --global 'includeIf.hasconfig:remote.*.url:git@github.com:chrisbruford/**.path' "~/.gitconfig-personal"
  git config --global 'includeIf.hasconfig:remote.*.url:https://github.com/chrisbruford/**.path' "~/.gitconfig-personal"
  # gh wrapper (ahead of the real gh on PATH): personal token for chrisbruford/* repos.
  mkdir -p "$HOME/.local/bin"
  cp "$DOTFILES_DIR/config/bin/gh" "$HOME/.local/bin/gh"
  chmod +x "$HOME/.local/bin/gh"
  git config --global core.editor "vim"
  git config --global pull.rebase false
  git config --global init.defaultBranch main
  git config --global push.autoSetupRemote true

  # --- Zsh + oh-my-zsh + powerlevel10k ---
  "$DOTFILES_DIR/scripts/setup-zsh.sh"

  # --- tldr command examples, non-fatal ---
  "$DOTFILES_DIR/scripts/setup-tldr.sh" || echo "dotfiles: tldr setup failed, continuing" >&2
fi

# --- Node (via nvm), only if node isn't already available ---
# Non-fatal: a network hiccup here shouldn't block the rest of the setup.
"$DOTFILES_DIR/scripts/setup-node.sh" || echo "dotfiles: node setup failed, continuing" >&2

# --- npm global tools (typescript-language-server, pyright), non-fatal ---
"$DOTFILES_DIR/scripts/setup-node-tools.sh" || echo "dotfiles: node tools setup failed, continuing" >&2

# --- dotnet global tools (csharp-ls), non-fatal ---
"$DOTFILES_DIR/scripts/setup-dotnet-tools.sh" || echo "dotfiles: dotnet tools setup failed, continuing" >&2

if ! $CLOUD; then
  # Set zsh as the login shell (idempotent)
  ZSH_BIN="$(command -v zsh)"
  if [[ "$SHELL" != "$ZSH_BIN" ]]; then
    if [[ "$(uname -s)" == "Darwin" ]]; then
      sudo chsh -s "$ZSH_BIN" "$(whoami)"
    else
      sudo usermod -s "$ZSH_BIN" "$(whoami)"
    fi
  fi

  # --- Place zsh config (overwrite on each run so updates land automatically) ---
  cp "$DOTFILES_DIR/config/.zshrc"        "$HOME/.zshrc"
  cp "$DOTFILES_DIR/config/.zsh_aliases"  "$HOME/.zsh_aliases"
  cp "$DOTFILES_DIR/.p10k.zsh"            "$HOME/.p10k.zsh"
  cp "$DOTFILES_DIR/config/.tmux.conf"    "$HOME/.tmux.conf"

  # --- Switch interactive bash sessions to zsh ---
  if ! grep -q '# dotfiles: exec zsh' ~/.bashrc 2>/dev/null; then
    cat >> ~/.bashrc << 'EOF'

# dotfiles: exec zsh
[[ -z "$ZSH_VERSION" && $- == *i* ]] && command -v zsh &>/dev/null && exec zsh
EOF
  fi

  # --- Bash fallback aliases (used if zsh setup fails) ---
  if ! grep -q '# dotfiles: shell aliases' ~/.bashrc 2>/dev/null; then
    if [[ "$(uname -s)" == "Darwin" ]]; then
      LS_FLAGS_LONG="-lahG"
      LS_FLAGS_ALL="-AG"
    else
      LS_FLAGS_LONG="-lah --color=auto"
      LS_FLAGS_ALL="-A --color=auto"
    fi
    cat >> ~/.bashrc << EOF

# dotfiles: shell aliases
alias ll='ls $LS_FLAGS_LONG'
alias la='ls $LS_FLAGS_ALL'
alias gs='git status --short'
alias gd='git diff'
alias gp='git push'
alias gl='git log --oneline --graph --decorate -20'
alias gco='git checkout'
alias gcb='git checkout -b'
alias gst='git stash'
alias gpop='git stash pop'
EOF
  fi
fi

# --- iTerm2 Herdr-style workspace (macOS), non-fatal ---
if ! $CLOUD && [[ "$(uname -s)" == "Darwin" ]]; then
  "$DOTFILES_DIR/scripts/setup-iterm.sh" || echo "dotfiles: iTerm setup failed, continuing" >&2
fi

# --- Language servers onto PATH (cloud mode) ---
if $CLOUD; then
  "$DOTFILES_DIR/scripts/link-tools.sh"
fi

# --- Vim preferences ---
cat > ~/.vimrc << 'VIMRC'
set number
set expandtab
set tabstop=2
set shiftwidth=2
set autoindent
set hlsearch
set incsearch
syntax on
VIMRC

# --- Claude Code user-level configuration ---
if command -v claude &>/dev/null; then
  "$DOTFILES_DIR/scripts/setup-claude.sh"
  "$DOTFILES_DIR/scripts/setup-claude-plugins.sh"
else
  echo "dotfiles: claude not found, skipping Claude Code setup"
fi

# --- Codex CLI user-level configuration ---
if command -v codex &>/dev/null; then
  "$DOTFILES_DIR/scripts/setup-codex.sh"
else
  echo "dotfiles: codex not found, skipping Codex setup"
fi

echo "dotfiles: applied successfully"
