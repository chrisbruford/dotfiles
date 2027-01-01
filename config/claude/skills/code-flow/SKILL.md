---
name: code-flow
description: Explain how any code works by following one real example through it, from the click or request to the result, as an interactive page. Works for a feature, a concept, an endpoint, a job, a branch or a PR; no PR is needed. Each step says in plain words what happens, names the file and line, shows that line of code, and opens to show the code around it. Cases such as allowed and refused can be switched. Use when the user wants to understand or follow how code runs - "show me the flow of how a user adds a new record", "how does sign-in work in the code", "what happens when I click Save", "walk me through the logic", "trace this flow", "explain step by step how the code in this PR works" - also when they do not ask for a page. Not for a one-line answer such as where a function is, and not for reviewing a large diff grouped by concern (pr-walkthrough).
---

# Code flow

`<skill-dir>` means the folder that holds this SKILL.md. Replace it with the real path.

The reader wants to follow the logic in their own head, with the code next to it. They do not want a summary of the files or of the diff. Tests, specs and docs stay out unless they ask.

You write one file, `flow.json`. `scripts/build.py` reads every code line from git, marks the lines that the PR changed, checks your work, and fills `assets/template.html`. Never type source code into `flow.json`, and do not edit the template for one page.

If `examples/` exists on this machine, read a `flow.json` in it before you write your first one, for the tone, the size of a step and the use of each field. It is not in the dotfiles repo, because that repo is public and the example describes private code. Keep it so.

## Steps

1. **Pin the code.** Every line on the page comes from one commit.
   - **A feature or concept:** use the code that the user is looking at, which is `HEAD`. If the files on the way have uncommitted changes, or changed on the default branch since (`git diff --stat HEAD origin/main -- <files>`), say so in the report. Leave `base` out.
   - **A PR or branch:** `gh pr view <n> --json title,body,state,headRefOid,baseRefName`, then `git fetch origin pull/<n>/head`. If `gh` fails, the fetch is enough: go on, and say in the report that you did not read the description. Use the head SHA, and set `base`.
   - Do not switch the user's branch. Read with `git show <sha>:<path>`, or in the working tree if it is on that SHA.
2. **Find the point of the flow.** Say it in one sentence, which is the heading.
   - **A feature or concept:** what the code does between the start and the result ("Placing an order reserves the stock first, then takes the payment"). Find the entry point by searching from the outside in: the words on the button, the route, the command name. If the name fits several flows, follow the one that a user meets most, and say which one you chose. Ask only if the choices have little in common.
   - **A PR or branch:** what is different at run time. Read the diff without tests and docs.
   - The row where that happens gets `"look": "key"`.
3. **Choose one real example.** One concrete action with named people or things, and real-looking values. If other entry points lead to the same code (an import, an API, a bulk action), list them in `others`.
4. **Trace it.** Start where the program receives the request (or the click, event, command or job), not at the changed method. Open every file on the way and follow each call to the response. Write down each jump: who calls it, at which line, and how the reader gets there. Do not work from memory or from names. When a library does part of the logic, read the version that the repo installs.
   - **Go from end to end.** A feature that starts on a screen runs from the click, through the client and the server, to what is stored, and back to what the user sees.
   - **Keep it followable:** 20 to 40 cards that run in one case. Give a card to a line that decides something, changes something, or moves to another place. Pass over plumbing (mapping, logging, wrappers) in the `say` of the caller, and name the file there. If it is still too long, follow the main path in full, and name what you left out in the report.
5. **Write `flow.json`** in the scratchpad, by the rules below.
6. **Build:** `python3 -I <skill-dir>/scripts/build.py flow.json index.html --repo <repo>`. Fix every problem it lists until it prints `ok`.
7. **Read each row against its code.** The script cannot check meaning. For each `say`, look at the featured line only and ask: does this line do that? See "Say only what the line does".
8. **Look at it:** `bash <skill-dir>/scripts/shots.sh index.html shots`, then read the screenshots. It starts a browser with `agent-browser`, so a sandbox can block it: ask to run it outside. If you cannot, say in the report that nobody has looked at the page. Each case is saved in parts, top to bottom: check that the right rows are dimmed in each. Also look for clipped text, overlaps and map labels that are too long.
9. **Publish it as an artifact.** Read the artifact guide (topic `pages`) first if you have not done so in this session. Artifacts start private. If there is no artifact tool, give the path of the file.
10. **Report** in a few lines: the link, the one-sentence answer, the example you followed, and anything you did not read or are not sure of. Do not repeat the steps in chat.

## Rules for the text

These come from real readers who lost the thread.

