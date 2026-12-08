"""
Adverse events by severity: a part cannot hold more people than the whole.

Dossiers report adverse events in several tables of the same layout, one per
kind: all events ("Jegliche UE", any grade), severe events (CTCAE grade 3 or
higher), serious events, events that led to stopping treatment. The people
with a severe nausea are some of the people with any nausea. So for the same
event, the same study arms and the same analysis, no table of a narrower kind
can count more people than the table of all events.

How tables are matched, kept strict on purpose:

- A table starts at its title ("Tabelle 4-56: ...", "Table 14: ...") and runs
  to the next title, over at most six pages.
- Its kind is read from the title. Titles that name two kinds ("severe and
  serious"), subgroups, meta-analyses, rates per patient-year, events of
  special interest or risk of bias are left out.
- Two tables are compared only when their titles are the same apart from the
  words of the kind and the percentage threshold ("≥ 10 %", "≥ 5 %"), and
  when the arm sizes their rows imply agree.
- A row is the label right before its first cell "k (p)", "k/N (p)" or a
  lone 0, and the next cell as the second arm. Rows match when their labels
  are the same text.
"""

from __future__ import annotations

import re
from collections import defaultdict
from dataclasses import dataclass, field

from numcheck.checks import NUMBER
from numcheck.finding import Finding

_TITLE = re.compile(r"(?:Tabelle|Table)\s+[\dA-Z][\w.-]*\s?:\s?([^\n]*(?:\n[^\n]*)?)")
_CELL = re.compile(rf"(?<![\d.,/\w])(\d+)(?:\s?/\s?(\d+))?\s?\(\s?({NUMBER})\s?%?\s?\)")
_ZERO = re.compile(r"(?<![\d.,/\w])0(?=\s*(?:$|\n|[\[(]|\s\d))")
_INTERVAL = re.compile(rf"[\[(]\s?[−-]?{NUMBER}\s?[,;]\s?[−-]?{NUMBER}\s?[\])]")
_WORDS = re.compile(r"[A-Za-zÄÖÜäöüß][A-Za-zÄÖÜäöüß.,:;()/'’ -]*")
_NOT_LABEL = re.compile(r"^(?:n\.?\s?b\.?|na|nb|n\.?\s?e\.?|k\.?\s?a\.?|nc|ne|p)$", re.I)

# Rows that are not an event: column headings "Ja (%) Nein (%)", censoring, counts of people
_NO_EVENT = re.compile(r"\b(?:ja|nein|yes|no|zensiert\w*|censor\w*|patient\w*|anzahl|number|median|mittelwert|mean)\b")
_SKIP = re.compile(r"subgrupp|subgroup|meta-?analy|verzerrung|risk of bias|operationalis|exposition|"
                   r"patientenjahr|patient-?year|interaktion|interaction|besonderem interesse|speziellem interesse|"
                   r"special interest|aesi|zeit bis|time to|kaplan", re.I)
_KINDS = {
    "severe": re.compile(r"(?<!nicht )(?<!not )\bschwere[nrm]?\b|grad(?:es)?\s?≥\s?3|grade\s?≥\s?3|\bsevere\b", re.I),
    "serious": re.compile(r"schwerwiegend|\bSUE\b|\bserious\b|\bSAE", re.I),
    "stopped": re.compile(r"abbruch|abbrüche|absetzen|abgebrochen|discontinu", re.I),
    "nonsevere": re.compile(r"nicht schwer|non-?severe", re.I),
}
_AE = re.compile(r"\bUE\b|unerwünscht|adverse event|\bAE\b|\bTEAE", re.I)
_KIND_WORDS = re.compile(r"\b(?:jeglich\w*|\bgesamt\w*|\bnicht\b|\bschwer\w*|\bUE\b|\bSUE\b|unerwünscht\w*|ereignis\w*|"
                         r"\bgrad\w*|ctcae[- ]?\w*|≥\s?\d+\s?%?|abbruch\w*|abbrüche\w*|absetzen|abgebrochen|"
                         r"therapie\w*|studienmedikation|behandlung|aufgrund|wegen|führ\w*|von|der|des|den|die|"
                         r"und|mit|für|any|all|grade\w*|severe|serious|adverse|events?|non|leading|to|of|the|"
                         r"discontinu\w*|treatment|\d+)\b", re.I)


def _kind(title: str) -> str:
    title = " ".join(title.split())
    if _SKIP.search(title) or not _AE.search(title):
        return ""
    if _KINDS["nonsevere"].search(title):
        kinds = {"nonsevere"}
    else:
        kinds = {k for k, rx in _KINDS.items() if k != "nonsevere" and rx.search(title)}
    if len(kinds) > 1:
        return ""
    return kinds.pop() if kinds else "any"


def _context(title: str) -> str:
    """The title without the words that name the kind of events and the threshold."""
    t = re.sub(r"[„“\"”]", " ", " ".join(title.split()))
    t = _KIND_WORDS.sub(" ", t)
    return " ".join(w for w in re.findall(r"[a-zäöüß0-9-]{2,}", t.lower()))


def _label(words: str) -> str:
    text = re.sub(r"-\s+", "", words)                   # "Gastrointestinal- trakts"
    if text.count(")") > text.count("("):                # end of a heading "(bei ≥ 10 % ...)"
        text = text[text.rindex(")") + 1:]
    text = re.sub(r"[^A-Za-zÄÖÜäöüß ]", " ", text)
    return " ".join(text.lower().split())


