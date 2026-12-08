"""
One self-contained HTML file with the findings of one or more documents.

The file has no scripts, web fonts, images or links to other sites, so it can
be opened offline and passed around inside a company like any other document.
Quiet, almost monochrome look: grey page, a dark stage per document, white
cards, plain words instead of identifiers.

The report is written in German or English. By default the language follows
the documents: German when most pages use German number notation ("19,4 %").
In a German report the quotes show the text as printed (decimal comma) and
the numbers use German notation. Page numbers are the ones printed in the
header or footer ("Seite 219 von 611") where the document has them, with the
PDF page next to them when the two differ.
"""

from __future__ import annotations

import hashlib
import html
import re
from pathlib import Path

from numcheck import CHECKS, CONFIDENCE, summary
from numcheck.document import prepare, printed_page_numbers, readable, with_lines
from numcheck.number_format import _EN_DECIMAL, is_german

_E = html.escape
_RANK = {"high": 0, "medium": 1, "low": 2, "": 3}

# Plain names for the reader; the identifiers stay in CSV and JSON.
LABELS = {
    "en": {
        "fraction": "Percentage", "table_cell": "Table cell", "category_sum": "Categories",
        "column_partition": "Column", "row_total": "Row total", "subgroup_mean": "Mean",
        "grim_percent": "Percentage", "text_denominator": "Percentage in text",
        "text_vs_table": "Text and table", "two_group_test": "p value", "test_statistic": "p value",
        "ci_p": "Confidence interval", "subgroup_vs_baseline": "Subgroup size", "severe_vs_any": "Adverse events",
    },
    "de": {
        "fraction": "Prozentwert", "table_cell": "Tabellenzelle", "category_sum": "Kategorien",
        "column_partition": "Spalte", "row_total": "Zeilensumme", "subgroup_mean": "Mittelwert",
        "grim_percent": "Prozentwert", "text_denominator": "Prozentwert im Text",
        "text_vs_table": "Text und Tabelle", "two_group_test": "p-Wert", "test_statistic": "p-Wert",
        "ci_p": "Konfidenzintervall", "subgroup_vs_baseline": "Subgruppengröße", "severe_vs_any": "Unerwünschte Ereignisse",
    },
}
VERDICT_WORDS = {
    "en": {"impossible": "Cannot be right", "inconsistent": "Does not add up", "truncated": "Truncated, not rounded"},
    "de": {"impossible": "Kann nicht stimmen", "inconsistent": "Geht nicht auf",
           "truncated": "Abgeschnitten statt gerundet"},
}
CERTAINTY = {
    "en": {"high": ("High certainty", 3), "medium": ("Worth a check", 2), "low": ("Often harmless", 1)},
    "de": {"high": ("Sehr sicher", 3), "medium": ("Prüfen lohnt", 2), "low": ("Oft harmlos", 1)},
}
CONFIDENCE_DE = {
    "high": "Die widersprüchlichen Zahlen stehen direkt beieinander; das lässt sich in Sekunden nachprüfen.",
    "medium": "Hängt davon ab, wie eine Tabelle gelesen wurde, oder vom Runden eines schon gerundeten Werts; "
              "Tabelle ansehen.",
    "low": "Eine Rundungskonvention oder eine Gruppengröße, die das Dokument nicht nennt; oft harmlos.",
}
CHECKS_DE = {
    "fraction": "k von n (p %): Prozentwert gegen Anzahl und Nenner",
    "table_cell": "Tabellenzelle k (p) gegen das N ihrer Spalte",
    "category_sum": "Kategorien, die zusammen 100 % ergeben, können nicht mehr Personen enthalten als N",
    "column_partition": "Kategorien, die zusammen 100 % ergeben, haben einen gemeinsamen Nenner",
    "row_total": "eine Gesamtspalte ist die Summe der Gruppenspalten",
    "subgroup_mean": "der Mittelwert einer Gruppe liegt zwischen den Mittelwerten ihrer Untergruppen",
    "grim_percent": "x,y % der Patienten ist mit einer Gruppengröße des Dokuments erreichbar (GRIM)",
    "text_denominator": "k (p %) im Text gegen den Nenner des Satzes oder irgendeinen Nenner (GRIM)",
    "text_vs_table": "k (p %) im Text gegen dieselbe Zeile einer Tabelle",
    "two_group_test": "p-Wert zweier Anteile gegen exakten Fisher-Test und Chi-Quadrat-Test",
    "test_statistic": "p-Wert gegen t-, F-, Chi-Quadrat- oder z-Statistik (wie statcheck)",
    "ci_p": "Schätzer, 95-%-Konfidenzintervall und p-Wert gegeneinander",
    "subgroup_vs_baseline": "Größe einer Subgruppe gegen dieselbe Kategorie in der Tabelle der Patientencharakteristika",
    "severe_vs_any": "Personen mit schwerem, schwerwiegendem oder zum Abbruch führendem Ereignis gegen alle Personen mit "
                     "demselben Ereignis",
}
TEXT = {
    "en": {
        "lang": "en", "chip": "Number check", "documents": "documents",
        "head0": "Every number <em>adds up.</em>", "head1": "One number <em>to look at.</em>",
        "headn": "{n} numbers <em>to look at.</em>",
        "lead": "{n} numbers were recomputed from other numbers in the same {doc}. ",
        "doc1": "document", "docn": "documents",
        "rest_flag": "Everything else matches.", "rest_clean": "None of them contradicts the others.",
        "of": "of", "clean": "Every checked number matches the other numbers in this document.",
        "checked": "Checked", "page": "Page", "pdf_page": "PDF page",
        "printed": "Printed {p}", "recomputed": ", recomputed {c}.", "matches": "Matches",
        "printed_ok": "Printed {p}, matches.", "second": "Second reader {s}",
        "agrees": "agrees", "disagrees": "disagrees",
        "how": "How to read this", "h2": "A flag is a place to look, <em>not a verdict.</em>",
        "h2lead": "The number cannot be reproduced from the other numbers printed in the document. "
                  "There may be a reason the document does not show.",
        "certainty": "Certainty", "made": "How this report was made",
        "ticks": ["Ran on this computer. Nothing was sent anywhere.",
                  "No language model. Every check is a fixed calculation.",
                  "The same file and version always give the same result.",
                  "The SHA-256 under each document identifies the exact file that was checked."],
        "pages_note": "Page numbers are the ones printed in the document; the PDF page is added where it differs.",
        "what": "What was recomputed",
    },
    "de": {
        "lang": "de", "chip": "Zahlenprüfung", "documents": "Dokumente",
        "head0": "Jede Zahl <em>geht auf.</em>", "head1": "Eine Zahl <em>zum Ansehen.</em>",
        "headn": "{n} Zahlen <em>zum Ansehen.</em>",
        "lead": "{n} Zahlen wurden aus anderen Zahlen {doc} nachgerechnet. ",
        "doc1": "desselben Dokuments", "docn": "derselben Dokumente",
        "rest_flag": "Alles andere stimmt.", "rest_clean": "Keine widerspricht den anderen.",
        "of": "von", "clean": "Jede geprüfte Zahl passt zu den anderen Zahlen in diesem Dokument.",
        "checked": "Geprüft", "page": "Seite", "pdf_page": "PDF-Seite",
        "printed": "Gedruckt {p}", "recomputed": ", nachgerechnet {c}.", "matches": "Stimmt",
        "printed_ok": "Gedruckt {p}, stimmt.", "second": "Zweitleser {s}",
        "agrees": "stimmt zu", "disagrees": "widerspricht",
        "how": "So ist das zu lesen", "h2": "Ein Hinweis ist eine Stelle zum Ansehen, <em>kein Urteil.</em>",
        "h2lead": "Die Zahl lässt sich aus den anderen Zahlen im Dokument nicht nachrechnen. "
                  "Es kann einen Grund geben, den das Dokument nicht nennt.",
        "certainty": "Sicherheit", "made": "Wie dieser Bericht entstand",
        "ticks": ["Lief auf diesem Rechner. Nichts wurde irgendwohin geschickt.",
                  "Kein Sprachmodell. Jede Prüfung ist eine feste Rechnung.",
                  "Dieselbe Datei und Version ergeben immer dasselbe Ergebnis.",
                  "Die SHA-256 unter jedem Dokument kennzeichnet genau die geprüfte Datei."],
        "pages_note": "Seitenzahlen wie im Dokument gedruckt; die PDF-Seite steht dabei, wo sie abweicht.",
        "what": "Was nachgerechnet wurde",
    },
}

