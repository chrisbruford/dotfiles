## Tools

### md-to-pdf
`md-to-pdf` is globally available (via `npm link` from `~/repos/md-to-pdf`).
Use it whenever asked to convert a Markdown file to PDF — especially when the document contains Mermaid diagrams.
Do not use it unless explicitely asked to convert to PDF. I do not want PDFs by default.

```sh
md-to-pdf <input.md>                          # PDF saved alongside input file
md-to-pdf <input.md> -o <output.pdf>          # explicit output path
md-to-pdf <input.md> --theme forest           # Mermaid theme: default|forest|dark|neutral
md-to-pdf <input.md> --page-size Letter       # A4 (default) or Letter
md-to-pdf <input.md> --title "My Doc"         # custom header title
md-to-pdf <input.md> --no-footer              # omit page numbers
```

Requires system Chrome (auto-detected). Uses `puppeteer-core` + Mermaid.js v10 CDN.

---

## Deployment & Secrets

When deploying via 1Password, use the exact secret/item names the user provides and do not re-check sign-in status or add `--yes` flags to coder commands.

---

## Git Workflow

Before any destructive git operation (rebuild, force-push, rebase), always fetch from remote first and confirm the branch base.

---

## PR & Testing

For PR-merge-ready and deployment tasks, run TDD: add a regression test for every bug fix, verify CI is green before reporting done, and clearly flag the remaining human-approval blocker.

---

---

## Dotfiles

My portable config lives in the dotfiles repo (github.com/chrisbruford/dotfiles, cloned at `~/repos/dotfiles`). Its `install.sh` overwrites the live copies on every run. A change made only to a live file is lost at the next install and is missing on my other machines.

When you change local config that I would want on another machine, make the same change in the dotfiles repo:

- Find the file that owns it in the repo README ("What it does" and "Layout"). The repo manages, among others: zsh (`~/.zshrc`, `~/.zsh_aliases`, `~/.p10k.zsh`), `~/.tmux.conf`, git defaults, `~/.vimrc`, Claude Code (`~/.claude`: CLAUDE.md, settings.json, hooks, agents, skills, status line), Codex (`~/.codex`: AGENTS.md, hooks.json, agents, skills) and iTerm2 (the Herdr profile, the toolbelt panel, the theme, the default profile, the toolbelt and the hotkey window).
- Edit the repo's source file, not only the installed copy. Some files are templates (`__HOME__` in settings.json and hooks.json). Some are generated: iTerm's Herdr dynamic profile comes from `config/iterm2/herdr-profile.py`, and iTerm preferences come from `scripts/setup-iterm.sh`.
- iTerm's Settings window saves to `com.googlecode.iterm2`, and `herdr-profile.py` overwrites the Herdr profile. Read the live value (`defaults read` or `defaults export`) and put it in one of those two files.
- If the config is portable but the repo does not manage it yet, tell me and offer to add it.
- Do not put a machine path, a secret or a token in the repo. Leave out settings that apply to one machine only (work credentials, caches).
- Work on a branch from `origin/main` in a worktree and run the tests (`python3 -m unittest discover -s tests`). Commit, push or open a PR only when I ask.
