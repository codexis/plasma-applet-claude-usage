# Review rules

What to check in a diff of this repository beyond general correctness. The built-in `/code-review`
loads this file by itself, from the default branch on `origin`; the `self-review` skill reads it from
the working tree. The rules of `AGENTS.md` apply too: a violation is a finding that quotes the rule.

There is no deploy and no rollback: "production" is every desktop that installs the next release. Code
is named by symbol, not by line number, so that the references do not go stale.

## Important

**Credentials and processes.**
- Code that reads `~/.claude/.credentials.json` or another credential store, or calls the Anthropic API
  itself, also as a fallback.
- The prompt changed from exactly `/usage`: other text goes to a model and spends the user's limits.
- `--setting-sources=`, `--strict-mcp-config` or `--tools=` dropped from `CLI_ARGS`: the user's hooks and
  MCP servers would start on every poll. `--bare` added: it ignores the claude.ai login.
- Raw events, stderr or environment values of `claude` in a log or in an `{"error": ...}` value: `main.qml`
  shows unknown codes verbatim.
- `claude` started through a shell or with arguments built from settings; `CLI_TIMEOUT` removed: a hung run
  stops polling for good.
- Anything but the escaped script path in the command of the `executable` DataSource (`doFetch` in
  `main.qml`): the engine runs it through a shell, so a setting or a response field there is injection.

**Compatibility.** Installed widgets keep their settings across upgrades, and Plasma migrates nothing.
- An `<entry>` of `package/contents/config/main.xml` renamed or removed: users fall back to the default. A
  changed `<default>` changes behaviour for everyone who never touched the setting.
- A value of a String setting renamed with no handling of the old one: the comparisons in `main.qml` take
  the other branch without a word.
- `Id` in `package/metadata.json` changed: Plasma sees another widget, and the old one disappears from
  panels.
- `X-Plasma-API-Minimum-Version` raised, or a QML import that needs a newer Plasma or Qt than 6.0.
- A third-party import in `fetch_usage.py`: it runs under the system `python3`, with the standard library
  only.
- The contract between `fetch_usage.py`, `usage.js` and `main.qml`: an error code renamed on one side only
  (`isTransient()` decides which ones back off), a field renamed or scaled differently. The report's shape
  is in `docs/usage-report.json`.

## Nit

- New behaviour with no test, or parsing and formatting written into `main.qml`, where no suite reaches it,
  instead of `usage.js` or `timeUtils.js`. The `tests` skill has the policy.
- A setting whose three parts did not move together: the `<entry>`, the `cfg_<key>` property of the config
  page and the `plasmoid.configuration.<key>` reads. The same for a default repeated in
  `ThemeAdapter.qml`.
- User-facing text without `i18n(...)`; a colour outside `ThemeAdapter` and `Kirigami.Theme`.
- `timeUtils.js` or `usage.js` without `.pragma library` on the first line.
- Docs left behind: a user-visible change without `CHANGELOG.md`; a release whose `Version` in
  `package/metadata.json` differs from the changelog; architecture, settings or test commands without
  `AGENTS.md`; install or usage without `README.md`.

## Not findings

- `package-lock.json`, unless `package.json` did not change with it.
- A coverage percentage: nothing here measures it.
- IDE warnings about Plasma globals: `i18n()`, `connectSource`, `Qt.resolvedUrl`.