# German wording of the notes the checks write (numcheck.checks, denominator, text_vs_table).
# Applied in order; a note no pattern matches stays in English.
_NOTES_DE = [
    (r"no denominator up to (\S+) gives this with (\S+)", r"kein Nenner bis \1 ergibt diesen Wert mit \2"),
    (r"(\S+) gives (\S+); (\S+) would need a denominator of (\S+), less than half of N=(\S+)",
     r"\1 ergibt \2; \3 bräuchte den Nenner \4, weniger als die Hälfte von N = \5"),
    (r"(\S+) gives (\S+), the row prints n = (\S+); (\S+) fits (\S+)",
     r"\1 ergibt \2, die Zeile nennt n = \3; \4 passt zu \5"),
    (r"(\S+) only when truncated", r"\1 nur beim Abschneiden statt Runden"),
    (r"row prints n = (\S+)", r"Zeile nennt n = \1"),
    (r"\(row has its own n, column (\d+)\)", r"(Zeile mit eigenem n, Spalte \1)"),
    (r"\(column (\d+), N covers (\d+) columns\)", r"(Spalte \1, N gilt für \2 Spalten)"),
    (r"(\S+) instead of /(\S+)", r"\1 statt /\2"),
    (r"\(column (\d+)\)", r"(Spalte \1)"),
    (r"\(count split in the PDF text: (\"[^\"]*\")\)", r"(Anzahl im PDF-Text getrennt: \1)"),
    (r"the (\d+) categories of column (\d+) add up to 100 %, their counts to (\S+)",
     r"die \1 Kategorien von Spalte \2 ergeben 100 %, ihre Anzahlen \3"),
    (r"; the percentages were forced to add up to exactly 100, correctly rounded they would not",
     r"; die Prozentwerte wurden auf genau 100 gebracht, korrekt gerundet ergäben sie das nicht"),
    (r"the categories of column (\d+) add up to (\S+) people, more than N = (\S+) in the table header",
     r"die Kategorien von Spalte \1 ergeben \2 Personen, mehr als N = \3 im Tabellenkopf"),
    (r"the percentages of the list add up to 100, the counts to (\S+)",
     r"die Prozentwerte der Aufzählung ergeben 100, die Anzahlen \1"),
    (r"the groups add up to (\S+), the Total column shows (\S+) \((\d+) of (\d+) rows add up\)",
     r"die Gruppen ergeben \1, die Gesamtspalte zeigt \2 (\3 von \4 Zeilen gehen auf)"),
    (r"the estimate lies outside its confidence interval", r"der Schätzer liegt außerhalb seines Konfidenzintervalls"),
    (r"the 95% confidence interval excludes the null value, but the p value is not significant",
     r"das 95-%-Konfidenzintervall schließt den Nullwert aus, der p-Wert ist aber nicht signifikant"),
    (r"the p value is significant, but the 95% confidence interval contains the null value",
     r"der p-Wert ist signifikant, das 95-%-Konfidenzintervall enthält aber den Nullwert"),
    (r"(\S+) \((\S+) %\): no number of people gives this value when rounded",
     r"\1 (\2 %): keine Personenzahl ergibt gerundet diesen Wert"),
    (r", truncated with (\S+)", r", abgeschnitten mit \1"),
    (r"not reachable with any of the group sizes (.*)", r"mit keiner Gruppengröße des Dokuments erreichbar (\1)"),
    (r"no common test for two proportions gives this p value",
     r"kein üblicher Test für zwei Anteile ergibt diesen p-Wert"),
    (r"; the chi-square statistic is (\S+), so the printed value is probably the statistic",
     r"; die Chi-Quadrat-Statistik ist \1, der gedruckte Wert ist wohl die Statistik"),
    (r" \((\S+) vs (\S+)\)$", r" (\1 gegen \2)"),
    (r"the subgroup means are (.*?); an overall mean is a weighted average of its subgroups and must lie between them",
     lambda m: "die Mittelwerte der Untergruppen sind " + m.group(1).replace(" and ", " und ")
     + "; ein Gesamtmittelwert ist ihr gewichtetes Mittel und muss dazwischen liegen"),
    (r"subgroup analyses \(page ([^)]*)\) use n = (\S+) for this group",
     r"die Subgruppenanalysen (Seite \1) verwenden n = \2 für diese Gruppe"),
    (r"same n as the subgroup analyses \(page ([^)]*)\)", r"gleiches n wie in den Subgruppenanalysen (Seite \1)"),
    (r"the table of all adverse events \(page (\S+)\) counts (\S+) people with this event",
     r"die Tabelle aller unerwünschten Ereignisse (Seite \1) zählt \2 Personen mit diesem Ereignis"),
    (r"same percentage, different count", r"gleicher Prozentwert, andere Anzahl"),
    (r"same count, different percentage", r"gleiche Anzahl, anderer Prozentwert"),
    (r"different percentage; (\S+) % belongs to (\S+) in this row",
     r"anderer Prozentwert; \1 % gehört in dieser Zeile zu \2"),
    (r"different percentage; (\S+) % appears in the row ", r"anderer Prozentwert; \1 % steht in der Zeile "),
]
_TABLE_PAGE = re.compile(r"the table on page (\d+) shows (\S+) \(([^)]*)\) in the row ")
# A number with a decimal point or thousands commas, as the checks print it
_EN_NUMBER = re.compile(r"(?<![\w.,])\d+(?:[.,]\d+)+(?![\w])")

