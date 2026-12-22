---
name: self-code-review
description: >
  Use when the user asks for a mechanical check of a branch before merging: "проверь ветку перед
  мержем", "прогони проверки по диффу", "self-code-review", "что сломается у пользователей после
  этой ветки". Diffs a head ref against origin/main and reports the CI gates (unittest, Jest, Qt6
  QML tests), coverage gaps, static security patterns around credentials and the CLI call, compatibility of
  settings and the fetch_usage.py → main.qml contract, docs drift — as a compact list of findings.
  Also callable from self-review with explicit refs.
allowed-tools: Read, Bash, Grep, Glob
---

# Skill: Self code review

The mechanical half of a review: what can be checked by walking the diff and running tools. Logic,
design and intent are not this skill's job — a human or `self-review` does that part. Named
`self-code-review` rather than `code-review` so it doesn't collide with Claude Code's built-in
`/code-review`.

Output is a list of findings, one line each, meant to be read by whoever asked: the user in the
terminal, or `self-review` folding them into its document. No decorative headers, no hand-aligned
tables.

## Inputs

| Input | Default | Meaning |
| --- | --- | --- |
| `BASE` | `origin/main` | what the branch merges into |
| `HEAD_REF` | `HEAD` | what to review |

`main` is the only long-lived branch and CI runs on push and pull request to it
(`.github/workflows/tests.yml:5-7`). There is no deploy: users get the widget as a `.plasmoid`
archive (built into `build/`, which is gitignored) or by `bash install.sh` from a checkout. So
"production" is every desktop that installs the next release — a broken setting or a broken fetch
has no server-side rollback. Pass `BASE` explicitly only for a branch stacked on another.

**When `HEAD_REF` is not the working tree**, read files with `git show <HEAD_REF>:<path>` rather than
`Read`. In that mode the test runs do **not** happen — they need a checkout, and this skill never
checks anything out. Report those steps as `не измерялось`; never write "tests green" for a run that
did not happen.

## Steps

### 1. Collect the diff

The diff runs from the merge base, not from the tip of `<BASE>`, so a base that has moved ahead with
commits the branch doesn't have changes nothing. Staleness bites in exactly one case: `main` has
advanced with commits that **are** in the branch — a stacked branch whose dependency got merged — and
the diff then carries files that are already in main.

`origin/main` is a local ref too; it only moves on fetch. Refresh it when you can, and don't stop
when you can't: the remote is SSH (`git@github.com:…`), and a session without network or without an
SSH agent fails the fetch.

```bash
git fetch origin main
```
Skipped or failed — check divergence without the network instead, and name the base in the output:
```bash
git rev-list --left-right --count main...origin/main
```
```bash
git log -1 --format='%h %ad %s' --date=short <BASE>
```
Then, either way:
```bash
git merge-base <HEAD_REF> <BASE>
```
Use the printed SHA as a literal string:
```bash
git diff <SHA>..<HEAD_REF> --stat
```
```bash
git diff <SHA>..<HEAD_REF> --name-status
```
```bash
git diff <SHA>..<HEAD_REF>
```

`--stat` is the file overview. Do not hand-draw a tree from it.

### 2. Test files

| Changed | Expected test |
| --- | --- |
| `package/contents/code/timeUtils.js` | `tests/js/timeUtils.test.js` **and** `tests/qml/tst_timeUtils.qml` |
| `package/contents/code/usage.js` | `tests/js/usage.test.js` **and** `tests/qml/tst_usage.qml` |
| `package/contents/code/fetch_usage.py` | `tests/python/test_fetch_usage.py` |
| `package/contents/ui/*.qml` | no automated test — `не измерялось`, manual check in `plasmoidviewer` |
| `package/contents/config/*`, `package/metadata.json` | no test — step 6 and step 7 checks, plus a read of the diff |
| `install.sh`, `Makefile`, `.github/workflows/tests.yml` | no test — read the diff |

