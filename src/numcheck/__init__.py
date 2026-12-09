"""
numcheck: find numbers in clinical trial reports that cannot be right, without the data.

    from numcheck import check, document
    findings = check(document.read("report.pdf"))
    for f in findings:
        if f.flagged:
            print(f.page, f.check, f.verdict, f.printed, f.note)

Every check recomputes a printed number from other numbers printed in the same
document: a percentage from its count and denominator, a column of categories
from its total, a p value from a test statistic, a number in the text from the
table it was copied from. Nothing is estimated, and no data are needed.
"""

from __future__ import annotations

from numcheck import ae_tables, checks, cross_table, denominator, document, second_reader, text_vs_table
from numcheck.finding import CONFIDENCE, FLAGGED, VERDICTS, Finding

__version__ = "0.2.0"
__all__ = ["check", "summary", "Finding", "VERDICTS", "FLAGGED", "CONFIDENCE", "CHECKS", "document"]

CHECKS = {
    "fraction": "k of n (p%): percentage against count and denominator",
    "table_cell": "table cell k (p) against the N of its column",
    "category_sum": "categories adding up to 100 % cannot hold more people than N",
    "column_partition": "categories adding up to 100 % share one denominator",
    "row_total": "a Total column is the sum of the group columns",
    "subgroup_mean": "the mean of a whole group lies between the means of its subgroups",
    "grim_percent": "x.y% of patients is reachable with a group size of the document (GRIM)",
    "text_denominator": "k (p%) in the text against the denominator of the sentence, or any denominator (GRIM)",
    "text_vs_table": "k (p%) in the text against the same row in a table",
    "subgroup_vs_baseline": "size of a subgroup against the same category in the baseline table",
    "severe_vs_any": "people with a severe, serious or treatment-stopping event against all people with the same event",
    "two_group_test": "p value of two proportions against Fisher's exact and chi-square tests",
    "test_statistic": "p value against t, F, chi-square or z statistic (like statcheck)",
    "ci_p": "estimate, 95% CI and p value against each other",
}


def check(pages: dict[int, str]) -> list[Finding]:
    """All checks over a document given as {page number: text}."""
    prepared = document.prepare(pages)
    flat = {n: document.normalize(t) for n, t in prepared.items()}
    all_headers = [x for t in flat.values() for x in checks.header_counts(t)]
    distinct = list(dict.fromkeys(all_headers))
    arms = (distinct[0], distinct[1]) if len(distinct) == 2 else None
    denominators = sorted(set(checks.total_counts(flat)) | set(all_headers) | ({sum(arms)} if arms else set()))
    out: list[Finding] = []
    header: list[int] = []                             # the table header continued from the page before
    for n, t in flat.items():
        # Cells before the first "N = ..." on a page continue the table of the page before (at most one
        # continuation page); from the first N on, all N's of the page count, as before. A single
        # "N = 103" also ends the continuation: it is the header of a new one-arm table, whose cells
        # must not be read against the N's of the page before.
        page_header = checks.header_counts(t)
        first = checks.first_header(t) if page_header else len(t)
        # The continued part is read alone, the page as a whole as before; for a cell read twice the
        # first reading is kept (see below).
        parts = [(t[:first] + " " * (len(t) - first), header), (t, page_header)]
        for part, h in parts:
            if len(h) < 2:
                continue
            out += checks.table_cells(n, part, h)
            out += checks.table_cells_spanned(n, part, h)
            out += checks.category_sums(n, part, h)
            out += checks.row_totals(n, part, h)
            out += checks.subgroup_means(n, part, h)
        out += checks.one_arm_cells(n, t, page_header)
        if not page_header:
            # Tables that give their Ns only as a row "N 111 110": each such row heads the
            # cells up to the next one.
            for start, end, h in checks.n_rows(t):
                part = " " * start + t[start:end] + " " * (len(t) - end)
                if len(h) >= 2:
                    out += checks.table_cells(n, part, h, n_row=True)
                else:
                    out += checks.one_arm_cells(n, part, h, start)
        out += checks.fractions(n, t)
        out += checks.column_partitions(n, t)
        out += checks.grim_percents(n, t, denominators)
        out += checks.two_group_tests(n, t, arms)
        out += checks.test_statistics(n, t)
        out += checks.ci_p_values(n, t)
        # What continues on the next page are the N's from the first multi-column header on: a single
        # "N = 30" of a one-arm table before it does not belong to the table that continues.
        groups = checks.header_groups(t)
        header = checks.header_counts(t[groups[0][0]:]) if groups else (page_header if len(page_header) >= 2 else [])
    out += text_vs_table.check(prepared)
    out += denominator.check(prepared)
    out += cross_table.check(prepared)
    out += ae_tables.check(prepared)
    # Two table checks can read the same cell; keep the first reading.
    seen, unique = set(), []
    for f in out:
        key = (f.page, f.check, f.start, f.printed) if f.start >= 0 else None
        if key is None or key not in seen:
            unique.append(f)
            if key:
                seen.add(key)
    checks.unbacked_denominators(unique)
    return unique


def summary(findings: list[Finding]) -> dict[str, dict[str, int]]:
    """Counts per check and verdict."""
    out: dict[str, dict[str, int]] = {}
    for f in findings:
        out.setdefault(f.check, {}).setdefault(f.verdict, 0)
        out[f.check][f.verdict] += 1
    return out