_CSS = """
:root{color-scheme:light;--ink:#000;--text:#202020;--soft:#585858;--muted:#8c8c8c;--line:#e8e8e8;
--panel:#f2f2f2;--stage:#121417;
--sans:"PP Neue Montreal","Neue Montreal","Helvetica Neue",Helvetica,Arial,sans-serif;
--serif:"Times New Roman",Times,Georgia,serif}
*{box-sizing:border-box}
body{margin:0;background:linear-gradient(#fafafa 0,#f4f4f4 600px,#ededed 100%);color:var(--text);font:16px/1.55 var(--sans);
-webkit-font-smoothing:antialiased}
.wrap{max-width:1200px;margin:0 auto;padding:0 20px}
p{margin:0}
h1,h2{font-family:var(--sans);font-weight:500;color:var(--ink);letter-spacing:-.035em;margin:0;text-wrap:balance}
h1{font-size:clamp(2.4rem,5.6vw,4.2rem);line-height:1.02}
h2{font-size:clamp(1.8rem,3.8vw,2.8rem);line-height:1.05}
em{font-style:italic;font-family:var(--serif);font-weight:400;letter-spacing:-.01em}
.nav{padding:12px 0}
.bar{display:flex;align-items:center;justify-content:space-between;background:rgba(255,255,255,.9);border:1px solid var(--line);
border-radius:14px;padding:8px 8px 8px 16px;max-width:1240px;margin:0 auto}
.logo{display:flex;align-items:center;gap:9px;font:400 1.6rem/1 var(--serif);color:var(--ink);letter-spacing:-.02em}
.logo i{width:22px;height:22px;background:#000;border-radius:4px;display:inline-grid;place-items:center}
.logo i::after{content:"";width:9px;height:2px;background:#fff;box-shadow:0 -4px 0 #fff,0 4px 0 #fff}
.btn{background:#202020;color:#fff;border-radius:999px;padding:8px 15px;font-size:.88rem}
.chip{display:inline-flex;align-items:center;gap:7px;background:#fff;border:1px solid var(--line);border-radius:8px;
padding:4px 9px;font-size:.78rem;color:var(--text)}
.chip::before{content:"";width:13px;height:13px;border-radius:3px;background:#202020;flex:none}
.chip.plain::before{display:none}
.hero{text-align:center;padding:84px 0 56px;display:grid;gap:20px;justify-items:center}
.lead{max-width:34rem;font-size:1.06rem;color:var(--text)}
.file{font-size:.82rem;color:var(--muted);overflow-wrap:anywhere}
.stage{background:radial-gradient(ellipse at 50% 35%,#2b2f36 0%,#1a1c20 45%,var(--stage) 75%);border-radius:24px;
padding:clamp(18px,5vw,64px) clamp(12px,4vw,48px);display:grid;gap:18px;justify-items:center}
.card{width:100%;max-width:620px;background:#fafafa;border-radius:16px;padding:18px;display:grid;gap:14px;
box-shadow:0 30px 60px -34px rgba(0,0,0,.7);break-inside:avoid}
.top{display:flex;justify-content:space-between;align-items:center;gap:10px;font-size:.84rem;color:var(--soft)}
.top b{color:var(--ink);font-weight:500}
.quote{background:#ececec;border-radius:12px;padding:12px 14px;font-size:.9rem;color:#333;overflow-wrap:anywhere}
.quote b{color:#000;font-weight:600;background:#fff;border-radius:4px;padding:0 4px;box-shadow:0 0 0 1px #d6d6d6}
.say{font-size:1.02rem;color:var(--ink)}
.why{font-size:.88rem;color:var(--soft)}
.foot{display:flex;gap:8px;flex-wrap:wrap;align-items:center}
.dots{display:inline-flex;gap:3px;margin-right:2px}.dots s{width:6px;height:6px;border-radius:50%;background:#cfcfcf}
.dots s.on{background:#202020}
.clean{color:#fff;opacity:.8;padding:20px;text-align:center}
.small{font-size:.8rem;color:#9a9a9a;text-align:center}
.sec{padding:110px 0 40px;display:grid;gap:18px;justify-items:center;text-align:center}
.panel{background:linear-gradient(160deg,#f7f7f7,#e4e4e4);border-radius:20px;padding:clamp(18px,4vw,40px);
display:grid;grid-template-columns:1fr 1fr;gap:18px;text-align:left;width:100%;max-width:1000px;margin-top:20px}
.box{background:#fafafa;border-radius:14px;padding:18px;display:grid;gap:12px;align-content:start}
.box h3{margin:0;font-weight:500;font-size:1rem;color:var(--ink)}
.ticks{list-style:none;margin:0;padding:0;display:grid;gap:10px;font-size:.9rem}
.ticks li{display:flex;gap:10px;align-items:baseline}
.ticks li::before{content:"";width:10px;height:5px;border-left:1.5px solid #202020;border-bottom:1.5px solid #202020;
transform:rotate(-45deg) translateY(-3px);flex:none}
.rows{display:grid;gap:10px;font-size:.9rem}.rows div{display:grid;gap:2px}.rows b{font-weight:500;color:var(--ink)}
.rows span{color:var(--soft)}
footer{padding:60px 0 36px;font-size:.8rem;color:var(--muted);text-align:center}
@media (max-width:760px){.panel{grid-template-columns:1fr}.hero{padding:56px 0 40px}.sec{padding-top:72px}}
@media print{body{background:#fff}.stage{background:none;padding:0}.card{box-shadow:none;border:1px solid var(--line)}}
"""


