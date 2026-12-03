"""
One self-contained HTML file with the findings of one or more documents.

The file has no scripts, web fonts, images or links to other sites, so it can
be opened offline and passed around inside a company like any other document.
Quiet, almost monochrome look: grey page, a dark stage per document, white
cards, plain words instead of identifiers.
"""

from __future__ import annotations

import datetime
import hashlib
import html
from pathlib import Path

from numcheck import CHECKS, CONFIDENCE, __version__, summary

_E = html.escape
_RANK = {"high": 0, "medium": 1, "low": 2, "": 3}

# Plain names for the reader; the identifiers stay in CSV and JSON.
LABELS = {
    "fraction": "Percentage",
    "table_cell": "Table cell",
    "category_sum": "Categories",
    "column_partition": "Column",
    "row_total": "Row total",
    "subgroup_mean": "Mean",
    "grim_percent": "Percentage",
    "text_denominator": "Percentage in text",
    "text_vs_table": "Text and table",
    "two_group_test": "p value",
    "test_statistic": "p value",
    "ci_p": "Confidence interval",
}
VERDICT_WORDS = {
    "impossible": "Cannot be right",
    "inconsistent": "Does not add up",
    "truncated": "Truncated, not rounded",
}
CERTAINTY = {
    "high": ("High certainty", 3),
    "medium": ("Worth a check", 2),
    "low": ("Often harmless", 1),
}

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


def _sha256(path: Path) -> str:
    try:
        return hashlib.sha256(path.read_bytes()).hexdigest()
    except OSError:
        return ""


def _quote(f) -> str:
    q = f.quote[-300:]
    i = q.rfind(f.printed) if f.printed else -1
    if i < 0:
        return _E(q)
    return _E(q[:i]) + "<b>" + _E(f.printed) + "</b>" + _E(q[i + len(f.printed):])


def _dots(level: str) -> str:
    n = CERTAINTY.get(level, ("", 0))[1]
    return '<span class="dots">' + "".join(f'<s class="{"on" if k < n else ""}"></s>' for k in range(3)) + "</span>"


def _card(f) -> str:
    kind = LABELS.get(f.check, f.check)
    if f.flagged:
        say = f"Printed {_E(f.printed)}"
        say += f", recomputed {_E(f.computed)}." if f.computed not in ("", "-") else "."
        head = VERDICT_WORDS.get(f.verdict, f.verdict)
        sure, _ = CERTAINTY.get(f.confidence, ("", 0))
        chips = f'<span class="chip plain">{_dots(f.confidence)}{_E(sure)}</span>'
    else:
        say = f"Printed {_E(f.printed)}, matches."
        head = "Matches"
        chips = ""
    chips += f'<span class="chip plain">{_E(kind)}</span>'
    if f.second_reader:
        chips += f'<span class="chip plain">Second reader {_E(f.second_reader)}</span>'
    why = f'<p class="why">{_E(f.note)}</p>' if f.note else ""
    return (f'<div class="card"><div class="top"><span><b>Page {f.page}</b></span><span>{_E(head)}</span></div>'
            f'<div class="quote">…{_quote(f)}</div><p class="say">{say}</p>{why}'
            f'<div class="foot">{chips}</div></div>')


def write(out: Path, results: dict, checked: dict) -> None:
    """results: {file: findings to show}; checked: {file: all findings of that file}."""
    now = datetime.datetime.now().astimezone().strftime("%d %b %Y, %H:%M")
    n_docs = len(checked)
    n_numbers = sum(len(fs) for fs in checked.values())
    n_flag = sum(f.flagged for fs in checked.values() for f in fs)
    names = [Path(p).name for p in checked]

    if n_flag == 0:
        headline = "Every number <em>adds up.</em>"
    elif n_flag == 1:
        headline = "One number <em>to look at.</em>"
    else:
        headline = f"{n_flag} numbers <em>to look at.</em>"
    lead = (f"{n_numbers:,} numbers were recomputed from other numbers in the same "
            f"{'document' if n_docs == 1 else 'documents'}. "
            + ("Everything else matches." if n_flag else "None of them contradicts the others."))

    parts = [f'<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">'
             f'<meta name="viewport" content="width=device-width,initial-scale=1">'
             f"<title>numcheck · {_E(names[0] if n_docs == 1 else f'{n_docs} documents')}</title>"
             f"<style>{_CSS}</style></head><body>",
             '<div class="nav"><div class="wrap"><div class="bar"><span class="logo"><i></i>numcheck</span>'
             '<span class="btn">Local report</span></div></div></div>',
             '<div class="wrap"><section class="hero"><span class="chip">Number check</span>'
             f"<h1>{headline}</h1><p class=\"lead\">{lead}</p>"
             f'<p class="file">{_E(" · ".join(names))}</p></section>']

    for name, shown in results.items():
        allf = checked[name]
        p = Path(name)
        nf = sum(f.flagged for f in allf)
        parts.append('<div class="stage">')
        if n_docs > 1:
            parts.append(f'<p class="small" style="color:#cfcfcf">{_E(p.name)} · {nf} of {len(allf):,}</p>')
        cards = sorted(shown, key=lambda f: (_RANK[f.confidence if f.flagged else ""], f.page, f.start))
        if not nf:
            parts.append('<p class="clean">Every checked number matches the other numbers in this document.</p>')
        parts += [_card(f) for f in cards]
        counts = summary(allf)
        if counts:
            per = {}
            for c, v in counts.items():
                per[LABELS.get(c, c)] = per.get(LABELS.get(c, c), 0) + sum(v.values())
            parts.append('<p class="small">Checked: ' + ", ".join(
                f"{_E(k.lower())} {n:,}" for k, n in sorted(per.items(), key=lambda kv: -kv[1])) + "</p>")
        parts.append(f'<p class="small">SHA-256 {_sha256(p)}</p></div>')

    rows = "".join(f"<div><b>{_dots(k)} {_E(CERTAINTY[k][0])}</b><span>{_E(v)}</span></div>"
                   for k, v in CONFIDENCE.items())
    checks = "".join(f"<li>{_E(LABELS.get(k, k))}: {_E(v)}</li>" for k, v in CHECKS.items())
    parts += ['<section class="sec"><span class="chip">How to read this</span>',
              "<h2>A flag is a place to look, <em>not a verdict.</em></h2>",
              '<p class="lead">The number cannot be reproduced from the other numbers printed in the document. '
              "There may be a reason the document does not show.</p>",
              '<div class="panel">',
              f'<div class="box"><h3>Certainty</h3><div class="rows">{rows}</div></div>',
              '<div class="box"><h3>How this report was made</h3><ul class="ticks">'
              "<li>Ran on this computer. Nothing was sent anywhere.</li>"
              "<li>No language model. Every check is a fixed calculation.</li>"
              "<li>The same file and version always give the same result.</li>"
              "<li>The SHA-256 under each document identifies the exact file that was checked.</li>"
              "</ul></div>",
              f'<div class="box" style="grid-column:1/-1"><h3>What was recomputed</h3><ul class="ticks">{checks}</ul></div>',
              "</div></section></div>",
              f"<footer>numcheck {_E(__version__)} · {_E(now)} · MIT license</footer></body></html>"]
    out.write_text("\n".join(parts), encoding="utf-8")
