---
name: ide-diagnostic
description: Check diagnostics (errors/warnings) for the currently active file in IntelliJ IDEA. Use when the user types /ide-diagnostic or asks to check what the IDE is complaining about in the current file ("что подсвечивает IDE", "проверь текущий файл").
---

Needs the IntelliJ IDEA MCP server (`idea`, tools `mcp__idea__*`). If it isn't connected — the call
fails or the tools are missing — say so and stop. There is no fallback: the project has no linter
(no ESLint, ruff or Qt6 `qmllint`), and the system `qmllint` is the Qt5 one, which reports Qt6
imports as errors. Don't improvise a substitute.

Follow these steps exactly:

1. Pick the file.
   - If the user named a file, use its path relative to the project root and skip to step 2.
   - Otherwise call `mcp__idea__get_all_open_file_paths` (no arguments). It returns
     `{"activeFilePath": "...", "openFiles": [...]}`, paths relative to the project root. The active
     file is `activeFilePath` — not the first entry of `openFiles`.
   - No `activeFilePath` → no file is focused in the IDE: say so and ask which file to check — don't
     guess from `openFiles`.

2. Call `mcp__idea__get_file_problems` with that path as `filePath` and `errorsOnly: false`. The
   answer is `{"filePath": ..., "errors": [...]}`; each entry has `severity` (`ERROR`, `WARNING`,
   `WEAK WARNING`), `description`, `line`, `column` (1-based) and `lineContent`. Despite the key
   name, `errors` holds every severity. If it times out, retry once.

3. On a `.qml` file, set aside the known noise before reporting — IDEA doesn't model Plasma's
   globals and QML's attached APIs, so these are not problems in this code:
   - `Unresolved function or method i18n()` (and `i18nc`, `i18np`);
   - `Unresolved function or method connectSource()` / `disconnectSource()` on the DataSource;
   - `Unresolved function or method resolvedUrl()` on `Qt`;
   - `Expression statement is not assignment or call` on a bare `root._tick` read — that read is
     what makes time labels re-evaluate every minute;
   - `Void function return value is used` on a signal handler like `onTriggered: doFetch()`.

   Don't drop them silently: report "скрыто N предупреждений-шума (Plasma-глобалы)" with the count.

4. Report the results grouped by severity (`ERROR`, then `WARNING`, then `WEAK WARNING`):
   - Show the filename (short, not full path).
   - For each issue: line number, message.
   - Nothing left after step 3: "No errors or warnings in <filename>." (plus the hidden-noise count,
     if any).
   - If there are errors to fix, fix them immediately without asking — then re-run step 2 and
     confirm they are resolved. Warnings are reported, not fixed, unless the user asks.
