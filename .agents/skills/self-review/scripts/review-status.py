#!/usr/bin/env python3
"""Where every open review stands, across all review documents of a repository in life-docs:
issues/<repo>/ (work on Linear issues) and reviews/<repo>/ (branches with no issue). life-docs is
looked up next to the repository first, then at /mnt/data/dev/web/life-docs.

check-citations.py answers "is this one document self-consistent". This answers the other question —
the one you have after a week away: which review still holds findings nobody has looked at.

Usage:
    review-status.py [--repo <root>] [--dir <reviews dir>] [--json]

Documents are listed unmarked-findings-first, because that ordering *is* the backlog. Marks come from
the summary table when there is one, and from the finding headings otherwise; a document where the two
disagree is flagged instead of trusted — run check-citations.py on it.

Exit code 0 always: this reports, it doesn't judge.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import sys
from pathlib import Path

# split_marks() снимает U+FE0F, поэтому счётчики сравниваются с бесселекторными формами. Пишем их
# escape'ами: бесселекторный ⚙ в исходнике визуально не отличить от emoji-варианта.
GEAR = "\u2699"
DONE = "\u2705"
DROPPED = "\u274c"
BULB = "\U0001f4a1"

# Для вывода возвращаем каноничную форму: сравниваем без селектора, печатаем с ним.
CANON = {GEAR: "\u2699\ufe0f", DONE: DONE, DROPPED: DROPPED, BULB: BULB}

LIFE_DOCS = Path("/mnt/data/dev/web/life-docs")


def load_checker(scripts_dir: Path):
    """check-citations.py has a hyphen in its name, so it can't be imported by name."""
    sys.dont_write_bytecode = True  # don't leave a __pycache__ in the skill's scripts/
    path = scripts_dir / "check-citations.py"
    spec = importlib.util.spec_from_file_location("check_citations", path)
    if spec is None or spec.loader is None:
        sys.exit(f"не удалось загрузить {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def scan(doc: str, cc) -> dict:
    headings: dict[str, tuple[list[str], list[str]]] = {}
    table: dict[str, tuple[list[str], list[str]]] = {}

    for text in doc.splitlines():
        if m := cc.HEADING.match(text):
            headings[m.group("id")] = cc.split_marks(m.group("title"))
        elif m := cc.TABLE_ROW.match(text):
            table[m.group("id")] = cc.split_marks(m.group("mark"))

    return {
        "findings": {fid: table.get(fid, headings[fid]) for fid in headings},
        "table_problems": cc.check_table(doc),
    }


def summarize(path: Path, data: dict) -> dict:
    status = {"": 0, GEAR: 0, DONE: 0, DROPPED: 0}
    origin = {BULB: 0}
    for origins, statuses in data["findings"].values():
        key = statuses[0] if statuses else ""
        status[key] = status.get(key, 0) + 1
        for mark in origins:
            origin[mark] = origin.get(mark, 0) + 1
    return {
        "file": str(path),
        "findings": len(data["findings"]),
        "unmarked": status[""],
        "in_progress": status[GEAR],
        "done": status[DONE],
        "dropped": status[DROPPED],
        "mine": origin[BULB],
        "table_problems": len(data["table_problems"]),
    }


def render(rows: list[dict]) -> None:
    if not rows:
        print("ревью-документов не найдено")
        return

    for row in rows:
        print(row["file"])
        parts = [f"без метки {row['unmarked']}"]
        for key, glyph in (("in_progress", GEAR), ("done", DONE), ("dropped", DROPPED)):
            if row[key]:
                parts.append(f"{CANON[glyph]} {row[key]}")
        line = f"  находки {row['findings']}: " + " · ".join(parts)
        if row["mine"]:
            line += f"     {CANON[BULB]} {row['mine']}"
        print(line)
        if row["table_problems"]:
            print(f"  таблица расходится с заголовками ({row['table_problems']}) — check-citations.py")

    print()
    print(
        f"Итого: документов {len(rows)}, находок {sum(r['findings'] for r in rows)}, "
        f"без метки {sum(r['unmarked'] for r in rows)}, "
        f"в работе {sum(r['in_progress'] for r in rows)}"
    )


def main() -> int:
    ap = argparse.ArgumentParser(add_help=True)
    ap.add_argument("--repo", default=None)
    ap.add_argument("--dir", default=None,
                    help="каталог ревью; по умолчанию life-docs/issues/<repo> и life-docs/reviews/<repo> "
                         f"(life-docs рядом с репозиторием, иначе {LIFE_DOCS})")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    scripts_dir = Path(__file__).resolve().parent
    cc = load_checker(scripts_dir)
    root = cc.repo_root(args.repo)

    # Reviews live in life-docs: issues/<repo>/ holds the work on Linear issues (with the `do`
    # skill's plans next to the reviews), reviews/<repo>/ the branches. For the life-* repositories
    # life-docs is a sibling; this one lives elsewhere (/mnt/data/dev/widget/), so fall back to the
    # fixed location instead of reporting "no reviews" against a directory that never existed.
    docs = root.parent / "life-docs"
    if not docs.is_dir():
        docs = LIFE_DOCS
    if args.dir:
        base, dirs = Path(args.dir), [Path(args.dir)]
    else:
        base, dirs = docs, [docs / "issues" / root.name, docs / "reviews" / root.name]
    dirs = [d for d in dirs if d.is_dir()]
    if not dirs:
        print(f"нет каталогов ревью для {root.name} в {docs}", file=sys.stderr)
        return 0

    rows = []
    for d in dirs:
        for path in sorted(d.glob("**/*.md")):
            if path.name == "plan.md" or path.name.endswith("_plan.md"):
                continue  # the `do` skill's plan, not a review
            data = scan(path.read_text(encoding="utf-8"), cc)
            rows.append(summarize(path.relative_to(base), data))

    rows.sort(key=lambda r: (-r["unmarked"], -r["in_progress"], r["file"]))

    if args.json:
        print(json.dumps(rows, ensure_ascii=False, indent=2))
    else:
        render(rows)
    return 0


if __name__ == "__main__":
    sys.exit(main())