def german_number(s: str) -> str:
    """'29.6' -> '29,6', '1,146' -> '1.146', also inside a longer text."""
    return _EN_NUMBER.sub(lambda m: m.group().translate(str.maketrans(".,", ",.")), s)


def german_value(s: str) -> str:
    """A printed or computed value in German notation: 'HR 0.81 (0.67 to 0.79), P = 0.022'
    -> 'HR 0,81 [0,67; 0,79], p = 0,022'; '1.2 to 3.4' -> '1,2 bis 3,4'."""
    s = german_number(s)
    s = re.sub(r"\(([^()]*?) to ([^()]*?)\)", r"[\1; \2]", s)
    s = re.sub(r"\bP ([=<>≤≥])", r"p \1", s)
    return s.replace(" to ", " bis ")


class _Doc:
    """What the report needs to know about one document beyond its findings."""

    def __init__(self, raw: dict[int, str] | None):
        raw = raw or {}
        self.printed_page = printed_page_numbers(raw)
        self.original = {n: with_lines(readable(t)) for n, t in raw.items()}
        self.german = {n: is_german(t) for n, t in self.original.items()}
        self.prepared = prepare(raw) if raw else {}

    def page(self, n: int, t: dict) -> tuple[str, str]:
        """Printed page number and, if it differs, the PDF page."""
        printed = self.printed_page.get(n)
        if printed is None or printed == str(n):
            return str(printed or n), ""
        return printed, f"{t['pdf_page']} {n}"


