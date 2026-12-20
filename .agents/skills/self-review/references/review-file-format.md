# Review file format

One file per review:
`/mnt/data/dev/web/life-docs/reviews/plasma-applet-claude-usage/<DD-MM-YY>_<branch-slug>.md`, or the
path a caller passed (the `do` skill writes under `life-docs/issues/plasma-applet-claude-usage/`).
The full rules are in SKILL.md, «Output». The document is Russian throughout — nothing in it goes to
GitHub, so there are no English comment blockquotes.

`Write` creates the directories on the way, so there is no `mkdir` step. The file sits outside the
repository, so code is cited as repo-relative `path:line`, never linked. Relative links out of the
file are two levels up to `life-docs`: a task file is `../../tasks/<name>.md`.

## Skeleton

````markdown
# Ревью PR #2 — `feat: Add extra usage ring`

Ветка `feat/extra-usage-ring` → `main`, 9 файлов, 412+/58−, своя ветка.

**Метод.** <что именно прочитано; чем проверены ключевые утверждения; что сверено с чем>

**Итог.** <2-5 предложений: что сделано хорошо, где основные вопросы, что мешает мержу>

**Не аудировал построчно:** <явно, что осталось непокрытым>

---

## Сводка

Метка — две позиции: происхождение, затем статус. Происхождение (💡 — нашёл пользователь, пусто —
нашёл агент) ставится один раз и при смене статуса не стирается. Статус: пусто (не разбирали) → ⚙️
(в работе) → ✅ (согласованное действие сделано). ❌ — вне scope ветки либо не пережило проверку,
причина в статус-строке. ⚙️ и 💡 ставит агент; ✅ и ❌ — только пользователь.

| | № | Заголовок |
| --- | --- | --- |
| 💡✅ | C1 | код ошибки с куском ответа API показывается в виджете как есть |
| ⚙️ | H1 | `session1wResetMode` переименован — у обновившихся пользователей сбросится настройка |
| ❌ | M1 | `onNewData` не сбрасывает `_fetching` при пустом stdout — унаследовано, не эта ветка |
| | M2 | `used_credits` делится на 100 в двух местах — в `formatExtra` и в `main.qml` |
| | L1 | подпись «Extra» без `i18n()` |

<!-- в таблице перечислены все находки; ниже для краткости показана только C1 -->

---

## Критично

### C1. <короткий заголовок> 💡✅

Статус: <только если есть метка — что сделано и что осталось открытым>

<evidence, `path:line`, что именно не так; породила ли причину эта ветка>

**Решение** — <если есть однозначное; кодом, если это одна строка>

---

## Высокий приоритет
## Средний приоритет
## Низкий приоритет
## Нейминг               ← отдельная секция, см. ниже
## Подтверждено как точное
## Как проверялось
## Осталось
## Что остаётся открытым и не проверяется кодом
````

## Sections

Severity sections in order: `Критично`, `Высокий приоритет`, `Средний приоритет`,
`Низкий приоритет`. Skip a section that has nothing in it rather than writing "не найдено" — except
`Критично`, where an explicit "не найдено" is worth saying, because its absence is information.

**`## Нейминг`** — a separate section rather than nits scattered through the others, because renames
are decided as a set. Two blocks: mandatory renames, then `### Nice to have` as one line per item.
State the bar in the section intro: a rename is mandatory only if the name means something other than
what the thing does, or one concept is spelled two ways and has to be enumerated by hand in configs,
or the name breaks the convention every sibling follows. Settings keys are a special case: a rename
there is also a migration (`references/lenses.md`, «Settings»), so name the cost next to the proposal.

The last four sections are what make the document a record of due diligence rather than a list of
asks:

- **`## Подтверждено как точное`** — non-trivial claims you checked that turned out correct. Not
  padding: it says which parts don't need defending and shows the review had a method. Two to ten
  bullets, each naming the mechanism, not just "работает".
- **`## Как проверялось`** — the measurement log: commands and their results, including the mutation
  table from step 3 (which symbol was broken, what failed), and which suites could not run (no Qt6
  runner).
- **`## Осталось`** — what the user still has to do: a look in `plasmoidviewer` in a light and a dark
  theme, a check on a panel (compact representation), a CHANGELOG line, a version bump, draft status.
- **`## Что остаётся открытым и не проверяется кодом`** — assumptions about the Anthropic usage API
  (field names, units, which windows it still returns), behaviour on other Plasma versions and
  distros, anything no test will ever catch.

## Numbering

`C`/`H`/`M`/`L` plus severity-local index, in file order. Naming gets `N`.

The mark cell holds at most two glyphs — one origin, one status, in that order. Two of either is an
authoring slip and `check-citations.py --table` reports it.

Numbers are addresses the user quotes in conversation, so **keep them stable**. When a finding moves
between severities, give it a fresh number at the destination and note the old one in its body
("Был H1 в первой редакции"), then update the cross-references and the table. Renumbering the section
it left is fine; silently reusing a freed number is not.

## Status lines

Under a marked heading, one or two lines separating what is done from what is open:

```
Статус: смотрели — scope сузили с «критично» до этого пункта. Открыто: открыть виджет в
plasmoidviewer с моком 429 после правки, текст сообщения не финализирован.
```

For a finding the user decided to leave outside this branch, say that and why:

```
Статус: в этой ветке не чиним — механизм унаследован из main, `onNewData` в диффе не менялся.
Место для правки: отдельная ветка вместе с тестом на пустой stdout.
```

## Self-corrections

When a finding turns out overstated, keep the correction visible instead of rewriting the point from
scratch:

```
**Поправка к самому себе.** Написал, что токен берётся и из config.json, повторив за AGENTS.md.
Эта ветка закомментирована: `package/contents/code/fetch_usage.py:51-58`, `load_token` читает только
credentials-файл. Находка снижена до `[LOW]` про дрифт документации.
```

Same for a downgrade: keep one line saying it was higher and why it moved. The user reads the
document later without the conversation, and a finding that silently changed shape reads as
unreliable.

## Keeping the table in sync

The table is the first thing the user opens and the easiest thing to let rot. After any change to
marks or headings, verify mechanically that the table and the headings agree — count rows against
`^### [A-Z]\d` headings, compare marks pairwise, and check for numbers present in one and not the
other. `scripts/check-citations.py --table <file>` does this, and it compares **both positions
separately**, so it names whether the origin or the status is what diverged. It normalises `U+FE0F`
before comparing, which is the only reason a `⚙️` written one way in the table and another way in a
heading doesn't read as a mismatch — that leniency is for reading, not for writing.

The `### Nice to have` subsection is not a finding and gets no table row.
