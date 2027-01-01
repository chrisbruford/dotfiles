# dotfiles

Personal shell and AI-tooling configuration for Coder engineer workspaces (Linux), local macOS machines and Claude Code cloud sessions.

`install.sh` is idempotent: it runs on every Coder workspace start and is safe to re-run by hand to pick up changes.

## Install

```sh
git clone git@github.com:chrisbruford/dotfiles.git ~/repos/dotfiles
~/repos/dotfiles/install.sh
```

In Coder, point the workspace's dotfiles URI at this repo and it runs automatically.

### Claude Code cloud sessions

Add this to the cloud environment's setup script (claude.ai/code, environment settings). It runs as root before Claude starts:

```sh
git clone --depth 1 https://github.com/chrisbruford/dotfiles "$HOME/.dotfiles"
"$HOME/.dotfiles/install.sh" --cloud || echo "dotfiles install failed"
```

`--cloud` (also on when `CLAUDE_CODE_REMOTE=true`) applies only the Claude Code config, plugins and the language servers they need. It skips the git identity (the session harness owns it and signs commits), zsh and the shell config (Claude runs commands in bash). Because Claude starts language servers from its own `PATH`, which never reads `~/.zshrc`, cloud mode links them into `/usr/local/bin` (`DOTFILES_BIN_DIR` overrides it), leaving any existing file that is not a symlink alone.

Run the dotfiles step after anything else in the setup script that installs `node` or `dotnet`, so the language servers get installed. A .NET SDK installed outside the default locations must be registered (`echo <dir> > /etc/dotnet/install_location`) or `csharp-ls` cannot find the runtime. Plugins from private repositories fail to install in a cloud session; the step logs it and carries on.

### Requirements