- A new or changed function in `timeUtils.js` needs a case in **both** suites. The Jest wrapper
  exports functions by an explicit list (`tests/js/timeUtils.test.js:12`) — a new function missing
  from it is a `ReferenceError` in the test, not a silent pass, but a function the QML file uses and
  only Jest tests is half-covered: Node ignores Qt's `toLocaleDateString(locale, format)` format
  argument, so anything locale- or format-dependent is only really checked in the QML test.
- A new error path in `fetch_usage.py` with no `TestMain` case → finding: missing coverage. Every
  error string is a contract with `main.qml` (step 6), so the test pins the exact JSON.
- New parsing or formatting logic added to `main.qml` instead of `usage.js` (reading the response)
  or `timeUtils.js` (time formatting) → finding: it is untestable where it sits. That is the reason
  those files exist.
- How to write the tests is `.agents/skills/tests/SKILL.md`; don't restate it here.

### 3. Run the gates, then look at coverage

The CI gates, each as its own call, in CI's order (`.github/workflows/tests.yml:25,28,44`):

```bash
python3 -m unittest discover tests/python
```
```bash
npm test
```

QML tests need the **Qt6** runner. Check before running:
```bash
command -v /usr/lib/qt6/bin/qmltestrunner
```
Empty → `не измерялось` (CI installs `qt6-declarative-dev-tools`; locally it may be missing). Don't
substitute plain `qmltestrunner`: through qtchooser it may be the Qt5 one, which rejects the
unversioned `import QtQuick` with `Library import requires a version` and exits 1 — that is a wrong
tool, not a failing test. With the Qt6 runner present:
```bash
/usr/lib/qt6/bin/qmltestrunner -input tests/qml
```

Traps that make the results lie:

- **CI stops at the first red step.** Python runs first; when it fails, the JS and QML steps show as
  *skipped*, not passed. A red CI run tells you nothing about the suites after the failing one — run
  them locally before saying anything about them.
- **A failure on the base is not this branch's finding.** Run the failing test on `<BASE>`'s version
  of the files (or read the CI result of the merge base) before billing it to the branch; if it is
  red there too, label it pre-existing.
- **Jest coverage is blind to `timeUtils.js`.** The test loads it with `fs.readFileSync` and
  `new Function` (`tests/js/timeUtils.test.js:5-12`), so Jest never instruments it: `--coverage`
  reports `All files | 0`. That is *unmeasured*, not uncovered — judge coverage by reading the
  cases against the function's branches.
- **Python coverage needs `coverage`**, which is not a project dependency. Check with
  `python3 -c "import coverage"`; missing → judge by reading `TestMain` cases against the branches
  of `main()`, and say the number was not measured. Don't install anything.
- No coverage threshold exists and CI checks none. A finding is per uncovered branch, citing what
  was read: `[MED] Тесты · package/contents/code/fetch_usage.py:100 · ветка ненулевого кода выхода не
  покрыта — в TestMain нет случая`.

### 4. Style and house rules

There is no linter in the project and none in CI: no ESLint, no ruff, no `qmllint` gate. IDE
inspections exist (`ide-diagnostic`, per file), but they are not a gate and on QML they are noisy.
So this step is a read of the diff against the conventions the code already follows:

- User-facing text in QML goes through `i18n(...)` — every label, tooltip and error string in
  `package/contents/ui/main.qml` does. A bare string literal shown to the user → `[LOW] Стиль`.
- Colors come from `ThemeAdapter` (`package/contents/ui/ThemeAdapter.qml`) or `Kirigami.Theme`,
  spacing from `Kirigami.Units`. A hardcoded color or pixel spacing in a component breaks the
  Follow System Theme mode or HiDPI → `[MED]` if user-visible.
- `fetch_usage.py` uses the standard library only. It runs under the user's system `python3`, with no
  venv and no pip step in the install — a new third-party import works on the author's machine and
  fails on every other one → `[HIGH]`.