def _sha256(path: Path) -> str:
    try:
        return hashlib.sha256(path.read_bytes()).hexdigest()
    except OSError:
        return ""


def _quote(f, doc: _Doc, de: bool) -> str:
    """The quote as printed, with the printed value marked. In German pages the original text is shown,
    which has the same length as the text the checks read (numcheck.document.prepare)."""
    q, start, end = f.quote, f.start, f.end
    prepared = doc.prepared.get(f.page, "")
    original = doc.original.get(f.page, "")
    pos = -1
    if prepared and len(prepared) == len(original):
        # the occurrence of the quote that contains the printed value
        i = prepared.find(q)
        while i >= 0:
            if start < 0 or i <= start < i + len(q):
                pos = i
                break
            i = prepared.find(q, i + 1)
    if pos >= 0 and doc.german.get(f.page):
        q = original[pos:pos + len(q)]
    elif de:
        q = german_number(q)
    cut = max(0, len(q) - 300)
    if pos >= 0 and 0 <= start and pos + cut <= start and end <= pos + len(q):
        a, b = start - pos, end - pos
        return _E(q[cut:a]) + "<b>" + _E(q[a:b]) + "</b>" + _E(q[b:])
    q = q[cut:]
    printed = german_number(f.printed) if de else f.printed
    i = q.rfind(printed) if printed else -1
    if i < 0:
        return _E(q)
    return _E(q[:i]) + "<b>" + _E(printed) + "</b>" + _E(q[i + len(printed):])


