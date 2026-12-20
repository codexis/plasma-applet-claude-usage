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
      fetch_usage.py       — Python 3 script; fetches usage from Anthropic API, prints JSON to stdout
      timeUtils.js         — shared JS helpers: time formatting
      usage.js             — parseUsage(): turns fetch_usage.py output into the values the rings show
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
tests/
  js/                      — Jest unit tests for JS business logic (timeUtils.js, usage.js)
  python/                  — unittest tests for fetch_usage.py
  qml/                     — QtTest/qmltestrunner tests for QML/JS components
```

### Data flow

1. `main.qml` spawns `fetch_usage.py` via `PlasmaCore.DataSource` (engine: `"executable"`).
2. The Python script calls `https://api.anthropic.com/api/oauth/usage`. Token lookup order: `~/.claude/.credentials.json` `claudeAiOauth.accessToken` field (Claude Code, read directly, no refresh) → `~/.config/claude-usage-widget/config.json` `oauth_token` field (manual).
3. On success it prints the API response unchanged. `main.qml` passes the parsed object to `parseUsage()` in `code/usage.js`, which reads only `five_hour`, `seven_day` and `extra_usage` and ignores the rest; an `{"error": …}` object comes back as `{ error }`. Response captured 2026-12-20, on an account with extra usage credits turned off:

```json
{
    "five_hour": {
        "utilization": 47.0, "utilization_precise": 46.5,
        "resets_at": "2026-12-20T14:10:00+00:00",
        "limit_dollars": null, "used_dollars": null, "remaining_dollars": null,
        "locked_reason": null
    },
    "seven_day": {
        "utilization": 82.0, "utilization_precise": 81.1,
        "resets_at": "2026-12-24T22:00:00+00:00",
        "limit_dollars": null, "used_dollars": null, "remaining_dollars": null,
        "locked_reason": null
    },
    "seven_day_oauth_apps": null,
    "seven_day_opus": null,
    "seven_day_sonnet": null,
    "seven_day_cowork": null,
    "seven_day_omelette": null,
    "extra_usage": {
        "is_enabled": false,
        "monthly_limit": null, "used_credits": null, "utilization": null,
        "currency": null, "decimal_places": null,
        "disabled_reason": null, "user_disabled": true,
        "spend_limit_reached": false, "credits_can_pay": "no", "credits_ever_enabled": true,
        "daily": null, "weekly": null
    },
    "limits": [
        { "kind": "session", "group": "session", "percent": 47, "percent_precise": 46.5,
          "severity": "normal", "resets_at": "2026-12-20T14:10:00+00:00", "scope": null, "is_active": false },
        { "kind": "weekly_all", "group": "weekly", "percent": 82, "percent_precise": 81.1,
          "severity": "warning", "resets_at": "2026-12-24T22:00:00+00:00", "scope": null, "is_active": true }
    ],
    "meter": { "show_from": 70.0, "warning": 75.0, "critical": 90.0 },
    "spend": {
        "used": { "amount_minor": 0, "currency": "USD", "exponent": 2 },
        "limit": null, "percent": 0, "severity": "normal",
        "enabled": false, "disabled_reason": null,
        "cap": null, "balance": null, "auto_reload": null,
        "disclaimer": "Usage credits cover you when you hit your plan limits. [Learn more](https://support.claude.com/articles/12429409)",
        "can_purchase_credits": false, "can_toggle": false,
        "spent": null, "newest_in_app_pack": null
    },
    "member_dashboard_available": false,
    "usage_credits_settings_path": null,
    "seven_day_breakdown": {
        "as_of": "2026-12-20T10:16:18.165444+00:00",
        "window_started_at": "2026-12-17T22:00:00+00:00",
        "rows": [
            { "key": "claude_code", "display_name": "Claude Code", "percent": 95, "percent_of_limit": 78 },
            { "key": "chat",        "display_name": "Chats",       "percent": 5,  "percent_of_limit": 4 },
            { "key": "cowork",      "display_name": "Cowork",      "percent": 0,  "percent_of_limit": 0 },
            { "key": "other",       "display_name": "Other",       "percent": 0,  "percent_of_limit": 0 }
        ]
    },
    "weekly_scoped_shares": null
}
```

   Left out above: 23 more top-level keys, all `null` in that response — `tangelo`, `iguana_necktie`, `omelette_promotional`, `nimbus_quill`, `cinder_cove`, `copper_kite`, `brass_thimble`, `harbor_lantern`, `maple_sundial`, `wattle_ember`, `promo_credits`, `amber_ladder`, `granite_teacup`, `amber_cistern`, `amber_cistern_offer`, `juniper_tide`, `cedar_ember`, `starry_waterfall`, `amber_gauge`, `pace`, `indicator`, `message_limit`, `usage_scopes`.

   Present but not used by the widget: `limits` (the same windows as one list, with a server-side `severity`), `meter` (server-side color thresholds; the widget hardcodes the same 70/75/90 in `usageColorThresholds`), `spend` (credits with an explicit `exponent`) and `seven_day_breakdown` (weekly usage per product).
