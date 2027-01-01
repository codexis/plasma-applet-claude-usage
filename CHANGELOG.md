# Changelog

## [Unreleased]
### Changed
- **×2 badge** — always blue, whatever colors the rings have

---

## [1.0.0-beta.1] - 2027-01-01
First beta.

### Fixed
- **Version** — Plasma now shows the actual version of the widget; every alpha was shown as 1.0.0
- **Rings** — the gap is at the bottom and the arc fills from the bottom left; it was turned to the right
- **Glow of the arc** — no longer cut off at the edges of the ring
- **Ring names** — "Session", "Weekly" and "Extra" are readable now; they were almost transparent

---

## [1.0.0-alpha.6] - 2026-12-22
### Added
- **×2 badge** — during the holiday 2026 offer (Dec 21 – Jan 3 PT) the session and weekly rings show ×2 next to the percentage, with the end of the offer in its tooltip. Claude Code doesn't report the offer, so the dates are built in and eligibility isn't checked

### Changed
- **Usage now comes from Claude Code** — the widget runs Claude Code's built-in `/usage` command instead of calling the Anthropic API with your token. It no longer reads `~/.claude/.credentials.json`. Claude Code must be installed and signed in with a Claude subscription
- **When an update fails** — the last values stay on screen with the time they were read, instead of dashes; a window that has reset since then shows a dash
- **Back-off** — polling slows down (up to 30 min) on any temporary failure, not only on rate limits: Claude Code doesn't say which one it was
- **Session and weekly rings** — the arc and its color follow the same percentage as the number again: Claude Code's report has no `utilization_precise`
- **Missing window** — a window absent from the report shows a dash instead of 0%

### Removed
- **Manual token** — `~/.config/claude-usage-widget/config.json` is no longer read; you can delete it
- **Limit resets** — Claude Code's report doesn't include them

---

## [1.0.0-alpha.5] - 2026-12-22
### Added
- **Limit resets** — when the account has a usage limit reset available, the widget and its tooltip show how many are left and until when the first one can be used. To get this from the API, the widget now identifies itself as Claude Code in its `User-Agent`

### Changed
- **Session and weekly rings** — the arc and its color now follow the API's `utilization_precise`; the number in the ring, the tooltip and the panel still shows `utilization`, the same integer claude.ai shows. Previously the arc used the integer too, and since the API rounds it up (81.1% → 82%), colors switched up to 1% early
- **Color thresholds** — yellow now starts at 70% instead of 50%, matching the thresholds the API reports in `meter` (70 / 75 / 90)

### Fixed
- **Token from `config.json`** — the manual-token fallback (`~/.config/claude-usage-widget/config.json`) works again; it had been disabled by mistake

### Development
- Response parsing moved from `main.qml` to `code/usage.js`, covered by Jest and QtTest
- CI and `make` run every `tst_*.qml` in `tests/qml`
- Added agent skills (`.agents/skills`) and shared Claude Code settings; `CLAUDE.md` renamed to `AGENTS.md`

---

## [1.0.0-alpha.4] - 2026-09-10
### Removed
- **Claude Design ring** — the `seven_day_omelette` window is no longer returned by the Anthropic usage API; the ring, its visibility toggle and its reset-display setting have been removed

---

## [1.0.0-alpha.3] - 2026-05-18
### Added
- **Claude Design ring** — fourth ring tracking the `seven_day_omelette` weekly usage window; independently toggleable from Settings → General with the same remaining-time / exact-date display options as the weekly ring; defaults to hidden

### Changed
- **Time remaining format** — unified across all rings: `Xd Yh` (days + hours), `Xh Ym` (hours + minutes), or `X min` (minutes only). Previously the weekly/omelette rings showed days without hours (e.g. `3d`), and minutes used a shorter `Xm` suffix.

---

## [1.0.0-alpha.2] - 2026-04-23
### Added
- **Extra usage ring** — third ring tracking spending against a user-defined monthly budget for Claude usage beyond the subscription plan; automatically hidden when extra usage is not configured, grayed out when disabled
  - Display format is configurable: **Amount spent** (e.g. `€8.77 / €17.00`) or **Amount remaining** (e.g. `€8.23 / €17.00`)
- **Per-ring visibility** — each ring (session, weekly, extra) can be independently toggled in Settings → General; settings page redesigned with a reusable section component: each ring has its own show/hide toggle and display-format selector

### Fixed
- Adapted to the updated Anthropic API utilization response format
- Corrected extra usage amount calculation (centi-currency division)

---

## [1.0.0-alpha.1] - 2026-04-18
### Added
- Two animated ring gauges showing Claude AI usage: 5-hour session and 7-day weekly window
- Percentage label inside each ring, color-coded green → yellow → orange → red as usage climbs
- Countdown label below each ring: remaining time or exact reset time/date (configurable)
- Auto-refresh every 5 minutes; backs off to 30 min on HTTP 429
- Settings → General: choose a time-remaining or exact-time display for each ring
- Settings → Appearance: **Follow System Theme** (default, follows KDE Plasma Light/Dark theme) or **Custom Colors** mode with per-threshold color pickers (Low / Medium / High / Critical)
- Reads auth token automatically from `~/.claude/.credentials.json` (Claude Code install)