- `timeUtils.js` keeps `.pragma library` on its first line (`package/contents/code/timeUtils.js:1`)
  and takes `locale` as a parameter, because `Qt.locale()` is not reachable from a pragma library.
- New logic in `main.qml` that could be a pure function belongs in `usage.js` or `timeUtils.js`
  (see step 2).

### 5. Security (static, diff only)

The widget has no secrets of its own: Claude Code does the sign-in and the request, the script only runs
`claude -p /usage` and reads its report.

- Any code that reads `~/.claude/.credentials.json` or another credential store, or calls the Anthropic
  API directly, also as a fallback → `[CRIT]`.
- The prompt changed from exactly `/usage` (`package/contents/code/fetch_usage.py:30`): other text goes to a model and
  spends the user's limits → `[CRIT]`.
- `--setting-sources=`, `--strict-mcp-config` or `--tools=` dropped from `CLI_ARGS` — the user's hooks and
  MCP servers would start on every poll. `--bare` added — it ignores the claude.ai login.
- Raw events, stderr or environment values of `claude` logged (including at `--debug`) or put into an
  `{"error": ...}` value. `main.qml` shows unknown error codes verbatim (`default:` branch,
  `package/contents/ui/main.qml:155`), so anything in an error string ends up on screen.
- `claude` started through a shell, or with arguments built from settings.
- The command line built for the `executable` DataSource (`package/contents/ui/main.qml:236`):
  the engine runs it through a shell. Today only the script path goes in, single-quoted and escaped.
  Any configuration value, report field or other string concatenated into that command is shell
  injection → `[CRIT]`.
- The process timeout removed (`CLI_TIMEOUT`, `package/contents/code/fetch_usage.py:35`) — a hung run leaves
  `_fetching` true and the widget never polls again.

### 6. Backward compatibility (static, diff only)

Installed widgets keep their settings across upgrades, keyed by the names in
`package/contents/config/main.xml`. Plasma doesn't migrate anything for you.

- A config entry renamed or removed in `main.xml` — every existing user silently falls back to the
  default. A changed `<default>` changes behaviour for everyone who never touched that setting.
- An enum value of a String setting renamed (`timeLeft`/`exactTime`/`exactDate`, `spent`/`remaining`,
  `plasma`/`original`) with no handling of the old value — the comparisons in `main.qml`
  (`=== "exactTime"`, `=== "remaining"`) quietly take the other branch for upgraded users.
- `Id` in `package/metadata.json:12` changed — Plasma treats it as a different widget: the old one
  disappears from panels and desktops on upgrade.
- `X-Plasma-API-Minimum-Version` raised, or a QML import that needs a newer Plasma/Qt than 6.0.
- The stdout contract between `fetch_usage.py` and `main.qml`: an error code renamed on one side only
  (`no_cli`, `no_report`, `unavailable`, `timeout`, `cli_error`; `isTransient()` in `usage.js` decides
  which of them back off and keep the last values), or a field of the report renamed/re-scaled in the
  parser. `percent` is 0–100 (÷100), `monthly_limit`/`used_credits` are in centi-currency (÷100) —
  `docs/usage-report.json` shows the report's shape.
- A function in `timeUtils.js` renamed or its signature changed — `main.qml` and both test suites call
  it by name.

### 7. Docs and settings drift

- A setting added, removed or renamed without all three moving together: the `<entry>` in
  `package/contents/config/main.xml`, the `cfg_<key>` property on the config page
  (`package/contents/ui/configGeneral.qml`, `package/contents/ui/configAppearance.qml`) and the
  `plasmoid.configuration.<key>` reads. Grep the key across `package/` — a `cfg_` property with no
  entry never saves; an entry with no `cfg_` property is never editable.
  A default duplicated as a fallback (`ThemeAdapter.qml` repeats the `custom*` color defaults) must
  move with `main.xml`.