- `git`, `curl`, `sudo`
- Linux: `apt-get` (Ubuntu/Debian)
- macOS: Standard setup installs Homebrew if needed on supported Apple Silicon Macs. Run from a terminal to confirm the installation and enter your administrator password if prompted. Existing Homebrew installs can also be used on Intel Macs. [Homebrew installation guide](https://docs.brew.sh/Installation)
- `python3` for the Claude Code and Codex CLI steps
- Optional: `claude` and `codex` CLIs — their setup is skipped if not on `PATH`

## What it does

| Step | Script | Result |
| --- | --- | --- |
| Git identity & defaults | `install.sh` | Global `user.name`/`email` (work), `main` default branch, `push.autoSetupRemote` (not in cloud mode) |
| Personal repos | `install.sh`, `config/git/personal.gitconfig`, `config/bin/gh` | Repos with a `github.com/chrisbruford/*` remote get the personal email and SSH key `~/.ssh/id_ed25519` (`includeIf hasconfig`, any folder, worktrees included). The `gh` wrapper in `~/.local/bin` uses the personal account's token for those repos; the work account stays active for everything else |
| Homebrew (macOS) | `install.sh`, `config/.zshrc` | In standard mode, uses existing Homebrew or runs its installer before setting up other tools. Adds Homebrew to the installer and Zsh paths when needed |
| Zsh | `scripts/setup-zsh.sh` | Installs zsh, tmux, oh-my-zsh, powerlevel10k, zsh-autosuggestions; sets zsh as login shell (not in cloud mode) |
| tldr | `scripts/setup-tldr.sh` | In standard mode, installs the Python client via pipx on macOS and Ubuntu/Debian. Installs pipx with Homebrew or apt if needed. Try `tldr tar` in a new shell. [tldr installation guide](https://tldr.sh/#installation) |
| Node | `scripts/setup-node.sh` | If `node` is not already available (on `PATH` or via an existing nvm), installs nvm and the LTS node and makes it the default; otherwise does nothing |
| Node tools | `scripts/setup-node-tools.sh` | If `npm` is available, installs `typescript-language-server` and `typescript` (Claude `typescript-lsp` plugin) and `pyright` (Claude `pyright-lsp` plugin) into `~/.npm-global` (any missing ones only; on `PATH` via `config/.zshrc`, and kept across nvm node switches) |
| dotnet tools | `scripts/setup-dotnet-tools.sh` | On macOS, uses Homebrew to install the .NET SDK if missing. If `dotnet` is then available, installs the `csharp-ls` global tool (needed by the Claude `csharp-lsp` plugin); `~/.dotnet/tools` is added to `PATH` in `config/.zshrc` |
| Shell config | `install.sh` | Copies `config/.zshrc`, `config/.zsh_aliases`, `config/.tmux.conf`, `.p10k.zsh` to `$HOME`; adds bash fallback aliases and an `exec zsh` hook to `~/.bashrc` (not in cloud mode) |
| Tools on PATH | `scripts/link-tools.sh` | Cloud mode only: links the npm and dotnet tools above into `/usr/local/bin` |
| Vim | `install.sh` | Writes a minimal `~/.vimrc` |
| Claude Code | `scripts/setup-claude.sh` | Syncs `config/claude/` into `~/.claude/` |
| Claude plugins | `scripts/setup-claude-plugins.sh` | Installs plugins (and their marketplaces) listed in `config/claude/plugins.json` |
| Codex CLI | `scripts/setup-codex.sh` | Syncs `config/codex/` into `~/.codex/` (skills into `~/.agents/skills/`), including agent status hooks and a Claude Code-style footer |
| iTerm2 (macOS) | `scripts/setup-iterm.sh` | Herdr-style iTerm: the "Herdr" profile, one tmux session per tab, the Files/Agents toolbelt panel, fonts and preferences (see below) |

> Files copied into `$HOME` (`.zshrc`, `.zsh_aliases`, `.p10k.zsh`, `.vimrc`, `~/.claude/CLAUDE.md`, agents, skills) are **overwritten** on each run. Make changes here, not in the live copies.

## Layout

```
install.sh                  Entry point
.p10k.zsh                   Powerlevel10k prompt config
config/
  .zshrc, .zsh_aliases      Zsh config (zshrc wraps `codex` as `codex --no-daemon`)
  .tmux.conf                tmux config (mouse, no status bar, prefix hint, per-tab iTerm identity)
  git/personal.gitconfig    Git settings for chrisbruford/* repos (~/.gitconfig-personal)
  bin/gh                    gh wrapper: personal token for chrisbruford/* repos (~/.local/bin/gh)
  iterm2/                   Herdr-style iTerm: tab launcher, profile generator, toolbelt panel
  claude/                   Claude Code user config (~/.claude)
    CLAUDE.md               Global instructions
    settings.json           Settings template (__HOME__ is substituted at install)
    plugins.json            Plugin marketplaces + plugins to install
    agents/                 Subagent definitions
    skills/                 Skills (deliver, tmux-*, pr-merge-ready, tracey, …)
    hooks/langfuse_hook.py  Stop hook for Langfuse tracing
    hooks/agent-status      iTerm agent status hook (Claude and Codex); no-op outside iTerm
    statusline.sh           Status line script
    statusline-pricing.json Seed pricing table for the status line
  codex/                    Codex CLI user config (~/.codex)
    statusline.py           Custom terminal footer using Codex session data
scripts/
  setup-*.sh                Per-tool setup steps
  link-tools.sh             Links language servers onto the system PATH (cloud mode)
  merge-claude-settings.py  Merges the settings template into the live settings.json
tests/                      Regression tests for the Claude config
```

## Claude Code settings merge

Claude Code rewrites `~/.claude/settings.json` at runtime, so the template is merged rather than copied (`scripts/merge-claude-settings.py`):

- **Enforced/unioned every run:** `env`, `permissions`, `hooks`, `statusLine`, `enabledPlugins`, `extraKnownMarketplaces`, `$schema`
- **Seeded once, then left alone:** everything else (e.g. `model`, `effortLevel`)
- Hook groups that invoke dotfiles-owned scripts (`langfuse_hook.py`) are replaced, not appended, so command-line changes propagate.

`statusline-pricing.json` is only seeded if missing; refresh it with the `statusline-pricing-refresh` skill.

## iTerm2 (macOS)

An iTerm setup modelled on [Herdr](https://github.com/herdrdev/herdr)'s look, applied by `scripts/setup-iterm.sh`:

- **Profile** `Herdr` (dynamic profile from `config/iterm2/herdr-profile.py`): Herdr's graphite colours, JetBrains Mono 14 Medium, Herdr's padding, and a hotkey window (the § key left of 1 on ISO keyboards) that slides down from the top of the screen. Each tab runs `config/iterm2/herdr-tab`: a new tmux session (`config/.tmux.conf`).
- **Toolbelt panel** `config/iterm2/herdr_panels.py`, an iTerm AutoLaunch script serving web view tools on `127.0.0.1:47321`: **Workspace** (Files above Agents), plus **Files** and **Agents** on their own. Files is the active tab's folder (the tmux pane's, inside tmux), with git marks and a read-only preview; it never reads outside that folder. Agents lists every Claude Code and Codex agent with its status; click to jump to it.
- **Agent status** comes from `~/.claude/hooks/agent-status`, run by Claude Code (`config/claude/settings.json`) and Codex (`config/codex/hooks.json`). It sets the agent's own tab's Session Status by `ITERM_SESSION_ID`. It replaces iTerm's own `cc-status` hook, which marks the active tab instead. Codex runs as `codex --no-daemon` (the `config/.zshrc` function, as Herdr launches it): Codex's shared daemon would run every tab's hooks with the first tab's identity.
- **Preferences** written on each run: Minimal theme, `Herdr` as the default profile, Workspace in the toolbelt. A running iTerm applies them on restart.

Manual, once per machine:

1. iTerm: **Scripts > Manage > Install Python Runtime**, then restart iTerm (the panel needs it; `setup-iterm.sh` says when it is missing).
2. **View > Show Toolbelt**.
3. Codex: run `/hooks` and trust the hooks (again whenever their command line changes).

## Codex

Codex gets its own `AGENTS.md`, agent `.toml` files and Codex-specific skills. Skills shared with Claude Code (`azure-ad-sso`, `code-flow`, `liberis-brand`, `pr-merge-ready`, `tracey`) are symlinked from `~/.claude/skills/` rather than duplicated. Both kinds go in `~/.agents/skills/`, the personal skills folder that Codex documents. If a shared skill is already a real folder there, setup moves it to `~/.agents/replaced-<skill>.*/` first.

On versions with custom status line support, setup enables and selects the Claude Code-style footer. It shows the active model, a context bar, the Git repository and branch, and the 5-hour and weekly usage bars with reset times when Codex supplies them. The footer also shows Codex-reported cost or credits when available. Restart the CLI after installation to load the provider.

## Tests

Stdlib-only and offline:

```sh
python3 -m unittest discover -s tests -v
```

CI (`.github/workflows/check-code.yaml`) runs the tests on Python 3.12 (matching the Coder image) and validates that `settings.json` and `plugins.json` parse.
