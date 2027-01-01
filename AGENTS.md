# AGENTS.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Install / reinstall

```bash
bash install.sh
```

Removes the old installation, installs via `kpackagetool6`, and restarts `plasmashell` automatically.

Test without touching the desktop:

```bash
plasmawindowed io.github.codexis.claudeusage
```

Uninstall:

```bash
kpackagetool6 --type Plasma/Applet --remove io.github.codexis.claudeusage
```

## Architecture

This is a **KDE Plasma 6 plasmoid** (package ID `io.github.codexis.claudeusage`). The package layout follows the KDE Plasma standard:

```

package/
  contents/
    code/
      fetch_usage.py       — Python 3 script; runs `claude -p /usage`, prints the limits from its report as JSON to stdout
      timeUtils.js         — shared JS helpers: time formatting
      usage.js             — parseUsage(): turns fetch_usage.py output into the values the rings show; isDoubleUsage(): dates of the ×2 badge
    config/
      main.xml             — typed settings schema (KConfig XT)
      config.qml           — declares config pages (General, Appearance)
    ui/
      main.qml             — root PlasmoidItem; all state and timers; hands the parsed JSON to usage.js
      RingGauge.qml        — reusable Canvas-based animated ring component
      RingConfigSection.qml — reusable settings section: show/hide toggle + display-format radio buttons for one ring
      ThemeAdapter.qml     — resolves colors for Custom Colors vs Follow System Theme; text/subText/error always system, arc colors from plasmoid.configuration in custom mode
      configGeneral.qml    — settings dialog: General tab; per-ring show/hide + display format (reset mode for session/weekly, spent vs remaining for extra)
      configAppearance.qml — settings dialog: Appearance tab (theme selector + color pickers for Custom mode)
  metadata.json            — package identity, ID, version, author
docs/
  usage-report.json        — captured `usage_report` of `/usage`, the reference for its shape
tests/
  js/                      — Jest unit tests for JS business logic (timeUtils.js, usage.js)
  python/                  — unittest tests for fetch_usage.py
  qml/                     — QtTest/qmltestrunner tests for QML/JS components
```

### Data flow

1. `main.qml` spawns `fetch_usage.py` via `PlasmaCore.DataSource` (engine: `"executable"`).
2. The Python script runs Claude Code: `claude -p "/usage" --output-format stream-json --verbose --no-session-persistence --strict-mcp-config --setting-sources= --tools=`. It never reads credentials and never calls the API itself, not even as a fallback.
   - The prompt is exactly `/usage`: it runs locally, without a model. Any other text would be sent to one.
   - `--setting-sources=`, `--strict-mcp-config` and `--tools=` keep the user's hooks and MCP servers out of every poll. `--bare` can't replace them: it ignores the claude.ai login.
   - `ANTHROPIC_API_KEY` and `ANTHROPIC_AUTH_TOKEN` are dropped for the child process: they override the subscription login.
   - In a checkout, `dev/mock/response.json` (gitignored) is printed instead when it is valid JSON, also under `plasmoidviewer -a ./package`. It has the shape of `rate_limits`, or `{"error": code}`.
   - `claude` is looked up on `PATH`, then in `~/.local/bin` and `~/.claude/local`. A run is killed after 30 s together with its children.
3. On success it prints `usage_report.rate_limits` unchanged. `main.qml` passes the parsed object to `parseUsage()` in `code/usage.js`, which picks the rows of `limits` by `kind` (`session`, `weekly_all`; others, such as `weekly_scoped`, are ignored) and reads `extra_usage`. A missing row gives `null`, not 0%. The schema is documented as experimental: https://code.claude.com/docs/en/agent-sdk/typescript#sdkusagereport. A captured report is in `docs/usage-report.json` (2026-12-22, Claude Code 2.1.355, extra usage credits off).

   On failure it prints `{"error": code}`. Claude Code exits with 0 and reports success even without data, so the code comes from what the report lacks:
   - `no_cli` — `claude` not found.
   - `no_report` — no `usage_report` field: not logged in, an API-key session, or a Claude Code version without it.
   - `unavailable` — `rate_limits` or `limits` is `null`: no network, rate limited, a token without the `user:profile` scope. The report doesn't tell which.
   - `timeout`, `cli_error` — the process hung, failed or printed no successful `result`.

   Claude Code may answer from its own cache for a few minutes when it can't reach the server, and the report doesn't mark that.
4. `main.qml` holds all state (`usage5h`, `usage7d`, `percent5h`, `percent7d`, `reset5h`, `reset7d`, `usageExtra`, `extraLimit`, `extraUsed`, `extraCurrency`, `extraPresent`, `extraEnabled`, `present5h`, `present7d`, `stale`, `updatedAt`) and passes computed props down to `RingGauge` instances.
   - Session and weekly: the arc and its color follow `percent` (`usage5h`/`usage7d`, 0–1); the number shows the same value rounded (`percent5h`/`percent7d`).
   - `extra_usage` is a monthly credits bucket: `monthly_limit` and `used_credits` are in centi-currency (÷100 to get real amount, e.g. `1700` → €17.00). The widget always divides by 100. Ring is hidden when `extra_usage === null`; shown gray when `is_enabled === false`. With credits off, the amounts, `utilization` and `currency` are all `null`; the code falls back to `0` and an empty currency, so an enabled extra ring reads `0.00 / 0` with no currency symbol.
