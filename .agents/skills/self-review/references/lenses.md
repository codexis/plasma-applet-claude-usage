# Lenses

Short checklists per kind of change. Use the ones the diff actually touches.

Everything mechanical — the three test suites, the coverage reading, house conventions, the token and
shell-injection patterns, settings compatibility, docs and settings drift — is `self-code-review`'s
job and already ran in step 2. What follows is the judgment it cannot make.

## Any diff, first pass

- **Scope.** Does every file belong to the stated purpose? A behaviour change riding along in a
  refactoring or tooling branch is the most common finding worth raising: it needs its own
  justification, its own CHANGELOG line and its own revert path.
- **Description.** No description on a large diff is a finding in itself — say what would make it
  reviewable (usually: split the independent parts out).
- **Base and staleness.** How far behind is the branch, and did anything it touches change on the
  base meanwhile? Both work offline, no fetch needed:
  `git rev-list --count <merge-base>..origin/main` and
  `git log --oneline origin/main -- <path>` for the files that matter.
- **Tests.** New behaviour with no test is a finding. The patterns are in
  `.agents/skills/tests/SKILL.md` — don't re-derive them here.

## QML (`package/contents/ui/`)

- **Bindings, not assignments.** A property assigned imperatively (`x = …` in a handler) loses its
  binding forever; a later change to its inputs no longer updates it. Look for a handler that
  overwrites something declared as a binding.
- **The `_tick` dependency.** Time labels re-evaluate each minute only because their functions read
  `root._tick` (`package/contents/ui/main.qml:113`, `package/contents/ui/main.qml:121`). A new
  time-dependent label without that read freezes at its first value; the IDE flags the bare read as
  "Expression statement is not assignment or call" — that warning is the mechanism, not a bug.
- **The fetch lifecycle.** `_fetching` is set in `doFetch` and cleared only in `onNewData`. A new
  early `return` in `onNewData` before `root._fetching = false`, or a source that never produces
  stdout, leaves the widget polling nothing forever. `disconnectSource` must stay on every path.
- **Error and empty states.** Every ring has an `errMode`, the error strip maps known codes to
  messages and shows the rest verbatim. A new state (new API field, new error code) needs a look in
  all three: tooltip, rings, error strip — and in the compact representation, which shows only the
  session percentage.
- **Plasma 6 API.** `PlasmoidItem`, `plasmoid.configuration`, `org.kde.plasma.plasma5support` for the
  DataSource, `org.kde.kirigami` for theme and units. Plasma 5 idioms (`PlasmaCore.Theme`,
  `units.gridUnit`, an `Item` instead of `PlasmoidItem` as the root) fail to load under Plasma 6 — the
  IDE may not say so, only `plasmoidviewer` will.
- **Theme.** Colors through `ThemeAdapter` or `Kirigami.Theme`; check the change in both Follow System
  Theme and Custom Colors, and in a light and a dark Plasma theme. A color that is fine on dark is
  often invisible on light.
- **Sizes.** `Layout.minimumWidth/Height` on the root decide how the widget fits a desktop; on a panel
  the compact representation is used. A layout change is worth opening in `plasmoidviewer` at the
  minimum size, not only the preferred one.
- **IDE noise is not a finding.** "Unresolved function i18n()", `connectSource`, `disconnectSource`,
  `Qt.resolvedUrl` — Plasma globals the IDE doesn't model.

## `fetch_usage.py`

- **Stdlib only, system Python.** It runs as `python3 '<path>'` under the user's interpreter. Syntax
  that needs a newer Python than the distros Plasma 6 ships on (`Path | None` already needs 3.10) is a
  compatibility question worth naming.
- **One JSON object on stdout, always.** `main.qml` parses stdout as a whole; a stray `print`, a
  warning written to stdout instead of stderr, or a traceback on an unhandled path turns into
  "parse error" in the widget. Every new path ends in exactly one `print(json.dumps(...))`.
- **Error strings are an API.** The widget switches on them and shows unknown ones verbatim — so a new
  error string is user-visible text that is not translated, and must not carry credentials or a raw
  event from `claude`.
- **The mock is development-only.** `MOCK_RESPONSE` is set only when a `.git` directory is above the
  script. A change that widens that condition, or reads the mock from somewhere an installed widget
  can reach, ships fake data to users.
- **No credentials.** The script reads no token and calls no API; Claude Code does both. A branch that
  brings either back reverses a decision documented in `AGENTS.md`.
- **Success proves nothing.** `claude -p /usage` exits with 0 and `is_error: false` when logged out or
  offline. The error code comes from what is missing in the report, so a new check belongs in
  `parse_stream`, with a test for the shape it covers.

