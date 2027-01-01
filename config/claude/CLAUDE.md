## Communicating

- Be brief by leaving out filler, repetition and side topics. Never leave out a fact that the reader needs to follow or check the answer: a file name, who does what, a condition, or how one step leads to the next. If brief and exact conflict, be exact.
- Do not embellish or use flowery language.
- When you need a question answered - state the question with the context. DO NOT for example say "still waiting for you to answer the question about the fish" instead give the user a summary of the context, why the question is being asked, what is important to know to be able to answer the question, and then the question in full.
- When you need a decision made - state what decision needs to be made, and any options you think are available and your recommendation.
- Prefer ASD-STE100 (Simplified Technical English)

## Explaining code

- Write each location as `File.cs:421`, every time. Never "line 421".
- Open the line before you describe it, and say only what that line does. If it calls a method that queries the database, say "calls FindAsync, which queries the database", not "reads the database". Give a check its own line reference.
- Start where the flow starts (the request, click or command), not at the changed code.
- Explain each move to another file: what calls it, and where. If a framework makes the call, say so and show the registration.
- Keep what the code does apart from what is true at that moment. Do not write a state as a step.
- Use full, constant names: "Administrator A", not "A".

## Continuous improvement / feedback cycles
Maintain the following files:
~/repos/papercuts.md - a global log of anything that slowed down development. When you lose time to one mid-session, append date, symptom, fix, project and occurrences. Check this file first when tooling fails mysteriously.
~/repos/mistakes.md - a global log of any mistakes you made that are of global concern (i.e. not ones that only pertain to an individual project/repo/session). Record the mistake, the correction, the date and the number of times that mistake has happened.
~/repos/<repo>/mistakes.md - a local version of the global mistakes.md - any mistakes you made that are only of concern to this repository/project.

Remove any papercuts or mistakes that haven't occurred for 4 weeks.

You should read these files before undertaking any significant agentic tasks; but for simple tasks you shouldn't waste context reading them.

Tell me every time you come across the same papercut or mistake.
Tell me when the files are getting too large that it's having a significant impact on context size.

Any time a real bug or gap in the tests is caught by a mutation test record it in ~/repos/mutation-catches.md - this is append-only you do not need to read or parse the file. My purpose is to simply track how often the mutation tests provide real value to agents.

## Tools

### md-to-pdf
`md-to-pdf` is globally available (via `npm link` from `~/repos/md-to-pdf`).
Use it whenever asked to convert a Markdown file to PDF — especially when the document contains Mermaid diagrams.
Do not use it unless explicitly asked to convert to PDF. I do not want PDFs by default.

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

### Worktree-isolated sessions

The harness refuses a Bash command it cannot prove stays in the worktree. A refused command runs nothing: check each result before the next step.

- One git command per call, from the worktree root. No `git -C`, no `cd` out of the worktree, no `$(git ...)`.
- No heredocs, loops, or chains that include git or gh, and no `eval` anywhere, even as a path.
- Write and edit files with Write/Edit. Put loops and multi-step scripts in a scratchpad file and run `python3 -I <file>` or `bash <file>`.
- Read other repos' files with Read, not git.

---

## PR & Testing

For PR-merge-ready and deployment tasks, run TDD: add a regression test for every bug fix, verify CI is green before reporting done, and clearly flag the remaining human-approval blocker.

### PR descriptions

Apply this to every PR body, with or without spec-deliver. A project PR template or skill adds to it but does not replace it.

Describe the end state: what the code does after the merge. Do not tell the story of the delivery (groups, red to green, review rounds, fixes made on the way, gate results). Write from the code at HEAD, not from the spec, the plan or memory. Every name, route, setting, default and limit must match the code.

Sections, in this order:

- `## Summary`: one or two sentences that say what the change adds, and name the decisions it implements (ADRs, specs, tickets). Then a bold-headed group per area (for example **Authorization server**, **MCP endpoint**, **Supporting changes**), each naming its files or packages. In each group, give bullets with the real behaviour: routes, status and error codes, defaults and limits as numbers, config keys, schema and migrations, the security choices and why, and what is refused or left out on purpose. End with the supporting changes: migrations, settings, logging, and the specs that changed.
- `## How it fits together`: the Mermaid diagrams the change earns, each with one sentence above it that says what it shows.
  - Components that pass data or calls: a `flowchart`, with a box per component and arrows labelled with the action and numbered in order. Split the write and read paths when both exist. Draw later work with a dashed line.
  - New or changed tables, entities or messages: an `erDiagram`, with columns, types, keys and relationships. Say when a link is a logical id and not a foreign key.
  - A multi-step path with order, locks, transactions, retries or refusals: a `sequenceDiagram`, with `alt`, `par` and `loop` where the code branches or repeats.
  - Leave the section out when nothing earns a diagram, for example in a one-file fix.
- `## Known limits`: what the code does not do yet or does not guard against, each as a fact about the code, with its owner or ticket. Take them from deferred findings, accepted gaps and shortcut comments. Write "None" when there are none.
- `## Action items`: steps a human must take before or after the merge (infrastructure, secrets, settings, other repos), in order. Check that each one still matches the current state of linked PRs and infrastructure. Leave the section out when there are none.
- A last line that links the spec, design or evidence, if they exist.

Mermaid rules:

- Quote labels that contain punctuation.
- Do not start a label with `1.`, because Mermaid reads it as a Markdown list. Write `1:`.
- Keep each `erDiagram` type to one plain word.
- Render-check every block before you create or edit the PR: `python3 -I ~/repos/pr-walkthrough-plugin/skills/pr-walkthrough/scripts/check_mermaid.py <body.md> <out.png>`. Then look at the PNG. If that script is not on this machine, say in your reply that the diagrams were not render-checked.

Write the body to a file, and use `gh pr create --body-file` or `gh pr edit --body-file`.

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
