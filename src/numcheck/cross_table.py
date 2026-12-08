"""
Subgroup size against baseline characteristics: the same group, counted twice.

A report describes its patients in a table of baseline characteristics
("Prior taxane chemotherapy 26 (28.3%) 29 (33.0%)") and later analyses
subgroups by the same characteristic ("Prior taxane chemotherapy: Yes
18/26 (69.2%) ... 15/27 (55.6%)"). The size of the subgroup is the count
in the baseline table. When the two disagree (29 in the baseline table, 27
in every subgroup analysis), one of them is wrong or comes from another
data source, and the report does not say which.

How rows are matched, kept strict on purpose:

- A subgroup row is a line "<category> k/n (p) ... k/n (p)" below a line
  naming the subgroup ("Subgroup: ...", "..., Interaction p = ...").
  The size of each arm is n; the most frequent pair of n over all analyses
  of the document is taken.
- A baseline row is a line "<label> c (p) c (p)"; "Yes"/"No" rows take
  their label from the line above.
- They are the same group when the content words of the baseline label are
  exactly those of the subgroup name (category Yes) or of the category, and
  the population is the same: the N implied by the baseline percentages
  equals, within 3 %, the sum of the subgroup sizes over all categories.
- Arms are compared in the order printed. Counts that only match with the
  arms swapped are not reported.
- When the same label stands in several baseline rows with different counts,
  the row that equals the subgroup is taken; if none does, nothing is
  reported. A difference of more than 10 % (and more than 3 people) is taken
  for another definition of the group, not a miscount, and not reported.
- When the subgroups add up to fewer people than the baseline table in one
  arm and not more in the other, the analysis left out some patients (safety
  set without the untreated, no data for the endpoint); the counts are then
  not compared.
"""

from __future__ import annotations

import re
from collections import Counter, defaultdict
from dataclasses import dataclass

from numcheck.checks import NUMBER
from numcheck.finding import Finding
from numcheck.text_vs_table import _WHOLE, _int, _stem

_KN = re.compile(rf"(?<![\d.,/])({_WHOLE})\s?/\s?({_WHOLE})\s?\(\s?({NUMBER})\s?%?\s?\)")
_COUNT = re.compile(rf"(?<![\d.,/])({_WHOLE})\s?\(\s?({NUMBER})\s?%?\s?\)")
_YES = {"ja", "yes", "vorhanden", "present"}
_NO = {"nein", "no", "nicht vorhanden", "absent"}
# Catch-all categories are often pooled differently in subgroup analyses; they are not compared.
_REST = {"andere", "other", "others", "sonstige", "unbekannt", "unknown", "fehlend", "missing", "keine angabe"}
_WORD = re.compile(r"[a-zäöüß]{4,}")
_FILLER = {
    # English
    "prior", "previous", "subgroup", "category", "interaction", "patients", "number", "with", "without",
    # German
    "vorherige", "vorheriger", "vorheriges", "vorherigen", "subgruppe", "kategorie", "interaktion",
    "interaktions", "patienten", "patientinnen", "anzahl",
}
# A line that names a subgroup: "Subgruppe: Vorherige taxanhaltige Chemotherapie, Interaktion: p=0.03",
# "Endokrine Therapie zu Beginn (p-Wert des Interaktionsterms: <0.0001)", "Sex (interaction p = 0.4)"
_NAME_LINE = re.compile(r"subgrup|subgroup|interakt|interact", re.I)


def _words(text: str) -> frozenset[str]:
    text = re.sub(r"\b[nN]\s?\(%\)", " ", text)
    return frozenset(_stem(w) for w in _WORD.findall(text.lower()) if w not in _FILLER)


def _subgroup_name(line: str) -> str:
    m = re.search(r"(?:Subgruppe|Subgroup|Merkmal)\s*:\s*(.+)", line, re.I)
    name = m.group(1) if m else line
    name = re.split(r",\s*(?:Interakt|Interact|Kategorie|Category)|\(\s*(?:p-Wert|Interakt|Interact|p\s?=)", name,
                    flags=re.I)[0]
    if not m and ":" in name:
        name = name.rsplit(":", 1)[1]
    return name.strip(" ,;")