@dataclass
class _Row:
    page: int
    label: str
    counts: tuple[int, int]
    ns: tuple[set, set]
    spans: tuple[tuple[int, int], tuple[int, int]]
    quote: str


@dataclass
class _Table:
    page: int
    kind: str
    context: str
    rows: dict[str, _Row] = field(default_factory=dict)


def _possible_n(count: int, percent: str, n: str | None) -> set[int]:
    if n:
        return {int(n)}
    p = float(percent)
    if p <= 0:
        return set()
    decimals = len(percent.split(".")[1]) if "." in percent else 0
    implied = count * 100 / p
    half = 0.5 * 10 ** -decimals + 1e-9
    return {m for m in range(max(1, count, int(implied * 0.9)), int(implied * 1.1) + 2)
            if abs(100 * count / m - p) <= half}


def _cells(t: str):
    """Cells and other tokens of a page in order: ("cell", match), ("zero", match), ("words", match), ("num", None)."""
    tokens = []
    for rx, kind in ((_CELL, "cell"), (_ZERO, "zero"), (_INTERVAL, "num"), (_WORDS, "words"),
                     (re.compile(rf"[−-]?{NUMBER}"), "num")):
        for m in rx.finditer(t):
            tokens.append((m.start(), m.end(), kind, m))
    tokens.sort(key=lambda x: (x[0], -x[1]))
    out, end = [], -1
    for s, e, kind, m in tokens:
        if s >= end:
            out.append((kind, m))
            end = e
    return out


def _rows(page: int, t: str) -> list[_Row]:
    rows, label, first = [], [], None
    for kind, m in _cells(t):
        if kind == "words":
            w = m.group().strip()
            if _NOT_LABEL.match(w.strip(" .,;:")):
                continue
            if first is not None and len(re.sub(r"[^A-Za-zÄÖÜäöüß]", "", w)) >= 4:
                # a new label before the second cell: a table with one column, not two arms
                first, label = None, []
            if first is None:
                label.append(w)
            continue
        if kind == "num":
            if first is None:
                label = []
            continue
        if first is None:
            lab = _label(" ".join(label))
            if len(lab) >= 4 and not _NO_EVENT.search(lab):
                first = (lab, m)
            label = []
            continue
        lab, m1 = first
        first = None
        c1, c2 = (int(x.group(1)) if x.re is _CELL else 0 for x in (m1, m))
        n1 = _possible_n(c1, m1.group(3), m1.group(2)) if m1.re is _CELL else set()
        n2 = _possible_n(c2, m.group(3), m.group(2)) if m.re is _CELL else set()
        quote = " ".join(t[max(0, m1.start() - 60):m.end()].split())
        rows.append(_Row(page, lab, (c1, c2), (n1, n2), ((m1.start(1) if m1.re is _CELL else m1.start(),
                                                          m1.end(1) if m1.re is _CELL else m1.end()),
                                                         (m.start(1) if m.re is _CELL else m.start(),
                                                          m.end(1) if m.re is _CELL else m.end())), quote))
    return rows


def _tables(texts: dict[int, str]) -> list[_Table]:
    tables: list[_Table] = []
    current: _Table | None = None
    for page, t in texts.items():
        titles = list(_TITLE.finditer(t))
        if not titles and current and page - current.page <= 5:
            for r in _rows(page, t):
                current.rows.setdefault(r.label, r)
            continue
        if not titles:
            current = None
            continue
        # the part before the first title continues the table of the page before
        if current and page - current.page <= 5:
            for r in _rows(page, t[:titles[0].start()]):
                current.rows.setdefault(r.label, r)
        current = None
        for i, m in enumerate(titles):
            title = m.group(1)
            if "...." in title or "…" * 3 in title:      # table of contents
                continue
            end = titles[i + 1].start() if i + 1 < len(titles) else len(t)
            kind = _kind(title)
            table = _Table(page, kind, _context(title)) if kind else None
            if table:
                part = " " * m.end() + t[m.end():end]    # keep positions
                for r in _rows(page, part):
                    table.rows.setdefault(r.label, r)
                tables.append(table)
            current = table
    return tables


def _same_arms(a: _Row, b: _Row) -> bool:
    """The arm sizes implied by both rows agree; a cell of 0 has no size, but at least one arm must be known."""
    known = [(x, y) for x, y in zip(a.ns, b.ns) if x and y]
    return bool(known) and all(x & y for x, y in known)


def check(texts: dict[int, str]) -> list[Finding]:
    tables = _tables(texts)
    whole: dict[str, list[_Table]] = defaultdict(list)
    for t in tables:
        if t.kind == "any":
            whole[t.context].append(t)
    out: list[Finding] = []
    seen = set()
    for part in tables:
        if part.kind == "any":
            continue
        for full in whole.get(part.context, []):
            for label, r in part.rows.items():
                a = full.rows.get(label)
                if a is None or not _same_arms(a, r):
                    continue
                for i in (0, 1):
                    key = (r.page, r.spans[i])
                    if key in seen:
                        continue
                    seen.add(key)
                    ok = r.counts[i] <= a.counts[i]
                    note = (f"the table of all adverse events (page {a.page}) counts {a.counts[i]} people with "
                            f"this event (column {i + 1})")
                    out.append(Finding(r.page, "severe_vs_any", r.quote[:200], str(r.counts[i]), str(a.counts[i]),
                                       "consistent" if ok else "impossible", note, *r.spans[i]))
    return out
