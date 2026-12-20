#!/usr/bin/env python3
"""Verify a review document against the code it cites.

Two checks, both of which were done by hand (and once got wrong) before this existed:

  citations  every `path:line` in the document resolves to a line that exists
  table      the summary table and the finding headings agree on numbers, origin and status marks

Usage:
    check-citations.py <review.md> [--ref <git-ref>] [--repo <root>] [--table] [--json]

**Pass `--ref` when the branch under review is not checked out** — the citations were written
against that branch, and the working tree may be on something else by the time you come back:

    check-citations.py /mnt/data/dev/web/life-docs/reviews/plasma-applet-claude-usage/<DD-MM-YY>_extra-usage-ring.md --ref origin/feat/extra-usage-ring

Without `--ref` the working tree is used, which is right while the branch is checked out. Run it from
the repository root (or pass `--repo`): the review lives in life-docs, but citations resolve against
the repository the shell is in. Absolute paths into life-docs are not citations and are not checked.

Exit code 0 = clean, 1 = problems found, 2 = usage error.

Paths that don't exist at the repo root are retried as a unique suffix match inside the ref, so a
citation written relative to some other directory (`references/lenses.md:85`) still resolves. An
elided one that matches several files is reported as ambiguous rather than silently skipped. Suffix
matching only sees tracked files (`git ls-files`, or `git ls-tree` with `--ref`): an untracked file
(`.claude/settings.local.json`) must be cited by its full path, and with `--ref` it isn't there at all.
Bare `:123` back-references are counted but not verified — resolving them needs the surrounding
prose, and guessing produces false alarms.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

CITATION = re.compile(
    r"(?<![\w/.-])"
    # каталоги необязательны: `compose.yaml:6` и `alembic.ini:4` лежат в корне репозитория и тоже
    # должны проверяться. Расширение обязано начинаться с буквы — иначе `127.0.0.1:8000` в прозе
    # читается как цитата и даёт ложную тревогу. Файлы без расширения перечислены поимённо: без
    # этого `Dockerfile:9` и `Caddyfile:2` молча выпадали из проверки, а документ выглядел
    # проверенным.
    r"(?P<path>(?:[\w.-]+/)*"
    r"(?:[\w.-]+\.[A-Za-z][A-Za-z0-9]*|Dockerfile|Caddyfile|Makefile|\.dockerignore|\.gitignore))"
    r":(?P<start>\d+)(?:-(?P<end>\d+))?"
)
BARE_LINE = re.compile(r"`:(?P<line>\d+)(?:-\d+)?`")
HEADING = re.compile(r"^### (?P<id>[A-Z]\d+)\. (?P<title>.*)$")
TABLE_ROW = re.compile(r"^\|(?P<mark>[^|]*)\|\s*(?P<id>[A-Z]\d+)\s*\|")
# Метка находки — две позиции в одной ячейке: происхождение, затем статус.
# ⚙️ — единственный из четырёх глифов с Emoji_Presentation=No, поэтому существует в вариантах с
# U+FE0F и без. Сравнивать его можно только сняв селектор: иначе endswith молча не совпадёт, и
# документ будет выглядеть проверенным.
VS16 = (
    "\ufe0f"  # escape'ом, не литералом: сам символ невидим и теряется при копировании
)
ORIGIN_MARKS = ("💡",)
STATUS_MARKS = ("⚙️", "✅", "❌")
MARKS = ORIGIN_MARKS + STATUS_MARKS
_BARE_ORIGIN = tuple(m.replace(VS16, "") for m in ORIGIN_MARKS)
_BARE_STATUS = tuple(m.replace(VS16, "") for m in STATUS_MARKS)
_CANONICAL = {m.replace(VS16, ""): m for m in MARKS}


def shown(marks: list[str]) -> str:
    """Сравниваем без селектора, а в сообщение возвращаем каноничную форму: иначе диагностика
    печатает ⚙ там, где в документе ⚙️, и читается как «я писал не это»."""
    return "".join(_CANONICAL.get(m, m) for m in marks)


def git(root: Path, *args: str) -> str | None:
    try:
        out = subprocess.run(
            ["git", *args],
            cwd=root,
            capture_output=True,
            text=True,
            check=True,
        )
        return out.stdout
    except (subprocess.CalledProcessError, FileNotFoundError):
        return None


def repo_root(explicit: str | None) -> Path:
    if explicit:
        return Path(explicit).resolve()
    out = git(Path.cwd(), "rev-parse", "--show-toplevel")
    return Path(out.strip()) if out else Path.cwd()


class Source:
    """Line counts for files, from a git ref or from the working tree."""

    def __init__(self, root: Path, ref: str | None):
        self.root = root
        self.ref = ref
        self._index: dict[str, list[str]] | None = None
        self._lines: dict[str, int | None] = {}

    @property
    def index(self) -> dict[str, list[str]]:
        """basename -> [paths], for suffix resolution."""
        if self._index is None:
            self._index = {}
            if self.ref:
                listing = git(self.root, "ls-tree", "-r", "--name-only", self.ref) or ""
                paths = listing.splitlines()
            else:
                listing = git(self.root, "ls-files") or ""
                paths = listing.splitlines()
            for p in paths:
                self._index.setdefault(p.rsplit("/", 1)[-1], []).append(p)
        return self._index

    def lines(self, rel: str) -> int | None:
        # Кеш в экземпляре, а не lru_cache на методе: тот держит self живым до конца процесса (B019).
        if rel not in self._lines:
            self._lines[rel] = self._count_lines(rel)
        return self._lines[rel]

    def _count_lines(self, rel: str) -> int | None:
        if self.ref:
            blob = git(self.root, "show", f"{self.ref}:{rel}")
            if blob is None:
                return None
            return blob.count("\n") + (0 if blob.endswith("\n") or not blob else 1)
        target = self.root / rel
        if not target.is_file():
            return None
        try:
            with target.open("rb") as fh:
                return sum(1 for _ in fh)
        except OSError:
            return None

    def resolve(self, rel: str) -> tuple[str | None, str]:
        """Return (path, note). path is None when nothing matched."""
        if self.lines(rel) is not None:
            return rel, ""
        candidates = [
            p for p in self.index.get(rel.rsplit("/", 1)[-1], []) if p.endswith(rel)
        ]
        if len(candidates) == 1:
            return candidates[0], f"по суффиксу → {candidates[0]}"
        if len(candidates) > 1:
            return None, f"неоднозначно: {len(candidates)} совпадения по суффиксу"
        return None, "файл не найден"


def split_marks(text: str) -> tuple[list[str], list[str]]:
    """Хвостовой прогон глифов метки → (происхождение, статус), с снятым U+FE0F.

    Читает справа налево, пока хвост совпадает с известным глифом, поэтому одинаково берёт пару
    `💡✅`, одиночную метку и пустоту. Порядок в тексте не важен: позиции разводятся по смыслу
    глифа, а не по месту. Возвращает списки, а не по одному значению, чтобы вызывающий мог отличить
    «метки нет» от «меток две» — второе почти всегда опечатка.
    """
    rest = text.replace(VS16, "").rstrip()
    origins: list[str] = []
    statuses: list[str] = []
    while rest:
        for mark in _BARE_ORIGIN + _BARE_STATUS:
            if rest.endswith(mark):
                (origins if mark in _BARE_ORIGIN else statuses).append(mark)
                rest = rest[: -len(mark)].rstrip()
                break
        else:
            break
    origins.reverse()
    statuses.reverse()
    return origins, statuses


def trailing_mark(title: str) -> str:
    """Метка целиком, нормализованная: происхождение, затем статус."""
    origins, statuses = split_marks(title)
    return "".join(origins + statuses)


def check_citations(doc: str, src: Source) -> tuple[list[dict], int, int, int]:
    problems: list[dict] = []
    checked = suffix_hits = 0
    for lineno, text in enumerate(doc.splitlines(), 1):
        for m in CITATION.finditer(text):
            rel, start = m.group("path"), int(m.group("start"))
            end = int(m.group("end") or start)
            resolved, note = src.resolve(rel)
            if resolved is None:
                problems.append(
                    {"line": lineno, "citation": f"{rel}:{start}", "problem": note}
                )
                continue
            if note:
                suffix_hits += 1
            total = src.lines(resolved)
            checked += 1
            if total is None:
                problems.append(
                    {
                        "line": lineno,
                        "citation": f"{rel}:{start}",
                        "problem": "файл не читается",
                    }
                )
            elif end > total:
                problems.append(
                    {
                        "line": lineno,
                        "citation": f"{rel}:{start}",
                        "problem": f"в файле {total} строк",
                    }
                )
    return problems, checked, suffix_hits, len(BARE_LINE.findall(doc))


def check_selectors(fragment: str, lineno: int) -> list[str]:
    """Голый U+2B06/U+2699 в позиции метки отрисуется текстовым знаком вместо emoji.

    Принимает только фрагмент с меткой — ячейку таблицы или хвост заголовка, — а не строку целиком:
    в прозе бесселекторная форма бывает уместна как раз тогда, когда речь о разнице вариантов.
    """
    problems = []
    for full in (m for m in MARKS if VS16 in m):
        bare = full.replace(VS16, "")
        for i, ch in enumerate(fragment):
            if ch == bare and fragment[i + 1 : i + 2] != VS16:
                problems.append(
                    f"строка {lineno}: {bare} без U+FE0F — отрисуется текстовым знаком, не emoji"
                )
    return problems


def check_table(doc: str) -> list[str]:
    Marks = tuple[list[str], list[str]]
    headings: dict[str, Marks] = {}
    table: dict[str, Marks] = {}
    problems: list[str] = []

    for lineno, text in enumerate(doc.splitlines(), 1):
        if m := HEADING.match(text):
            # хвост заголовка: метка — максимум два глифа, шести символов хватает с запасом
            problems += check_selectors(m.group("title").rstrip()[-6:], lineno)
        elif m := TABLE_ROW.match(text):
            problems += check_selectors(m.group("mark"), lineno)

    for text in doc.splitlines():
        if m := HEADING.match(text):
            headings[m.group("id")] = split_marks(m.group("title"))
        elif m := TABLE_ROW.match(text):
            table[m.group("id")] = split_marks(m.group("mark"))

    for fid in headings:
        if fid not in table:
            problems.append(f"{fid}: есть заголовок, нет строки в таблице")
    for fid in table:
        if fid not in headings:
            problems.append(f"{fid}: есть в таблице, нет заголовка")

    for fid in sorted(set(headings) & set(table)):
        (h_origin, h_status), (t_origin, t_status) = headings[fid], table[fid]
        if h_origin != t_origin:
            problems.append(
                f"{fid}: происхождение расходится — в заголовке {shown(h_origin) or '(нет)'}, "
                f"в таблице {shown(t_origin) or '(нет)'}"
            )
        if h_status != t_status:
            problems.append(
                f"{fid}: статус расходится — в заголовке {shown(h_status) or '(пусто)'}, "
                f"в таблице {shown(t_status) or '(пусто)'}"
            )

    for src, where in ((headings, "заголовке"), (table, "таблице")):
        for fid, (origins, statuses) in sorted(src.items()):
            if len(origins) > 1:
                problems.append(
                    f"{fid}: в {where} два происхождения ({shown(origins)}), нужно одно"
                )
            if len(statuses) > 1:
                problems.append(
                    f"{fid}: в {where} два статуса ({shown(statuses)}), нужен один"
                )

    if not table and headings:
        problems.append("сводной таблицы нет вовсе")
    return problems


def main() -> int:
    ap = argparse.ArgumentParser(add_help=True)
    ap.add_argument("review")
    ap.add_argument(
        "--ref", default=None, help="git-ref ветки PR (настоятельно рекомендуется)"
    )
    ap.add_argument("--repo", default=None)
    ap.add_argument("--table", action="store_true", help="только проверка таблицы")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    doc_path = Path(args.review)
    if not doc_path.is_file():
        print(f"нет такого файла: {doc_path}", file=sys.stderr)
        return 2
    doc = doc_path.read_text(encoding="utf-8")
    root = repo_root(args.repo)

    if args.ref and git(root, "rev-parse", "--verify", "--quiet", args.ref) is None:
        print(f"ref не найден: {args.ref}", file=sys.stderr)
        return 2

    cite_problems: list[dict] = []
    checked = suffix_hits = bare = 0
    src = Source(root, args.ref)
    if not args.table:
        cite_problems, checked, suffix_hits, bare = check_citations(doc, src)
    table_problems = check_table(doc)

    if args.json:
        print(
            json.dumps(
                {
                    "review": str(doc_path),
                    "repo": str(root),
                    "ref": args.ref,
                    "citations_checked": checked,
                    "resolved_by_suffix": suffix_hits,
                    "bare_backrefs": bare,
                    "citation_problems": cite_problems,
                    "table_problems": table_problems,
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return 1 if cite_problems or table_problems else 0

    if not args.table:
        where = args.ref or "рабочее дерево"
        extra = []
        if suffix_hits:
            extra.append(f"{suffix_hits} по суффиксу")
        if bare:
            extra.append(f"{bare} back-ref `:123` не проверялись")
        tail = f" ({', '.join(extra)})" if extra else ""
        print(
            f"ссылки [{where}]: проверено {checked}, проблем {len(cite_problems)}{tail}"
        )
        for p in cite_problems:
            print(f"  строка {p['line']}: {p['citation']} — {p['problem']}")
        if not args.ref:
            print(
                "  подсказка: без --ref сверка идёт с текущим чекаутом, а не с веткой PR"
            )
    print(f"таблица: проблем {len(table_problems)}")
    for p in table_problems:
        print(f"  {p}")

    return 1 if cite_problems or table_problems else 0


if __name__ == "__main__":
    sys.exit(main())
