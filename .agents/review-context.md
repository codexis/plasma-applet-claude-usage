# Review context

What the shared skills `self-review` and `minimalism` (`~/.agents/skills/`) need to know about this
repository. The process is in the skills, the facts are here. What counts as a defect is in
`REVIEW.md`, the checks to run are in `AGENTS.md`, «Definition of done».

## Generated and copied files

`package-lock.json`.

## Checks for a review

- The QML suite needs the Qt6 runner: `command -v /usr/lib/qt6/bin/qmltestrunner`. Empty means «не
  измерялось»: don't substitute plain `qmltestrunner`, it may be the Qt5 one, and don't install packages.
- CI runs Python → Jest → QML in one job and stops at the first red step: the suites after it are
  *skipped*, not passed.
- There is no linter and no `qmllint` gate.
- UI behaviour is checked by hand with `plasmoidviewer -a ./package`; not opened means «не измерялось».
  Never run `install.sh` for a review: it changes the user's installed widget.

## Coverage

Nothing here measures it, so judge by reading the cases against the branches.
- Jest loads the `.js` files as text through `new Function` and never instruments them: `--coverage`
  reports `All files | 0`. That is unmeasured.
- Python needs the `coverage` package, which is not a dependency. Don't install it.
- No suite loads the `.qml` files of the widget.

## Copy of the tree

`node_modules` is linked, not copied; run this from the repository root:

```bash
cp -r package tests docs package.json <copy>/
```
```bash
ln -s "$PWD/node_modules" <copy>/node_modules
```
Then, from `<copy>`, each as its own call:
```bash
python3 -m unittest discover tests/python
```
```bash
npm test
```
Never `npm install` or `npm ci` in the copy: the link leads to the real `node_modules`.

## Areas

The UI (`package/contents/ui/`); fetch and formatting with their tests (`package/contents/code/`,
`tests/`); settings and packaging (`package/contents/config/`, `package/metadata.json`); tooling
(`install.sh`, `Makefile`, `.github/workflows/`); docs (`AGENTS.md`, `README.md`, `CHANGELOG.md`);
`.agents/` and `.claude/`.

## Guards

- `_fetching` in `doFetch` (`main.qml`): a second fetch while one is in flight is dropped, and only
  `onNewData` clears it.
- `applyError`: a transient code (`isTransient()` in `usage.js`) doubles the poll interval up to
  `kPollMax` and keeps the last values as `stale`; any other error clears them.
- `extra_usage` of `null` hides the third ring, `is_enabled === false` greys it.
- `errMode` on every `RingGauge`: what the user sees while there is no data.
- `MOCK_RESPONSE` in `fetch_usage.py`: set only under a `.git` checkout, never in an installed widget.
- `find_cli`: `PATH` first, then the fallbacks.

## Tests

The `tests` skill has the policy: which file gets which suite, and a case in both engines where Qt and
Node differ.

## Code

- The contract is the stdout of `fetch_usage.py` (shape in `docs/usage-report.json`, error codes in
  `AGENTS.md`) and the settings keys of `main.xml`.

## Not a cut

The bare read of `root._tick` (the dependency that refreshes time labels), `.pragma library`, a case in
both the Jest and the QML suite, `i18n(...)`, the flags of `CLI_ARGS`.

## Lenses

### QML (`package/contents/ui/`)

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

### `fetch_usage.py`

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

### `timeUtils.js`

- **Two engines.** The same file runs in Qt's JS engine (the widget, `tests/qml/`) and in Node
  (`tests/js/`). `toLocaleDateString(locale, "MMM d")` is Qt's signature; Node ignores the format and
  the Jest tests accept either shape. Locale- and format-dependent behaviour is proven only by the QML
  test — and that one runs only where the Qt6 runner exists.
- **`now` as a parameter.** `formatTimeLeft(iso, now)` takes the current time so tests can pin it;
  `formatResetTime` reads `new Date()` itself. A new function that reads the clock internally is
  harder to test than it needs to be.
- **Text is not translated.** `"now"`, `"min"`, `"d"`, `"h"` are literals in a pragma library, outside
  `i18n`. A branch adding words here is adding untranslatable text.

### Settings (`package/contents/config/`, config pages)

- **The triangle.** `<entry>` in `main.xml`, `cfg_<key>` on the page, `plasmoid.configuration.<key>`
  in the UI. `REVIEW.md` has the check that they move together; the judgment left here is whether the
  default is right for existing users who never opened the settings.
- **Renames are migrations.** There is no migration hook — a renamed key or enum value is a setting
  every upgraded user loses. Prefer keeping the old name, or reading both.
- **Pages.** `configGeneral.qml` builds each ring's section from `RingConfigSection.qml`; a new ring
  setting that bypasses the shared component is a second way to do the same thing.

### Packaging and release

- **`install.sh`** removes the old install, clears this widget's QML cache entries by hashed path and
  restarts `plasmashell`. A change there runs on the user's desktop session — check it still bails out
  cleanly when `kpackagetool6` is missing and doesn't widen the cache cleanup beyond this widget.
- **Version.** `Version` in `package/metadata.json`, the CHANGELOG heading, and the `.plasmoid` file
  name in `build/` should agree for a release. The archive itself is gitignored, so nothing in the
  diff proves it was rebuilt.
- **CHANGELOG** is user-facing: written for someone deciding whether to upgrade, not a commit log.

### Tests

- **The test asserts something.** A Python test that patches `print` and never checks its argument,
  or a Jest test whose regex accepts any output (`/Apr/.test(result) || result.includes('4/20')` is
  already permissive), passes while the behaviour is wrong. Name those false greens.
- **Patching the right name.** `@patch('fetch_usage.CLI_FALLBACKS', …)` patches the module constant;
  patching `pathlib.Path.home` after import does nothing, because the constant was computed at import
  time.
- **The mock file in tests.** `TestMain` patches `MOCK_RESPONSE` to `None` at class level; a new test
  class calling `main()` without it reads `dev/mock/response.json` from the checkout and tests the mock
  instead of the code.

### CI (`.github/workflows/tests.yml`)

- **Order hides results.** Python → Jest → Qt6 QML, one job, sequential. A red step skips the ones
  after it; "CI failed" never means "everything after failed too".
- **Pinned environment.** The QML step depends on Ubuntu package names and on
  `/usr/lib/qt6/bin/qmltestrunner`; a runner image change breaks it with no code change. A branch that
  touches only the workflow deserves a look at its own CI run, not at the diff.