@dataclass
class _Subgroup:
    page: int
    name: frozenset[str]
    category: str            # "yes" or the content words of the category, as text
    category_words: frozenset[str]
    sizes: tuple[int, int]


@dataclass
class _Baseline:
    page: int
    label: str
    words: frozenset[str]
    section: frozenset[str]   # content words of the heading line above, e.g. "Endocrine therapy at start"
    counts: tuple[int, int]
    percents: tuple[str, str]
    spans: tuple[tuple[int, int], tuple[int, int]]
    quote: str


def _lines(t: str):
    pos = 0
    for line in t.split("\n"):
        yield pos, line
        pos += len(line) + 1


def _subgroups(page: int, t: str, name: str) -> tuple[list[_Subgroup], str]:
    out = []
    for _, line in _lines(t):
        cells = list(_KN.finditer(line))
        if _NAME_LINE.search(line) and len(cells) < 2:
            name = _subgroup_name(line)
            continue
        if len(cells) < 2 or not name:
            continue
        label = line[:cells[0].start()].strip(" :")
        if not re.search(r"[A-Za-zÄÖÜäöü]", label) or len(label) > 80:
            continue
        low = label.lower().rstrip(" .")
        sizes = (_int(cells[0].group(2)), _int(cells[1].group(2)))
        nw = _words(name)
        if not nw:
            continue
        if low in _YES:
            out.append(_Subgroup(page, nw, "yes", nw, sizes))
        elif low in _NO:
            out.append(_Subgroup(page, nw, "no", frozenset(), sizes))
        elif low not in _REST:
            cw = _words(label)
            if cw:
                out.append(_Subgroup(page, nw, " ".join(sorted(cw)), cw, sizes))
    return out, name


def _baselines(page: int, t: str) -> list[_Baseline]:
    out, previous = [], ""
    for pos, line in _lines(t):
        cells = list(_COUNT.finditer(line))
        if len(cells) < 2 or _KN.search(line):
            if not re.search(r"\d", line):
                previous = line
            elif re.search(r"[A-Za-zÄÖÜäöü]{4,}", line) and not cells:
                previous = line
            continue
        label = line[:cells[0].start()].strip(" :")
        # the two cells must follow each other directly
        if line[cells[0].end():cells[1].start()].strip():
            continue
        low = label.lower().rstrip(" .")
        if low in _NO:
            continue
        if low in _YES:
            label = previous
        words = _words(label)   # footnote letters ("Betablockerb") vanish in the 6-letter stems
        if not words:
            continue
        counts = (_int(cells[0].group(1)), _int(cells[1].group(1)))
        percents = (cells[0].group(2), cells[1].group(2))
        spans = tuple((pos + c.start(1), pos + c.end(1)) for c in cells[:2])
        out.append(_Baseline(page, label.strip(), words, _words(previous), counts, percents, spans, line.strip()))
    return out


def _implied_n(count: int, percent: str) -> float:
    p = float(percent)
    return count * 100 / p if p > 0 else 0.0


def _possible_n(count: int, percent: str) -> set[int]:
    """Every N for which count/N, rounded like the printed percentage, gives the printed percentage."""
    implied = _implied_n(count, percent)
    if not implied:
        return set()
    decimals = len(percent.split(".")[1]) if "." in percent else 0
    lo, hi = int(implied * 0.97) - 1, int(implied * 1.03) + 2
    return {n for n in range(max(lo, count, 1), hi) if abs(round(100 * count / n, decimals) - float(percent)) < 1e-9
            or abs(100 * count / n - float(percent)) <= 0.5 * 10 ** -decimals + 1e-9}


def _smaller_population(b: _Baseline, totals: tuple[int, int],
                        baseline_totals: tuple[int, int] | None = None) -> bool:
    """The subgroups add up to fewer people than the baseline table in one arm and not more in the other:
    an analysis population without some patients (safety set without the untreated, no data for the
    endpoint), not another count of the same people.

    The people of the baseline table are the sum over its categories where all were found ("Female" and
    "Male"), otherwise the N its percentages allow."""
    smaller = False
    for i, (c, p, n) in enumerate(zip(b.counts, b.percents, totals)):
        possible = {baseline_totals[i]} if baseline_totals else _possible_n(c, p)
        if not possible or n > max(possible):
            return False
        smaller |= n < min(possible)
    return smaller