def note_text(note: str, lang: str, page_label=lambda n: n) -> str:
    """A finding's note in the language of the report. page_label turns a PDF page into the printed one."""
    if lang == "de":
        note = _TABLE_PAGE.sub(lambda m: f"die Tabelle auf Seite {page_label(int(m.group(1)))} zeigt "
                                         f"{m.group(2)} ({m.group(3)}) in der Zeile ", note)
        for pattern, repl in _NOTES_DE:
            note = re.sub(pattern, repl, note)
        return german_number(note)
    return _TABLE_PAGE.sub(lambda m: f"the table on page {page_label(int(m.group(1)))} shows "
                                     f"{m.group(2)} ({m.group(3)}) in the row ", note)


def _dots(level: str, lang: str) -> str:
    n = CERTAINTY[lang].get(level, ("", 0))[1]
    return '<span class="dots">' + "".join(f'<s class="{"on" if k < n else ""}"></s>' for k in range(3)) + "</span>"


def _card(f, doc: _Doc, lang: str) -> str:
    t = TEXT[lang]
    de = lang == "de"
    num = german_value if de else (lambda s: s)
    kind = LABELS[lang].get(f.check, f.check)
    if f.flagged:
        say = t["printed"].format(p=_E(num(f.printed)))
        if f.computed not in ("", "-"):
            say += t["recomputed"].format(c=_E(num(f.computed)))
        else:
            say += "."
        head = VERDICT_WORDS[lang].get(f.verdict, f.verdict)
        sure, _ = CERTAINTY[lang].get(f.confidence, ("", 0))
        chips = f'<span class="chip plain">{_dots(f.confidence, lang)}{_E(sure)}</span>'
    else:
        say = t["printed_ok"].format(p=_E(num(f.printed)))
        head = t["matches"]
        chips = ""
    chips += f'<span class="chip plain">{_E(kind)}</span>'
    if f.second_reader:
        chips += f'<span class="chip plain">{_E(t["second"].format(s=t.get(f.second_reader, f.second_reader)))}</span>'
    label = lambda n: doc.page(n, t)[0]
    why = f'<p class="why">{_E(note_text(f.note, lang, label))}</p>' if f.note else ""
    printed, pdf = doc.page(f.page, t)
    pdf = f' <span style="color:var(--muted)">· {_E(pdf)}</span>' if pdf else ""
    return (f'<div class="card"><div class="top"><span><b>{t["page"]} {_E(printed)}</b>{pdf}</span>'
            f'<span>{_E(head)}</span></div>'
            f'<div class="quote">…{_quote(f, doc, de)}</div><p class="say">{say}</p>{why}'
            f'<div class="foot">{chips}</div></div>')


def _count(n: int, lang: str) -> str:
    s = f"{n:,}"
    return s.replace(",", ".") if lang == "de" else s


def choose_language(pages: dict, lang: str = "auto") -> str:
    """'de' when more pages use German number notation than English, else 'en'.
    Pages with hardly any decimals (plain text) do not count."""
    if lang in ("de", "en"):
        return lang
    de = en = 0
    for raw in pages.values():
        for text in (raw or {}).values():
            if is_german(text):
                de += 1
            elif len(_EN_DECIMAL.findall(text)) >= 3:
                en += 1
    return "de" if de > en else "en"


