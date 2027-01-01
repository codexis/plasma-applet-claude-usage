# Claude AI Usage — KDE Plasma Widget

A KDE Plasma 6 plasmoid that displays your Claude AI usage as animated circular progress rings for the **session** (5-hour), **weekly** (7-day), and optional **extra usage** (monthly credits) windows.

![Session, weekly and extra usage rings in the system colors](images/Screenshot_01.png)

Two rings with custom colors and the ×2 badge:

![Session and weekly rings in blue with the ×2 badge](images/Screenshot_02.png)

- **Session ring** — usage % + remaining time or exact reset time
- **Weekly ring** — usage % + remaining time (e.g. `3d 5h`, `12h 30m`, `45 min`) or exact reset date
- **×2 badge** — shown next to the session and weekly percentages during the holiday 2026 offer (Dec 21 – Jan 3 PT, double session and weekly limits); the dates are built in, so it does not check whether your account is eligible
- **Extra usage ring** — monthly credits bucket: shows amount spent or remaining (e.g. `€8.77 / €17`); off by default, turn it on in the General settings; hidden when no extra plan, grayed out when disabled
- **Per-ring visibility** — each ring can be independently shown or hidden from the General settings
- **Dynamic colors** — green → yellow → orange → red based on utilization
- **Customizable Appearance** — **Follow System Theme** (default) or **Custom Colors** with per-threshold color pickers; text colors always follow the system theme
- **Automatic polling** — updates every **5 minutes**, less often while usage data is unavailable; until then the last values stay on screen with the time they were read

## Requirements

- KDE Plasma 6
- Python 3.10+
- `kpackagetool6`
- `plasma5support` QML module (`org.kde.plasma.plasma5support`)
- [Claude Code](https://code.claude.com/docs) (tested with 2.1.355), signed in with a Claude subscription

## Installation

From a release: download the `.plasmoid` file from [Releases](https://github.com/codexis/plasma-applet-claude-usage/releases), then:

```bash
kpackagetool6 --type Plasma/Applet --install plasma-claude-usage-<version>.plasmoid
```

To update, use `--upgrade` instead of `--install` and restart `plasmashell`.

From source:

```bash
git clone https://github.com/codexis/plasma-applet-claude-usage
cd plasma-applet-claude-usage
bash install.sh
```

`install.sh` installs the plasmoid and restarts `plasmashell` automatically so the updated widget is applied immediately — no need to remove and re-add it.

After installation, add the widget to your desktop or panel:

> Right-click desktop → **Add Widgets** → search **Claude AI Usage**

Or test in a window without touching the desktop:

```bash
plasmawindowed io.github.codexis.claudeusage
```

### Reinstalling / updating from source

```bash
bash install.sh
```

The old installation is removed and replaced cleanly on every run.

## Authentication

The widget has no login of its own. It runs Claude Code's built-in `/usage` command and shows the limits from its report, so it needs Claude Code signed in with a Claude subscription:

```bash
claude auth login
```

- The widget doesn't read, store or send your token: Claude Code does the sign-in and the request.
- `/usage` doesn't call a model, so polling doesn't use up your limits.
- An API key or a `claude setup-token` token is not enough: they have no access to subscription limits.

If the widget says that Claude Code is not found, check that `claude` is on the `PATH` of your desktop session or installed as `~/.local/bin/claude`.

## Uninstalling

```bash
kpackagetool6 --type Plasma/Applet --remove io.github.codexis.claudeusage
```

## License

MIT