def _same_population(b: _Baseline, totals: tuple[int, int]) -> bool:
    for c, p, n in zip(b.counts, b.percents, totals):
        implied = _implied_n(c, p)
        if not implied or n <= 0 or abs(implied - n) > 0.03 * n + 0.5:
            return False
    return True


def check(texts: dict[int, str]) -> list[Finding]:
    subgroups: list[_Subgroup] = []
    baselines: list[_Baseline] = []
    name = ""
    for page, t in texts.items():
        found, name = _subgroups(page, t, name)
        subgroups += found
        baselines += _baselines(page, t)

    # the most frequent sizes per subgroup and category
    by_key: dict[tuple, list[_Subgroup]] = defaultdict(list)
    for s in subgroups:
        by_key[(s.name, s.category)].append(s)
    sizes: dict[tuple, tuple[tuple[int, int], list[int]]] = {}
    for key, rows in by_key.items():
        common, k = Counter(r.sizes for r in rows).most_common(1)[0]
        if k * 2 >= len(rows):
            sizes[key] = (common, sorted({r.page for r in rows if r.sizes == common}))
    totals: dict[frozenset, tuple[int, int]] = {}
    categories: dict[frozenset, int] = Counter(name for name, _ in sizes)
    for (nm, _), ((a, b), _) in sizes.items():
        x, y = totals.get(nm, (0, 0))
        totals[nm] = (x + a, y + b)

    # 1. the baseline row of each subgroup category
    chosen: dict[tuple, list[_Baseline]] = {}
    for (nm, category), ((n1, n2), _) in sizes.items():
        if category == "no" or categories[nm] < 2:
            continue
        target = nm if category == "yes" else by_key[(nm, category)][0].category_words
        matches = []
        for b in baselines:
            if b.words != target or not _same_population(b, totals[nm]):
                continue
            # "Positive", "Male", "Asian": the heading above must name the same subgroup
            if category != "yes" and not nm <= b.section:
                continue
            if b.counts == (n2, n1) and n1 != n2:
                continue
            matches.append(b)
        # The same label in several baseline rows with different counts ("Pomalidomide" exposed and
        # refractory): if one of them is the subgroup, that is the one; otherwise it is unclear which is meant.
        if any(b.counts == (n1, n2) for b in matches):
            matches = [b for b in matches if b.counts == (n1, n2)]
        elif len({b.counts for b in matches}) > 1:
            continue
        if matches:
            chosen[(nm, category)] = matches

    # 2. the people of the baseline table over all categories of a subgroup, where every category was found
    baseline_totals: dict[frozenset, tuple[int, int]] = {}
    for nm in {nm for nm, _ in sizes}:
        keys = [k for k in sizes if k[0] == nm and k[1] != "no"]
        if keys and all(k in chosen for k in keys) and len(keys) >= 2:
            rows = [chosen[k][0] for k in keys]
            baseline_totals[nm] = (sum(r.counts[0] for r in rows), sum(r.counts[1] for r in rows))

    out: list[Finding] = []
    for (nm, category), matches in chosen.items():
        (n1, n2), pages = sizes[(nm, category)]
        where = ", ".join(map(str, pages[:5])) + (" …" if len(pages) > 5 else "")
        for b in matches:
            if _smaller_population(b, totals[nm], baseline_totals.get(nm)):
                continue
            # A large difference is more likely another definition of the group than a miscount.
            if any(abs(c - n) > max(3, 0.1 * n) for c, n in zip(b.counts, (n1, n2))):
                continue
            for i, (c, n) in enumerate(zip(b.counts, (n1, n2))):
                verdict = "consistent" if c == n else "inconsistent"
                note = (f"subgroup analyses (page {where}) use n = {n} for this group" if c != n
                        else f"same n as the subgroup analyses (page {where})")
                start, end = b.spans[i]
                out.append(Finding(b.page, "subgroup_vs_baseline", b.quote[:200], str(c), str(n), verdict,
                                   f"{note} (column {i + 1})", start, end))
    return out