def write(out: Path, results: dict, checked: dict, pages: dict | None = None, lang: str = "auto") -> None:
    """results: {file: findings to show}; checked: {file: all findings of that file};
    pages: {file: pages as numcheck.document.read returns them}, for printed page numbers and quotes as printed;
    lang: 'de', 'en' or 'auto'."""
    pages = pages or {}
    lang = choose_language(pages, lang)
    t = TEXT[lang]
    n_docs = len(checked)
    n_numbers = sum(len(fs) for fs in checked.values())
    n_flag = sum(f.flagged for fs in checked.values() for f in fs)
    names = [Path(p).name for p in checked]

    if n_flag == 0:
        headline = t["head0"]
    elif n_flag == 1:
        headline = t["head1"]
    else:
        headline = t["headn"].format(n=_count(n_flag, lang))
    lead = (t["lead"].format(n=_count(n_numbers, lang), doc=t["doc1"] if n_docs == 1 else t["docn"])
            + (t["rest_flag"] if n_flag else t["rest_clean"]))
    any_printed = False
    title = names[0] if n_docs == 1 else f"{n_docs} {t['documents']}"

    parts = [f'<!DOCTYPE html><html lang="{t["lang"]}"><head><meta charset="utf-8">'
             f'<meta name="viewport" content="width=device-width,initial-scale=1">'
             f"<title>numcheck · {_E(title)}</title>"
             f"<style>{_CSS}</style></head><body>",
             '<div class="nav"><div class="wrap"><div class="bar"><span class="logo"><i></i>numcheck</span>'
             '</div></div></div>',
             f'<div class="wrap"><section class="hero"><span class="chip">{t["chip"]}</span>'
             f"<h1>{headline}</h1><p class=\"lead\">{lead}</p></section>"]

    for name, shown in results.items():
        allf = checked[name]
        p = Path(name)
        doc = _Doc(pages.get(name))
        any_printed |= bool(doc.printed_page)
        nf = sum(f.flagged for f in allf)
        parts.append('<div class="stage">')
        if n_docs > 1:
            parts.append(f'<p class="small" style="color:#cfcfcf">{_E(p.name)} · {_count(nf, lang)} {t["of"]} '
                         f'{_count(len(allf), lang)}</p>')
        cards = sorted(shown, key=lambda f: (_RANK[f.confidence if f.flagged else ""], f.page, f.start))
        if not nf:
            parts.append(f'<p class="clean">{t["clean"]}</p>')
        parts += [_card(f, doc, lang) for f in cards]
        counts = summary(allf)
        if counts:
            per = {}
            for c, v in counts.items():
                k = LABELS[lang].get(c, c)
                per[k] = per.get(k, 0) + sum(v.values())
            items = sorted(per.items(), key=lambda kv: -kv[1])
            parts.append(f'<p class="small">{t["checked"]}: ' + ", ".join(
                f"{_E(k if lang == 'de' else k.lower())} {_count(n, lang)}" for k, n in items) + "</p>")
        parts.append(f'<p class="small">SHA-256 {_sha256(p)}</p></div>')

    conf = CONFIDENCE_DE if lang == "de" else CONFIDENCE
    rows = "".join(f"<div><b>{_dots(k, lang)} {_E(CERTAINTY[lang][k][0])}</b><span>{_E(v)}</span></div>"
                   for k, v in conf.items())
    descr = CHECKS_DE if lang == "de" else CHECKS
    checks = "".join(f"<li>{_E(LABELS[lang].get(k, k))}: {_E(v)}</li>" for k, v in descr.items())
    ticks = t["ticks"] + ([t["pages_note"]] if any_printed else [])
    parts += [f'<section class="sec"><span class="chip">{t["how"]}</span>',
              f"<h2>{t['h2']}</h2>",
              f'<p class="lead">{t["h2lead"]}</p>',
              '<div class="panel">',
              f'<div class="box"><h3>{t["certainty"]}</h3><div class="rows">{rows}</div></div>',
              f'<div class="box"><h3>{t["made"]}</h3><ul class="ticks">'
              + "".join(f"<li>{_E(x)}</li>" for x in ticks) + "</ul></div>",
              f'<div class="box" style="grid-column:1/-1"><h3>{t["what"]}</h3><ul class="ticks">{checks}</ul></div>',
              "</div></section></div><div style=\"height:80px\"></div></body></html>"]
    out.write_text("\n".join(parts), encoding="utf-8")