5. A `pollTimer` re-fetches every 5 minutes. Transient errors (`isTransient()` in `usage.js`: `unavailable`, `timeout`, `cli_error`) double the interval, capped at 30 min, and keep the last values on screen, marked `stale` with the time in `updatedAt`; a stale window that has reset since then shows a dash (`valid5h`/`valid7d`). Other errors clear the values. A second 1-minute timer increments `_tick` to force reactive re-evaluation of time-remaining labels without a full fetch.

### ×2 badge

`/usage` doesn't report promotions, so the holiday 2026 offer is hardcoded in `usage.js` (`DOUBLE_USAGE_FROM` / `DOUBLE_USAGE_UNTIL`). `main.qml` passes it to the session and weekly `RingGauge` (`badge`, drawn at the top right of the number, always blue: it follows neither the system theme nor the custom colors) while `isDoubleUsage()` is true and usage data is loaded. Eligibility isn't checked, and there is no setting for it. The percentages are shown as reported.

### Configuration

- Settings are declared in `config/main.xml` and read in QML as `Plasmoid.configuration.<key>`.
- `configGeneral.qml` exposes properties named `cfg_<key>` — Plasma syncs these automatically to/from the config store.
- `showRing5h` / `showRing7d` / `showRingExtra` (Bool) — per-ring visibility toggles; extra ring defaults to `false`.
- `session5hResetMode` (`"timeLeft"` | `"exactTime"`) — label below the session ring.
- `session1wResetMode` (`"timeLeft"` | `"exactDate"`) — label below the weekly ring.
- `extraUsageDisplay` (`"spent"` | `"remaining"`) — label format for the extra usage ring.
- `colorTheme` (`"plasma"` default | `"original"`) selects Follow System Theme vs Custom Colors.
- `customGreen/Yellow/Orange/Red` — user-configurable arc colors for the Custom Colors theme (Low / Medium / High / Critical thresholds).
- `ThemeAdapter.qml` exposes an `isCustom` boolean; text/subText/error/separator and backgrounds (`bg/ring`) always come from `Kirigami.Theme` regardless of mode — only arc colors (`green/yellow/orange/red`) switch. Yellow is `#f8da19` in the system mode too.

### RingGauge

Drawn on a `Canvas` element. Key geometry properties: `startAngle` (–220°, bottom left; the gap is at the bottom), `sweepTotal` (260°), `strokeW` (8 px), `ringPadding` (12 px, room for the glow of the arc: less clips it). The ring and the text in it are `ringShift` below the centre of the canvas, because the gap leaves room there. The filled arc length is `sweepTotal * animValue`. Value changes animate via `Behavior on animValue`.

The number in the centre is `percent`, set separately from `value`, and counts up through `animPercent` with the same animation. `centerOverride` replaces it (the extra ring shows an amount instead).

The `resetIn` string property is the only text the gauge displays below the percentage — formatting is entirely the caller's responsibility (`main.qml` switches between `formatTimeLeft` / `formatResetTime` / `formatResetDate`).

### Time formatting (`timeUtils.js`)

All time-remaining labels use `formatTimeLeft(iso, now)`. `formatTimeLeftWeekly` is an alias that delegates to the same function. Output format:
- `> 1 day` → `Xd Yh` (e.g. `2d 3h`)
- `< 1 day, > 1 hour` → `Xh Ym` (e.g. `1h 20m`)
- `< 1 hour` → `X min` (e.g. `45 min`)
- expired / null → `now` / `–`

## Testing

The project has three test suites that run automatically in CI (GitHub Actions on every push/PR to `main`).

### JavaScript (Jest)

```bash
npm install
npm test
```

### Python (unittest)

```bash
python3 -m unittest discover tests/python
```

### QML (QtTest / qmltestrunner)

```bash
/usr/lib/qt6/bin/qmltestrunner -input tests/qml
```

Requires `qt6-declarative-dev` (or equivalent) with `qmltestrunner` available.

## Release

1. One commit `Release v<version>`: the version in `package/metadata.json` (Plasma shows it), `package.json` and `package-lock.json`, and a dated section in `CHANGELOG.md`.
2. The user pushes it, waits for CI, then tags it `v<version>` and pushes that tag by name, never with `--tags`.
3. The package is built from the tag, so that only tracked files get in:

   ```bash
   git archive --format=zip -o build/plasma-claude-usage-<version>.plasmoid v<version>:package
   ```

4. It is attached to a GitHub release; alphas and betas are marked as pre-release.

## Definition of done

Read by the `do` skill (`~/.claude/skills/do`): what a task in this repo needs on top of the rules above.

**Checks** — all green before the commit, each as its own call:

```bash
python3 -m unittest discover tests/python
npm test
/usr/lib/qt6/bin/qmltestrunner -input tests/qml
```

No Qt6 `qmltestrunner` on the machine: the summary says that the QML suite did not run. A change of the UI
is checked with `plasmoidviewer -a ./package`; not checked — the summary says so. Never run `install.sh`
as a check: it changes the user's installed widget.

**Skills:** `tests` for tests.

**Self-check:** before the commit, go over your own diff with the checklist of the `minimalism` skill
(«What to look for» in `~/.agents/skills/minimalism/SKILL.md`, the details of this repo in
`.agents/review-context.md`) without waiting for the user to run it. A fix after an audit or a review goes
through it too. The result is one line of the report. What counts as a defect is in `REVIEW.md`.

**Steps of this repo:**
- A user-visible change gets a line in `CHANGELOG.md`.
- A setting changes in three places at once: `main.xml`, `cfg_<key>` on the config page, the
  `plasmoid.configuration.<key>` reads.
