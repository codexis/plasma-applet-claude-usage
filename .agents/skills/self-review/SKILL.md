---
name: self-review
description: >
  Use when reviewing your own branch or PR as a working document kept until merge: "self-review",
  "ревью своей ветки", "разбери мой PR", "ревью PR 3", "посмотри текущую ветку, сделай подробное
  ревью", or when continuing an existing review file across sessions: "актуализируй ревью", "отметь
  разобранное", "что там по M3". For a one-shot mechanical report on a diff that writes no files,
  use self-code-review on its own.
allowed-tools: Read, Write, Edit, Glob, Grep, Bash, Skill, Agent
---

# Self-review

Review your own branch as a document that outlives the session. The author is the user and you, so
there is nobody to persuade and no comment to post — the file exists to hold evidence, so a claim
never has to be re-derived, and to record what the two of you decided about each finding.

Two habits matter more here than in a review of someone else's code. First, everything you wrote
earlier — previous reviews in `life-docs/reviews/`, a plan, your own status lines — is a hypothesis,
not a source. Second, the branch is open in front of you, so every finding comes with the temptation
to fix it; most of the discipline below is about not doing that.

## When to activate

- The user asks for a review of the branch they are working on, by name or as "текущая ветка", or of
  an open PR by number.
- The user continues an existing review file: "что там по M3", "актуализируй ревью", "отметь
  разобранное".

Not this skill: a one-shot mechanical report on a diff — that is `self-code-review`, which writes no
files. `self-code-review` is *also* a component here: step 2 runs it.

## Output

- One file per review, in `life-docs`, not in the repository:
  `/mnt/data/dev/web/life-docs/reviews/plasma-applet-claude-usage/<DD-MM-YY>_<branch-slug>.md`.
  `DD-MM-YY` is the day the file is created; the slug is the branch name without its prefix
  (`feat/extra-usage-ring` → `extra-usage-ring`). A bare diff on `main`, with no branch of its own —
  the topic of the diff in English kebab case instead. `Write` creates the directories, so no `mkdir`
  step; writing outside the repository asks for confirmation, and that prompt is expected.
- A caller that passes the path explicitly — the `do` skill does, under
  `life-docs/issues/plasma-applet-claude-usage/` — wins over this rule.
  The `do` skill keeps its plan next to the review (`*_plan.md`, `plan.md`). It is not a review:
  don't continue it, and don't take it as a source.
- **Look for the file before creating one.** `Glob` both
  `/mnt/data/dev/web/life-docs/reviews/plasma-applet-claude-usage/*.md` and
  `/mnt/data/dev/web/life-docs/issues/plasma-applet-claude-usage/**/*review.md`, and continue the one
  for this branch, in place.
- The document is **Russian** throughout. Nothing in it goes to GitHub, so there are no English
  comment blockquotes.
- Skeleton, sections, numbering and status-line shape:
  [references/review-file-format.md](references/review-file-format.md). Read it before writing the
  file the first time.
- This skill never writes to GitHub and never commits. See the rules.

## Process

### 1. Establish what you are reviewing

```bash
git merge-base HEAD origin/main
```
Use the printed SHA as a literal string:
```bash
git log --oneline <SHA>..HEAD
```
```bash
git diff --shortstat -M <SHA>..HEAD
```

Reviewing a branch that is not checked out: refresh it best-effort and read through the ref, never
by checking out.
```bash
git fetch origin <branch>
```
The remote is SSH (`git@github.com:…`); without network or an SSH agent in the session the fetch
fails — don't stop, work from the local `origin/<branch>` and say in the header that it wasn't
refreshed. Files come from `git show <ref>:<path>`.

PR metadata is optional enrichment. Two calls, not one chain — `&&` doesn't match the allow-list in
`.claude/settings.json` and prompts every time:
```bash
command -v gh
```
Empty output and exit 1 mean it isn't installed. That is an answer, not a failure to investigate:
skip the block and note in the header that PR metadata wasn't read.
```bash
gh auth status
```
When both pass:
```bash
gh pr view <number> --json number,title,state,baseRefName,headRefName,body,additions,deletions,changedFiles,url
```
Without `gh` the PR number comes from the user, or the header names no PR. Say which of the two
happened — a header naming a PR whose description nobody read is the same kind of lie as a green
check that never ran.