## `timeUtils.js`

- **Two engines.** The same file runs in Qt's JS engine (the widget, `tests/qml/`) and in Node
  (`tests/js/`). `toLocaleDateString(locale, "MMM d")` is Qt's signature; Node ignores the format and
  the Jest tests accept either shape. Locale- and format-dependent behaviour is proven only by the QML
  test — and that one runs only where the Qt6 runner exists.
- **`now` as a parameter.** `formatTimeLeft(iso, now)` takes the current time so tests can pin it;
  `formatResetTime` reads `new Date()` itself. A new function that reads the clock internally is
  harder to test than it needs to be.
- **Text is not translated.** `"now"`, `"min"`, `"d"`, `"h"` are literals in a pragma library, outside
  `i18n`. A branch adding words here is adding untranslatable text.

## Settings (`package/contents/config/`, config pages)

- **The triangle.** `<entry>` in `main.xml`, `cfg_<key>` on the page, `plasmoid.configuration.<key>`
  in the UI. `self-code-review` checks they move together; the judgment left here is whether the
  default is right for existing users who never opened the settings.
- **Renames are migrations.** There is no migration hook — a renamed key or enum value is a setting
  every upgraded user loses. Prefer keeping the old name, or reading both.
- **Pages.** `configGeneral.qml` builds each ring's section from `RingConfigSection.qml`; a new ring
  setting that bypasses the shared component is a second way to do the same thing.

## Packaging and release

- **`install.sh`** removes the old install, clears this widget's QML cache entries by hashed path and
  restarts `plasmashell`. A change there runs on the user's desktop session — check it still bails out
  cleanly when `kpackagetool6` is missing and doesn't widen the cache cleanup beyond this widget.
- **Version.** `Version` in `package/metadata.json`, the CHANGELOG heading, and the `.plasmoid` file
  name in `build/` should agree for a release. The archive itself is gitignored, so nothing in the
  diff proves it was rebuilt.
- **CHANGELOG** is user-facing: written for someone deciding whether to upgrade, not a commit log.

## Tests

- **The test asserts something.** A Python test that patches `print` and never checks its argument,
  or a Jest test whose regex accepts any output (`/Apr/.test(result) || result.includes('4/20')` is
  already permissive), passes while the behaviour is wrong. Name those false greens.
- **Patching the right name.** `@patch('fetch_usage.CLI_FALLBACKS', …)` patches the module constant;
  patching `pathlib.Path.home` after import does nothing, because the constant was computed at import
  time.
- **The mock file in tests.** `TestMain` patches `MOCK_RESPONSE` to `None` at class level; a new test
  class calling `main()` without it reads `dev/mock/response.json` from the checkout and tests the mock
  instead of the code.

## CI (`.github/workflows/tests.yml`)

- **Order hides results.** Python → Jest → Qt6 QML, one job, sequential. A red step skips the ones
  after it; "CI failed" never means "everything after failed too".
- **Pinned environment.** The QML step depends on Ubuntu package names and on
  `/usr/lib/qt6/bin/qmltestrunner`; a runner image change breaks it with no code change. A branch that
  touches only the workflow deserves a look at its own CI run, not at the diff.

## Agent-facing infrastructure (`AGENTS.md`, `.agents/`, `.claude/`, hooks, permissions)

- **One home for skills.** Skills live in `.agents/skills/<name>/`; `.claude/skills` is a symlink to
  `../.agents/skills`. A path inside a skill is written `.agents/skills/…`. A skill that references
  Vitest, Go tooling, Linear stages or `origin/master` came from another repository and describes
  conventions this one doesn't have.
- **Name collisions.** A skill named like a Claude Code built-in (`code-review`) competes with it —
  which is why the mechanical skill here is `self-code-review`.
- **Blast radius.** A hook in `.claude/settings.json` runs for every matching tool call in the repo.
  Does it bail out early when there is nothing to do?
- **Allow-list precision.** A prefix pattern matches everything after it: `Bash(git branch*)` permits
  `git branch -D`, `Bash(find . *)` permits `-delete` and `-exec`. Narrow the verb, not the tool. The
  IDE MCP's `execute_terminal_command` is deliberately not allowed: it would bypass every `Bash(…)`
  rule. The live token in `~/.claude/.credentials.json` is behind a deny rule — a change that
  removes it, or allows `cat *`, lets an agent print the token without a prompt.
- **Artifacts.** If an agent is told to read a file, is the file's shape documented? "Read the
  coverage report" without saying what lives where produces confident nonsense.
- **Commands are runnable as written.** A skill that chains with `&&`, or prefixes an env var, while
  the allow-list lists the bare command, prompts every time.
