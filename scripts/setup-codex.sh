#!/bin/bash
# Sets up user-level Codex CLI configuration from dotfiles.
# Idempotent — safe to run on every workspace start.
set -euo pipefail

DOTFILES_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
CODEX_SRC="$DOTFILES_DIR/config/codex"
CODEX_DIR="${CODEX_HOME:-$HOME/.codex}"

mkdir -p "$CODEX_DIR/agents" "$CODEX_DIR/skills"

# --- AGENTS.md ---
cp "$CODEX_SRC/AGENTS.md" "$CODEX_DIR/AGENTS.md"

# --- Agents ---
cp "$CODEX_SRC/agents/"*.toml "$CODEX_DIR/agents/"

# --- Skills shared with Claude Code: symlink rather than duplicate ---
for skill in azure-ad-sso code-flow liberis-brand pr-merge-ready tracey; do
  ln -sfn "$HOME/.claude/skills/$skill" "$CODEX_DIR/skills/$skill"
done

# --- Codex-only skills (deliver variant, tmux-deliver-agent): copy directly ---
cp -a "$CODEX_SRC/skills/." "$CODEX_DIR/skills/"

# --- Hooks: iTerm agent status, the same script Claude Code uses. Installed here too, as
# Claude Code may not be on this machine. Codex runs a hook only after it is trusted in /hooks,
# and again after its command line changes.
mkdir -p "$HOME/.claude/hooks"
cp "$DOTFILES_DIR/config/claude/hooks/agent-status" "$HOME/.claude/hooks/agent-status"
chmod +x "$HOME/.claude/hooks/agent-status"
sed "s|__HOME__|$HOME|g" "$CODEX_SRC/hooks.json" > "$CODEX_DIR/hooks.json"

# --- Status line (supported by recent Codex versions) ---
if codex features list | awk '$1 == "tui_extensions_statusline" { found = 1 } END { exit !found }'; then
  cp "$CODEX_SRC/statusline.py" "$CODEX_DIR/statusline.py"
  python3 "$DOTFILES_DIR/scripts/configure-codex-statusline.py" "$CODEX_DIR/statusline.py"
fi

echo "codex: configuration applied"