The header carries the branch, the base, the diff stat and one line saying this is a review of your
own branch: it tells the next reader why the tone is different.

### 2. Run the mechanical half

```
Skill(skill: "self-code-review", args: "BASE=origin/main HEAD_REF=HEAD")
```

This is not a call that returns a value. `self-code-review` declares no `context: fork`, so its body
loads into this same turn and **you** execute its steps: the three test suites, the coverage reading,
the house conventions, the token/shell-injection and settings-compatibility passes, docs and
settings drift. What they produce carries `[CRIT]`/`[HIGH]`/`[MED]`/`[LOW]` prefixes — map those onto
`C1`/`H2`/… as you write the document, and print no separate terminal report.

Pass the real base: for a branch stacked on another, that is the branch below, not `main`. With
`HEAD_REF=origin/<branch>` — nothing checked out — `self-code-review` runs no tests and returns them
as «не измерялось»; if the numbers matter, the user checks the branch out. Neither skill checks
anything out on its own.

Then read the diff for what no tool sees: whether the change belongs in this branch at all, naming,
and scope creep — which in your own branch is the finding you are least likely to raise unprompted.
Read the **files**, not only the hunks, wherever the hunk doesn't explain intent; half the findings
in a good review come from what surrounds the change. The whole package is small (`main.qml` is the
largest file), so reading a changed QML file in full is usually cheaper than reasoning from hunks.

Past ~20 files or ~1k lines, offer to fan out `Agent` readers by area: the UI
(`package/contents/ui/`); fetch and formatting with their tests (`package/contents/code/`,
`tests/`); settings and packaging (`package/contents/config/`, `package/metadata.json`); tooling
(`install.sh`, `Makefile`, `.github/workflows/`); docs (`AGENTS.md`, `README.md`, `CHANGELOG.md`);
agent infrastructure (`.agents/`, `.claude/`). Each returns findings with `file:line`. Offer it,
don't do it silently — the user may prefer you read it all.

### 3. Verify before writing anything down

This is the step that separates a useful review from a plausible one.

- **A comment in the code is a claim to check, not a fact to repeat.** If a comment says the
  script tries another path for `claude`, open `find_cli` and see whether that branch is live code. Comments and docs drift; reviews that inherit their errors are worse than no review.
- **Your own documents carry no authority.** Previous reviews in `life-docs/reviews/`, a plan file
  and your earlier status lines are things you wrote, not things the repository guarantees. Check
  them against the code the same way you would check a stranger's comment. `AGENTS.md` is in the
  same position: it describes intent, and the code may have moved.
- **Count instead of estimating.** "~700 characters", "30+ call sites" — either compute it or drop
  the number.
- **Trace the guard.** Before claiming blast radius, find what gates the path:
  - `_fetching` in `doFetch` (`package/contents/ui/main.qml:231`) — a second fetch while one is in
    flight is dropped, and `onNewData` is the only place that clears it;
  - `applyError`: a transient code (`isTransient()` in `usage.js`) doubles the poll interval up to
    `kPollMax` and keeps the last values as `stale`, any other error clears them;
  - `extra_usage === null`/`undefined` hides the third ring, `is_enabled === false` greys it;
  - `errMode` on every `RingGauge` (`!root.valid5h`, `!root.valid7d`, `!root.loaded`) — what the user
    sees while there is no data;
  - `MOCK_RESPONSE` in `main()` (`package/contents/code/fetch_usage.py:148`) — only when the script
    sits under a `.git` checkout, so it never fires in an installed widget;
  - the order in `find_cli` — `PATH` first, then the fallbacks.

  Scope claims collapse under this check more often than they survive.
- **Prove a coverage claim by mutation, not by reading.** "Nothing tests this" is a hypothesis.
  1. Break the value.
  2. Run the suite that should catch it: `python3 -m unittest discover tests/python` or `npm test`
     (the QML suite only where the Qt6 runner exists); count and name what fails.
  3. Restore and confirm the file is byte-identical: `git checkout -- <path>`, then `git status`.
     That checkout is not on the allow-list and will ask for confirmation — the prompt is expected,
     not a wall to route around.

  Record which symbol was mutated: a mutation table without that is unreproducible. This is what
  turns "probably untested" into a finding, and it also catches the opposite: a guard you assumed was
  missing but isn't.