- **Say only what the line does.** `var user = await users.FindAsync(id)` "calls FindAsync to load the user's details". It does not "check the user's rights": that is another line, and gets its own row. If a line only loads something, say that nothing checks it yet.
- **Setup lines.** A line such as `app.UseAuthentication()` ran at start-up, not in this request. Say what it sets up ("Adds the authentication middleware, which validates the cookie"), and let the next row's `via` say who calls what.
- **A call is not the work.** A line that calls a method that queries the database "calls X". Put `"db": true` on a row only when the featured line itself runs the query, or awaits a call whose purpose is the query.
- **Show every jump.** When a framework makes the jump (middleware, a policy handler, dependency injection, routing, an event, a callback), set `"jump": true`, say who calls it in `via`, and show the registration in `more`. The reader must never ask "how did we get to this file?".
- **Library code has no card.** Cards show only files in the commit. Put what the library does in the `via` or `say` of the next row, or in a `note` when it needs more than a sentence, and name the library. In the report, list each claim about a library that you did not check in its source.
- **Functions that run later.** When code passes a function to run later, say so at that row, name the lines, and say "the function from step 7" when it runs.
- **A step is something that the code does.** A fact about the state of the system ("the copy can be out of date") is not a step. Use a `band` for a state that lasts, a `meanwhile` for an event outside this flow (another request, a release), and a `note` for a reason. Put the `note` directly before the code that acts on it, and say if the code tests for that state or only works around it. When no code acts on it, as in many "before the PR" cases, say that in the `note`.
- **Name things in full, the same way each time.** "Customer A", "Customer B" and "Clerk Bob", never "A" or "Bob". Give a thing that lives across steps one name ("the stored price"), and define it at the row that creates it.
- **Name the file with each line number:** `OrderWriter.cs:93`, never "line 93". Use the file name only, as the card does. Add the folder only when two files on the page share a name.
- **`via` names its target:** "calls ReserveStock", "returns to SaveOrder", "then, in SaveOrder", "ASP.NET Core calls ValidateCookie". Never only "calls".
- **Short sentences, simple words, present tense.** One or two sentences for each row. No em dashes. Follow the user's own writing rules too.

## flow.json

```jsonc
{
  "commit": "<head sha>", "base": "origin/main",   // base gives the "New or changed in the PR" tags. For a PR merged with a merge commit, give the SHA it started from. Leave it out when there is no PR
  "logo": "jigsaw",                                // only for Jigsaw code; leave it out for others
  "title": "Stock re-check flow",                  // browser tab, 2 to 5 words
  "search": "...",                                 // 2 or 3 sentences: what the page shows, in words people search for
  "heading": "PR 12 checks the stock again before it saves the order",
  "lead": "Example: Customer A orders the last lamp with `POST /orders`. Pick a case to see which code runs.",
  "framework": "ASP.NET Core",                     // who makes the jumps; can be "the browser, vue-router or ASP.NET Core"
  "cases": [{"id": "sold", "label": "Customer B buys the lamp first", "result": "What happens, in 2 or 3 sentences."}],
  "bands": [{"label": "The stored count can go out of date", "from": "load", "until": "lock", "map": "short label"}],
  "map": [{"step": "2", "label": "Load the stock count", "look": "band1", "cases": ["sold"]}],
  "flow": [ /* rows, top to bottom */ ],
  "othersHeading": "Other writes use the same check",
  "others": [{"say": "Change the amount of an order", "at": "OrderCommands.cs:139", "show": "116-139"}]
}
```

Rows in `flow`:

| Row | Fields |
|---|---|
| Step heading | `step` ("1", "10a"), `heading` |
| Code | `depth`, `via`, `say`, `at` ("File.cs:28"), `show` ("26-36"), and when needed `mark` ([35]), `more`, `look`, `jump`, `db`, `id` |
| Event outside this flow | `meanwhile`, `map` (a short label). Start the text with when it happens, in bold: "**Meanwhile, in another request:**" |
| Reason | `note` |

- **Every row** can have `cases` (it runs only in these) and `absent` (it did not exist in these, for a "before the PR" case). Code rows and headings are dimmed in the other cases; `meanwhile` and `note` are hidden.
- **`cases`:** the first is shown first, so make it the one that shows the point of the flow. For a feature: the normal case, then the one or two refusals or branches that a reader will ask about. For a PR: the problem case, the normal case, and the problem case before the PR. One case is allowed; the buttons are then hidden.
- **`at`:** the line that does the work, not the signature or a brace. Give more of the path when the name is not unique.
- **`show`:** the whole method if it is short, otherwise the part that explains the line. At most 60 lines.
- **`more`:** other places that the reader needs, each with `label`, `at`, `show`. Use it for registrations and for the called method when no row shows it.
- **`depth`:** 0 is the outermost code. A called method is one deeper than its caller. After a return, go back to the caller's depth. When the flow moves to another program (browser to server, server to job), start a new step at depth 0 with `jump` and a `via` such as "the browser sends POST /orders". The way back is the same: "the browser gets the answer, and TanStack Query calls onSuccess".
- **`look`:** `key` for the heart of the flow, `refused` for a refusal, `band1` or `band2` (the first or second in `bands`) for a row that uses what that band is about. Usually one row is `key`, at most three.
- **`bands`:** 0 to 2, and a band can have `cases`. `from` and `to` (inclusive) or `until` (exclusive) are row `id`s.
- **`map`:** 3 to 8 stops in each case. Use two entries with different `cases` when a stop differs. `"look": "gone"` marks a stop that does not exist in that case.
- **Text** can use `` `code` `` and `**bold**` only.

## What build.py refuses

A file or line that is not in the commit, a featured line with no code, a bare "line 93", an em dash, a `via` with no target, a row below depth 0 with no `via`, a depth that skips a level, a "calls X" when the code shown for the caller does not contain X, more than 45 cards in one case, and steps, cases, bands or map stops that do not match. Fix the flow and not the wording: a refused "calls X" normally means that a row is missing.
