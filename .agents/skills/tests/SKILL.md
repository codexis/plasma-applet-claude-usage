---
name: tests
description: >
  Write and run tests for this plasmoid. Use when asked to add tests, write test coverage, fix
  failing tests ("допиши тесты", "почему падает unittest", "почему красный CI", "покрой тестами",
  "qmltestrunner не запускается"), or when a change to timeUtils.js or fetch_usage.py needs tests
  per AGENTS.md.
---

# Tests

Three suites, one per runtime, all in CI (`.github/workflows/tests.yml`):

| Suite | Runner | Tests | Covers |
| --- | --- | --- | --- |
| Python | `unittest` (stdlib) | `tests/python/test_fetch_usage.py` | `package/contents/code/fetch_usage.py` |
| JS | Jest (Node) | `tests/js/timeUtils.test.js`, `tests/js/usage.test.js` | `package/contents/code/timeUtils.js`, `package/contents/code/usage.js` |
| QML | Qt6 `qmltestrunner` | `tests/qml/tst_timeUtils.qml`, `tests/qml/tst_usage.qml` | both JS files again, in Qt's JS engine |

No suite loads `main.qml`, `RingGauge.qml`, the config pages or `ThemeAdapter.qml` — they import
Plasma modules that only exist inside a Plasma shell. Logic that needs a test belongs in
`timeUtils.js` (time formatting), `usage.js` (reading the usage report) — pure functions, both
engines — or `fetch_usage.py`, not in QML.

## Commands

| Command | What it does |
| --- | --- |
| `python3 -m unittest discover tests/python` | all Python tests |
| `python3 -m unittest discover tests/python -k timeout` | Python tests whose name matches |
| `npm test` | all Jest tests (`jest`, from `package.json`) |
| `npx jest -t formatResetTime` | Jest tests whose name matches |
| `/usr/lib/qt6/bin/qmltestrunner -input tests/qml` | all QML tests (`tst_*.qml`), Qt6 runner, as in CI |
| `make test` | all three, but `make test-js` runs `npm install` first and `make test-qml` calls bare `qmltestrunner` |

`unittest` and Jest exit non-zero on a failure, a wrong path or zero collected tests (`unittest`
prints `NO TESTS RAN` and exits 5; Jest prints `No tests found` and exits 1), so a non-zero exit is
never "green with warnings". Run each suite as its own call: CI runs them in sequence and a red
Python step skips the JS and QML steps (they show as *skipped*, not passed), so a red CI run says
nothing about the suites after the failure.

## The QML runner: Qt6 only

The test uses Qt6 imports (`import QtQuick`, no version). Through qtchooser, plain `qmltestrunner`
may resolve to the **Qt5** runner, which fails with `Library import requires a version` and exits 1
— a wrong tool, not a failing test. Check first:

```bash
command -v /usr/lib/qt6/bin/qmltestrunner
```

Empty → the QML suite can't run here. Say so in the report («не измерялось: нет Qt6 qmltestrunner»),
don't count the Qt5 failure as a result, and don't install packages. CI installs
`qt6-declarative-dev-tools` and the `qml6-module-*` packages and runs headless under `xvfb-run`
(`.github/workflows/tests.yml:44`); locally, with a display, the runner works without `xvfb-run`.

## Python (`tests/python/test_fetch_usage.py`)

The test adds `package/contents/code` to `sys.path` and imports `fetch_usage` as a module. Module
constants are computed at import time, so patch the constant, not what it was computed from:

```python
@patch('shutil.which', return_value=None)
def test_fallback_when_not_on_path(self, _):
    with patch('fetch_usage.CLI_FALLBACKS', [Path("/nonexistent/claude")]):
        self.assertIsNone(fetch_usage.find_cli())
```

**Always patch `MOCK_RESPONSE` when calling `main()`.** In a checkout, `fetch_usage.py` finds `.git`
above itself and serves `dev/mock/response.json` instead of running `claude`. `TestMain` is decorated
`@patch('fetch_usage.MOCK_RESPONSE', None)` at class level; a new class that calls `main()` without
it tests the mock file, not the code.

**Pin the exact stdout.** `main()` prints one JSON object, and `main.qml` switches on its `error`
value — so the test asserts the exact string, not "something was printed":

```python
@patch('fetch_usage.find_cli', return_value=None)
@patch('builtins.print')
def test_main_no_cli(self, mock_print, _):
    fetch_usage.main()
    mock_print.assert_called_once_with(json.dumps({"error": "no_cli"}))
```