- **Run the thing where you can.** A throwaway `tests/python/test_tmp_<topic>.py` or
  `tests/js/tmp_<topic>.test.js` settles in minutes what argument never will: write it, run it,
  delete it, then check `git status` is clean again. For UI behaviour, `plasmoidviewer -a ./package`
  runs the widget from the checkout without installing it. Loaded from there, the script sits under
  `.git` and serves `dev/mock/response.json` — confirm it by the mock's numbers on screen — so you
  can edit the mock to reach a state (an `{"error": "unavailable"}`, extra usage disabled, `null`
  fields). Restore the mock afterwards. Never run `install.sh` for this: it restarts the user's
  `plasmashell`.
- **Re-measure when the user contradicts you.** They know the environment — their Plasma version,
  their theme, what the widget shows on their panel; your model of it comes from files.

### 4. Write findings

Severity by consequence: what breaks, and what has to happen for it to break.

Lenses for specific kinds of change are in [references/lenses.md](references/lenses.md).

**Every finding says whether this branch caused it.** Not as a footnote — it decides the mark in step
5 and it is the first thing the user will ask. Three cases, and they read differently: the branch
introduced the cause; the branch inherited the mechanism untouched; the branch replicates an existing
pattern by adding another instance of it.

Shape: a heading with number and short title, a status line when it carries a mark, the evidence with
`path:line`, then `**Решение**` where there is an unambiguous one — as code if it is one line. Three
rules of wording that are worth the space: state a proposal, not a verdict; keep the arithmetic that
convinced you in the body and let the finding say the consequence; a batch of same-kind nits is one
entry with a list, not ten entries.

### 5. Status marks

Two positions in one cell — origin, then status. The origin is set once and survives every status
change.

| Position | Mark | Meaning | Who sets it |
| --- | --- | --- | --- |
| origin | 💡 | the user found it | you, when they bring it |
| origin | *empty* | you found it — agent findings get no origin mark | — |
| status | *empty* | not looked at | — |
| status | ⚙️ | the user asks their first question about a finding, or you start reworking it | you, automatically |
| status | ✅ | the agreed action is done — code changed and the tests run, or a deliberate acceptance named in the PR description | the user, on request |
| status | ❌ | out of the branch's scope, or it didn't survive checking | the user, on request |

Cell: `| 💡✅ | M3 | …`. Heading: `### M3. <title> 💡✅`. Write `⚙️` with its `U+FE0F` — without the
selector it decays into a plain text glyph, and the difference is invisible in a terminal.

Set `⚙️` the moment a discussion starts, in both the heading and the summary table, and keep the two
in sync. When you rework a finding, record what changed and what is still open in its status line —
that is what makes the mark worth having.

`✅` means the agreed action was completed, **not** that the consequence was eliminated. A finding can
be closed by documenting a break the branch deliberately accepts, with nothing guarding it afterwards
— say so in the status line rather than letting the mark imply a fix.

### 6. One criterion across the whole set

Before marking a set of findings, write down the single test the mark encodes, apply it to every
finding, then re-read the column as a column. Two ways the column starts lying, both invisible while
findings are written one at a time:

- **A secondary difference leaks into the classification.** Two findings meet the primary test
  equally — the agreed action is done for both — but one of them also has a test pinning it, and that
  is what ends up deciding its mark.
- **A qualifier is applied unevenly.** Two findings say "inherited from main" and two don't,
  although the mechanism is equally external for all four.

The criterion is about the **status** position only. Origin records where a finding came from, so it
isn't a judgment to be applied uniformly across a set — but it does have to match between the table
and the heading, and the script checks the two positions separately so it can say which one diverged.

Marks live in two places — the summary table and the finding heading. Keep them in sync and let the
script in step 7 check that rather than your eyes.

### 7. Finish the pass

