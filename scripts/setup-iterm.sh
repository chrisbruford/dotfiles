#!/bin/bash
# iTerm2 workspace in Herdr's style (macOS only): the "Herdr" profile (graphite colours,
# JetBrains Mono, one tmux session per tab) and the Files/Agents toolbelt panel.
# Agent status comes from ~/.claude/hooks/agent-status (setup-claude.sh, setup-codex.sh).
# Idempotent: safe to run on every install.
set -euo pipefail

DOTFILES_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SRC="$DOTFILES_DIR/config/iterm2"
APP="/Applications/iTerm.app"
ITERM_SUPPORT="$HOME/Library/Application Support/iTerm2"
PREFS="com.googlecode.iterm2"
PROFILE_GUID="6B1F3C2E-8E57-4C1A-9D1E-48A1D5C0B7E1"  # matches GUID in herdr-profile.py

if [[ "$(uname -s)" != "Darwin" ]]; then
  echo "setup-iterm: not macOS, skipping"
  exit 0
fi

# --- iTerm2 and fonts (Herdr's terminal and UI fonts; Meslo for the p10k prompt glyphs) ---
# Fonts are checked by file, not by cask: a font installed by hand would make the cask fail.
[[ -d "$APP" ]] || brew install --cask iterm2
has_font() { compgen -G "$HOME/Library/Fonts/$1*" >/dev/null || compgen -G "/Library/Fonts/$1*" >/dev/null; }
has_font "JetBrainsMono" || brew install --cask font-jetbrains-mono
has_font "Geist"         || brew install --cask font-geist
has_font "MesloLGS NF"   || brew install --cask font-meslo-for-powerlevel10k

# --- Profile: tab launcher + dynamic profile (iTerm reloads it live) ---
mkdir -p "$HOME/.config/iterm2"
cp "$SRC/herdr-tab" "$HOME/.config/iterm2/herdr-tab"
chmod +x "$HOME/.config/iterm2/herdr-tab"
python3 "$SRC/herdr-profile.py"

# --- it2 CLI, used by the agent-status hook and the panel ---
ln -sfn "$APP/Contents/Resources/utilities/it2" "$HOME/.config/iterm2/it2"

# --- Files/Agents panel: an AutoLaunch script that registers the toolbelt tools ---
mkdir -p "$ITERM_SUPPORT/Scripts/AutoLaunch"
cp "$SRC/herdr_panels.py" "$ITERM_SUPPORT/Scripts/AutoLaunch/herdr_panels.py"

# --- Preferences: Minimal theme (chrome takes the profile's colours), Herdr as the default
# profile, and the Workspace tool in the toolbelt. A running iTerm applies these on restart.
defaults write "$PREFS" TabStyleWithAutomaticOption -int 5
defaults write "$PREFS" "Default Bookmark Guid" -string "$PROFILE_GUID"
TOOLS="$(defaults read "$PREFS" ToolbeltTools 2>/dev/null || true)"
if [[ "$TOOLS" != *Workspace* ]]; then
  defaults write "$PREFS" ToolbeltTools -array-add Workspace
fi

# --- What cannot be scripted ---
if ! compgen -G "$ITERM_SUPPORT/iterm2env*" >/dev/null && [[ ! -d "$ITERM_SUPPORT/uv" ]]; then
  echo "setup-iterm: one manual step: in iTerm, Scripts > Manage > Install Python Runtime, then restart iTerm (the Files/Agents panel needs it)"
fi
echo "setup-iterm: show the panel with View > Show Toolbelt (Workspace tool). Codex: trust its hooks once with /hooks"
echo "setup-iterm: done"
