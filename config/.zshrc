# Enable Powerlevel10k instant prompt. Must stay close to the top of ~/.zshrc.
if [[ -r "${XDG_CACHE_HOME:-$HOME/.cache}/p10k-instant-prompt-${(%):-%n}.zsh" ]]; then
  source "${XDG_CACHE_HOME:-$HOME/.cache}/p10k-instant-prompt-${(%):-%n}.zsh"
fi

export ZSH="$HOME/.oh-my-zsh"
ZSH_THEME="powerlevel10k/powerlevel10k"

plugins=(
  git
  zsh-autosuggestions
)

source $ZSH/oh-my-zsh.sh

# Workspace PATH
export PATH="$HOME/.local/bin:$PATH"
export PATH="$HOME/.npm-global/bin:$PATH"
export PATH="$PATH:$HOME/.dotnet/tools"

# nvm (provides node; a no-op on machines without it)
export NVM_DIR="$HOME/.nvm"
[ -s "$NVM_DIR/nvm.sh" ] && . "$NVM_DIR/nvm.sh"

# Aliases
if [[ "$(uname -s)" == "Darwin" ]]; then
  alias ll='ls -lahG'
  alias la='ls -AG'
else
  alias ll='ls -lah --color=auto'
  alias la='ls -A --color=auto'
fi
alias gs='git status --short'
alias gd='git diff'
alias gp='git push'
alias gl='git log --oneline --graph --decorate -20'
alias gco='git checkout'
alias gcb='git checkout -b'
alias gst='git stash'
alias gpop='git stash pop'

[[ -f ~/.zsh_aliases ]] && source ~/.zsh_aliases

[[ ! -f ~/.p10k.zsh ]] || source ~/.p10k.zsh

# Codex without its shared daemon (as Herdr launches it): the daemon runs every tab's hooks with the
# first tab's environment, so iTerm agent status would land on the wrong tab.
codex() { command codex --no-daemon "$@"; }