`parse_stream()` is tested on text built with `stream(...)`. `TestRunCli` starts a stand-in shell script
as a real process: arguments, environment, exit code and the timeout are checked there, not mocked.

## JS (`tests/js/*.test.js`)

`timeUtils.js` and `usage.js` are Qt `.pragma library` files, not CommonJS modules. The test reads it as text, strips
the pragma and evaluates it with `new Function`, exporting functions **by an explicit list**
(`tests/js/timeUtils.test.js:12`, `tests/js/usage.test.js:11`). A new public function must be added
to that list, or the test file fails with a `ReferenceError`.

Consequences of that loader:

- `npx jest --coverage` reports `All files | 0` — Jest never instruments the evaluated text. Coverage
  of `timeUtils.js` is not measurable this way; judge it by reading the cases against the branches.
- Time is pinned with `jest.useFakeTimers()` + `jest.setSystemTime(...)`; functions that take `now`
  can also get it as an argument.

**Node is not Qt.** `toLocaleDateString(locale, "MMM d")` and `toLocaleTimeString(locale, "hh:mm")`
are Qt signatures: Qt reads the second argument as a format, Node reads it as options and ignores
it. That is why the existing Jest cases for `formatResetDate`/`formatResetTime` accept either `Apr`
or `4/20`. Don't tighten those in Jest — pin the exact format in the QML test.

## QML (`tests/qml/tst_*.qml`)

One `TestCase` per JS file, importing it the same way `main.qml` does.
CI runs the whole directory, so a new `tst_*.qml` is picked up without touching the workflow. Test functions are named
`test_*` and use `compare(actual, expected)`. Time is pinned through `fixedNow` (current time rounded
down to the minute) passed as the `now` argument — the QML engine has no fake timers, so a function
that reads `new Date()` itself can only be tested relative to the real clock.

This is the suite that proves Qt-specific behaviour: locale formatting, `Qt.locale()` objects passed
as `locale`, anything that differs between engines.

## After changing code

- `timeUtils.js` changed → a case in **both** `tests/js/timeUtils.test.js` and
  `tests/qml/tst_timeUtils.qml`, plus the export list in the Jest wrapper for a new function.
- `usage.js` changed → a case in `tests/js/usage.test.js`, and in `tests/qml/tst_usage.qml` for
  anything that could differ in Qt's engine. Compare fractions with `toBeCloseTo` / `fuzzyCompare`:
  `81.1 / 100` is not exactly `0.811`.
- `fetch_usage.py` changed → a `TestMain` case per new output, asserting the exact JSON; a new error
  string also needs its message in the error switch in `package/contents/ui/main.qml`.
- QML changed → no automated test; check by hand (below) and say so in the report.

## What isn't tested, and how to say so

- **The widget itself** (`main.qml`, rings, config pages, theme). Check by hand:
  `plasmoidviewer -a ./package` runs it from the checkout without installing. From the checkout the
  script serves `dev/mock/response.json`, so editing the mock reaches states the real report rarely
  gives (`{"error": "unavailable"}`, `"extra_usage": null`, `is_enabled: false`); restore it afterwards.
  Look at both a light and a dark Plasma theme and at Custom Colors. **Don't run `install.sh` to
  test** — it reinstalls the widget and restarts the user's `plasmashell`; that is the user's call.
- **The real `claude`.** Tests never run it; the report's shape is in `docs/usage-report.json`, and
  `dev/mock/response.json` holds what the script prints (`rate_limits` or an `error`). Whether the
  installed Claude Code still returns those fields is not something a test here can know.

In a report, name these as not verified rather than implying the suites cover them.

## Mutation check

To prove a test guards something: break the code it claims to cover (for example change `"no_report"`
to `"none"` in `fetch_usage.py`, or `" min"` to `"m"` in `timeUtils.js`), run the suite, confirm the
expected tests fail. Do it in a copy of the tree (`.agents/review-context.md`, «Copy of the tree»), never in
the working tree. A test that stays green when its subject is broken asserts nothing.

## Pitfalls

- A test written against a commented-out branch fails for the right reason: if code is disabled on
  purpose, the test either goes with it or is updated in the same change — leaving it red hides every
  later failure in CI behind the first step.
- `tests/__pycache__/` and `tests/python/__pycache__/` appear after a run; `__pycache__/` is in
  `.gitignore`.
- Jest prints `Warning: --localstorage-file was provided without a valid path` under newer Node — a
  Node warning, not a test problem.