4. `main.qml` holds all state (`usage5h`, `usage7d`, `percent5h`, `percent7d`, `reset5h`, `reset7d`, `usageExtra`, `extraLimit`, `extraUsed`, `extraCurrency`, `extraPresent`, `extraEnabled`) and passes computed props down to `RingGauge` instances.
   - Session and weekly: the arc and its color follow `utilization_precise` (`usage5h`/`usage7d`, 0–1); the number in the ring, the tooltip and the panel shows `utilization` (`percent5h`/`percent7d`), the integer claude.ai shows. The API seems to round `utilization` up (`81.1` → `82`). Either field stands in for the other when it is missing or `null`.
   - `extra_usage` is a monthly credits bucket: `monthly_limit` and `used_credits` are in centi-currency (÷100 to get real amount, e.g. `1700` → €17.00). The widget always divides by 100 and ignores `extra_usage.decimal_places`. Ring is hidden when `extra_usage === null`; shown gray when `is_enabled === false`. With credits off, the amounts, `utilization` and `currency` are all `null`; the code falls back to `0` and an empty currency, so an enabled extra ring reads `0.00 / 0` with no currency symbol.
5. A `pollTimer` re-fetches every 5 minutes (doubles on HTTP 429, capped at 30 min). A second 1-minute timer increments `_tick` to force reactive re-evaluation of time-remaining labels without a full fetch.

### Configuration

- Settings are declared in `config/main.xml` and read in QML as `Plasmoid.configuration.<key>`.
- `configGeneral.qml` exposes properties named `cfg_<key>` — Plasma syncs these automatically to/from the config store.
- `showRing5h` / `showRing7d` / `showRingExtra` (Bool) — per-ring visibility toggles; extra ring defaults to `false`.
- `session5hResetMode` (`"timeLeft"` | `"exactTime"`) — label below the session ring.
- `session1wResetMode` (`"timeLeft"` | `"exactDate"`) — label below the weekly ring.
- `extraUsageDisplay` (`"spent"` | `"remaining"`) — label format for the extra usage ring.
- `colorTheme` (`"plasma"` default | `"original"`) selects Follow System Theme vs Custom Colors.
- `customGreen/Yellow/Orange/Red` — user-configurable arc colors for the Custom Colors theme (Low / Medium / High / Critical thresholds).
- `ThemeAdapter.qml` exposes an `isCustom` boolean; text/subText/error/separator always come from `Kirigami.Theme` regardless of mode — only arc colors (`green/yellow/orange/red`) and backgrounds (`bg/ring`) switch.

### RingGauge

Drawn on a `Canvas` element. Key geometry properties: `startAngle` (–220°, top-left), `sweepTotal` (260°), `strokeW` (8 px). The filled arc length is `sweepTotal * animValue`. Value changes animate via `Behavior on animValue`.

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