- A user-visible change with no entry in `CHANGELOG.md` → `[LOW] Доки`.
- A release (the branch bumps `CHANGELOG.md` to a new version) with `Version` in
  `package/metadata.json:15` not matching → `[MED] Доки` — the store and Plasma show that field.
- Architecture, settings, the `claude` command line, test commands changed with no matching edit in
  `AGENTS.md`; install or usage changed with no edit in `README.md` → `[MED] Доки`.

State the mismatch and stop there.

## Output

```
<git diff --stat output>

[CRIT] Безопасность · package/contents/ui/main.qml:187 · значение из настроек подставляется в команду DataSource без экранирования
[HIGH] Совместимость · package/contents/config/main.xml:20 · session1wResetMode переименован, старое значение у пользователей не обрабатывается
[MED]  Тесты        · package/contents/code/timeUtils.js:20 · formatTimeLeftCompact — нет случая в tests/qml/tst_timeUtils.qml
[MED]  Доки         · package/contents/config/main.xml · новая настройка, AGENTS.md «Configuration» не обновлён
[LOW]  Стиль        · package/contents/ui/RingGauge.qml:88 · строка «reset» без i18n()
[LOW]  Дизайн       · package/contents/ui/main.qml:152 · pre-existing: разбор ответа API можно вынести в чистую функцию

Итого: 6 — [CRIT] 1 · [HIGH] 1 · [MED] 2 · [LOW] 2
База: origin/main 4d17fb9 (2026-12-19), fetch не выполнялся — расхождения с main нет.
Не измерялось: QML-тесты — нет Qt6 qmltestrunner; покрытие timeUtils.js — Jest его не инструментирует; UI в plasmoidviewer не открывался.
Не покрыто: логика и дизайн — за человеком; линтеров в проекте нет.
```

One finding per line, sorted `[CRIT]` → `[LOW]`. Repo-relative paths, no absolute paths. Always end
with what was **not** measured, so the list doesn't read as exhaustive.

## Severity

| Prefix | Typical | Maps to the review doc |
| --- | --- | --- |
| `[CRIT]` | credentials read, logged or sent, shell injection into the DataSource command, a prompt other than `/usage` | Критично |
| `[HIGH]` | settings lost on upgrade, widget `Id` changed, a third-party import in `fetch_usage.py`, fetch ↔ UI contract broken | Высокий |
| `[MED]` | failing test suite, missing test for new behaviour, docs or settings drift, hardcoded colors | Средний |
| `[LOW]` | missing `i18n`, missing CHANGELOG line, design notes, pre-existing issues | Низкий |

The table is typical cases, not a lookup. Before assigning a severity, answer two things: **what
breaks**, and **what has to happen for it to break**. Something that needs a manual opt-in is not
`[HIGH]` however bad it looks when it fires. A pre-existing problem the diff merely touches gets
labelled pre-existing and keeps the severity its consequence deserves — don't demote it to `[LOW]`
just because it isn't new, and don't bill the author for it either.

## Called from `self-review`

`self-review` invokes this skill with `BASE=origin/main HEAD_REF=HEAD`. Nothing crosses an agent
boundary — these steps run in the same turn as the review — so in that mode:

- Don't print a report for the terminal; the findings go into `self-review`'s document.
- `self-review` owns severity sections, numbering (`C1`, `H2`, …) and the summary table. Produce
  findings with the prefixes above and let it map them.
- Anything needing judgment — is this scope creep, is the description missing, does this naming
  mislead — is out of scope here and stays with `self-review`.

## Rules

- Ground every finding in a line you actually read. No claim without `path:line`.
- Never report an unrun check as green. If a step was skipped — no checkout, no fetch, no Qt6 runner,
  no visual check — name it in the "Не измерялось" / "База" lines.
- Read from `<HEAD_REF>` via `git show` when it isn't the working tree.
- Read-only. This skill changes no files, installs nothing and never runs `install.sh` (it restarts
  `plasmashell`). It never checks anything out.
- Run each git/npm/python command as its own call.
- Emoji are not severity markers. Use the prefixes.