```bash
python3 .agents/skills/self-review/scripts/check-citations.py <review file>
```
That runs both halves: every `path:line` resolves, and the summary table agrees with the finding
headings. `--table` **narrows** it to the table check only (`help="только проверка таблицы"`), so pass
it while iterating on marks and never as the final check — the citation half is the one that catches
silent rot. Exit 0 clean, 1 problems, 2 usage. Citations into life-docs (absolute paths) are not
checked by the script — verify those by hand. Neither half survives being done by eye: a line number
that moved and a mark that differs between table and heading both read as correct until the script
says otherwise.

Run it from the repository root: the review file lives in life-docs, but the citations are resolved
against the repository the shell is in.

For the whole backlog rather than this one document — which review still holds findings nobody has
looked at:

```bash
python3 .agents/skills/self-review/scripts/review-status.py
```
It lists documents unmarked-findings-first — that ordering is the backlog — and flags a document
whose table disagrees with its headings instead of counting it.

The branch under review is normally checked out, so the working tree is the right target and no
`--ref` is needed. Add `--ref <branch>` when you have moved off it, or when the branch was never
checked out; the script prints a reminder when you omit it, so this is not something to memorise.

**Cite as repo-relative `path:line`, always.** A symbol reference (`doFetch:182`) is invisible to the
checker and the document looks verified while nothing was. An elided path is resolved by suffix
against **tracked** files only (`git ls-files`, or `git ls-tree` with `--ref`); one that matches
several of them comes back as «неоднозначно: N совпадения по суффиксу», which is a problem to fix,
not a verification. An untracked file never takes part in suffix matching — cite it in full; with
`--ref` it doesn't exist at all. Cite a skill by its real path, `.agents/skills/tests/SKILL.md:12`:
`.claude/skills` is a symlink, and with `--ref` nothing is behind it. The form that works:
`package/contents/ui/main.qml:182`. A file at the repo root is cited by name alone: `install.sh:20`,
`Makefile:3`. Extensionless names the checker knows are `Dockerfile`, `Caddyfile`, `Makefile`,
`.dockerignore` and `.gitignore`; any other extensionless file is invisible to it.

### 8. Keep the document true as the branch moves

A self-review outlives its base. When the branch is rebased — especially onto a dependency that just
merged — three things rot at once, and none of them announce themselves:

- **Line numbers.** A merge that adds two imports above shifts every citation below it. Re-run
  step 7.
- **Numbers.** Test counts and diff stats were measured against a base that no longer exists.
  Re-measure; do not carry them forward. If something cannot be re-measured, say which figure is from
  the old base.
- **Status lines describing code that changed since.** A finding whose fix was later reworked will
  describe the intermediate version. Re-read the statuses of closed findings against the tree.

### 9. Report (Russian)

The file path, what was found by severity, and — separately — what you could not verify and why.
Never imply coverage you don't have: an unrun suite, QML tests skipped for lack of a Qt6 runner,
UI never opened in `plasmoidviewer`, a theme or Plasma version you didn't try, PR metadata read from
nowhere.

## Rules

- **Ground every claim** in a `path:line` you read, written repo-relative.
- **Never set `✅` or `❌`.** Both are the user's call; `⚙️` and `💡` are yours. See step 5.
- **Mark pre-existing problems as pre-existing**, and **don't grow the branch to fix what it
  inherited.** If the mechanism is untouched and the file is not in the diff, it is out of scope:
  record it, name where the fix belongs, and stop. When the author is you, the pull is toward paying
  main's debt out of this branch.
- **Correct yourself visibly.** When a finding turns out overstated, leave the correction in the
  document instead of quietly rewriting it. The visible history is why the rest can be trusted.
- **Never commit, never push, never post to GitHub.** `gh` is used read-only, for metadata. The user
  does the rest.
- **Minimal edits on request.** Asked to change one finding, change that one; leave the surrounding
  text alone.
- **Step numbers here are addresses.** `references/lenses.md` and the review documents already
  written refer to steps by number. Renumbering the steps breaks those references silently.
- The document is for the user, so it gets no word counts and no English-polish pass.
- Run each `git`/`gh` command as its own call.

## Anti-goals

Don't produce a numbered list of everything imperfect in your own branch — a review that flags twenty
nits and one real bug buries the bug, and in a self-review it also invites you to fix all twenty. Rank
by consequence, keep a section for what you checked and found correct, and treat "this is inherited"
as a complete answer rather than a reason to keep digging.
