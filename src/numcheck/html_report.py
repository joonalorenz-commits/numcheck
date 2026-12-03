"""
One self-contained HTML file with the findings of one or more documents.

The file has no scripts, web fonts, images or links to other sites, so it can
be opened offline and passed around inside a company like any other document.
The look follows the TRACENUM demo page: light page, dark stage around each
document, white cards with the passage on the left and the calculation on the
right.
"""

from __future__ import annotations

import datetime
import hashlib
import html
from pathlib import Path

from numcheck import CHECKS, CONFIDENCE, VERDICTS, __version__, summary

_RANK = {"high": 0, "medium": 1, "low": 2, "": 3}
_E = html.escape

_CSS = """
:root{color-scheme:light;--bg:#fff;--band:#f3f3f2;--card:#f6f6f5;--ink:#202020;--text:#4d4d4d;--muted:#8a8a8a;
--line:#e6e6e4;--stage:#15171a;--blue:#2f6fde;--blue-soft:#e8effc;--good:#1e9e63;--good-soft:#e5f5ec;--bad:#d14334;
--bad-soft:#fcebe8;--warn:#b7791f;--warn-soft:#fdf3e1;--hl:#fff1b8;
--f-head:"Inter Tight","Helvetica Neue",Arial,sans-serif;--f-text:"Geist","Helvetica Neue",Arial,sans-serif;
--f-mono:"Geist Mono",ui-monospace,Menlo,Consolas,monospace}
*{box-sizing:border-box}
body{background:var(--bg);color:var(--text);font-family:var(--f-text);font-size:16px;line-height:1.55;margin:0}
.inner{max-width:1040px;margin:0 auto;padding:0 20px}
h1,h2,h3{font-family:var(--f-head);color:var(--ink);font-weight:500;letter-spacing:-.025em;margin:0}
h1{font-size:clamp(1.7rem,4.6vw,3rem);line-height:1.06;overflow-wrap:anywhere;max-width:100%}h2{font-size:1.6rem;line-height:1.1;overflow-wrap:anywhere}h3{font-size:1.05rem;letter-spacing:-.01em}
p{margin:0}.mono{font-family:var(--f-mono);font-variant-numeric:tabular-nums}
.nav{padding:14px 0}
.navbar{max-width:760px;margin:0 auto;display:flex;align-items:center;justify-content:space-between;gap:16px;
border:1px solid var(--line);border-radius:999px;padding:7px 8px 7px 18px;background:#fff}
.mark{font-family:var(--f-head);font-weight:600;color:var(--ink);letter-spacing:.04em;display:flex;align-items:center;gap:8px;font-size:.95rem}
.mark i{width:18px;height:18px;border-radius:5px;background:var(--ink);display:inline-grid;place-items:center}
.mark i::after{content:"";width:8px;height:2px;background:#fff;box-shadow:0 -4px 0 #fff,0 4px 0 #fff}
.tag{display:inline-flex;align-items:center;gap:6px;font-size:.78rem;color:var(--ink);border:1px solid var(--line);border-radius:999px;padding:4px 10px;background:#fff}
.hero{background:linear-gradient(#fafafa,var(--band));padding:48px 0 40px}
.hero .inner{display:grid;gap:16px;justify-items:center;text-align:center}
.kicker{font-size:.85rem;color:var(--muted)}
.sub{max-width:36rem;font-size:1.02rem}
.facts{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:22px;width:100%;max-width:760px;margin-top:12px;text-align:left}
.fact{border-left:2px solid var(--blue);padding-left:14px;display:grid;gap:2px}
.fact b{font-family:var(--f-head);font-weight:500;font-size:2.4rem;color:var(--ink);letter-spacing:-.03em;font-variant-numeric:tabular-nums;line-height:1.1}
.fact.bad{border-left-color:var(--bad)}.fact span{font-size:.9rem}
.doc-sec{padding:44px 0}
.dochead{display:grid;gap:6px;margin-bottom:18px}
.meta{font-size:.8rem;color:var(--muted);overflow-wrap:anywhere}
.stage{background:radial-gradient(ellipse at 50% 30%,#2a2e33 0%,var(--stage) 62%);border-radius:22px;padding:clamp(14px,3.5vw,36px);display:grid;gap:16px}
.app{max-width:860px;width:100%;margin:0 auto;background:#fff;border-radius:14px;overflow:hidden;box-shadow:0 30px 60px -30px rgba(0,0,0,.6);break-inside:avoid}
.appbar{display:flex;justify-content:space-between;align-items:center;gap:10px;padding:11px 16px;border-bottom:1px solid var(--line);font-size:.82rem;color:var(--muted);flex-wrap:wrap}
.appbar b{color:var(--ink);font-weight:500}
.panes{display:grid;grid-template-columns:1.25fr 1fr}
.pane{padding:14px 18px 16px;display:grid;gap:8px;align-content:start;min-width:0}
.pane+.pane{border-left:1px solid var(--line);background:#fbfbfa}
.plabel{font-size:.72rem;letter-spacing:.08em;text-transform:uppercase;color:var(--muted)}
.quote{font-size:.92rem;color:var(--ink);overflow-wrap:anywhere}
mark{background:var(--hl);color:inherit;border-radius:4px;padding:1px 4px;font-family:var(--f-mono);font-size:.92em}
.calc{font-family:var(--f-mono);font-size:.86rem;color:var(--ink);font-variant-numeric:tabular-nums;display:grid;gap:2px}
.calc .x{color:var(--bad)}.calc .ok{color:var(--good)}
.rtext{font-size:.88rem}
.result{border-top:1px solid var(--line);padding:11px 18px 13px;display:flex;gap:8px;align-items:center;flex-wrap:wrap}
.badge{font:500 .74rem var(--f-text);padding:3px 9px;border-radius:999px;background:var(--card);color:var(--text)}
.badge.high{background:var(--bad-soft);color:var(--bad)}.badge.medium{background:var(--warn-soft);color:var(--warn)}
.badge.low{background:var(--blue-soft);color:var(--blue)}.badge.ok{background:var(--good-soft);color:var(--good)}
.clean{background:#fff;border-radius:14px;padding:22px;text-align:center;color:var(--good);font-weight:500}
.percheck{font-size:.8rem;color:#9a9a9a;text-align:center}
.legend{background:var(--band);padding:56px 0}
.grid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:14px;margin-top:22px}
.cell{background:#fff;border:1px solid var(--line);border-radius:14px;padding:16px;display:grid;gap:8px;align-content:start}
.cell dl{margin:0;display:grid;gap:6px;font-size:.84rem}.cell dt{font:500 .76rem var(--f-mono);color:var(--blue)}.cell dd{margin:0}
footer{padding:24px 0 36px;border-top:1px solid var(--line);font-size:.8rem;color:var(--muted)}
@media (max-width:760px){.panes{grid-template-columns:1fr}.pane+.pane{border-left:0;border-top:1px solid var(--line)}
.facts,.grid{grid-template-columns:1fr}}
@media print{.stage{background:none;padding:0}.app{box-shadow:none;border:1px solid var(--line)}.hero,.legend{background:none}}
"""


def _sha256(path: Path) -> str:
    try:
        return hashlib.sha256(path.read_bytes()).hexdigest()
    except OSError:
        return ""


def _quote(f) -> str:
    q = f.quote[-320:]
    i = q.rfind(f.printed) if f.printed else -1
    if i < 0:
        return _E(q)
    return _E(q[:i]) + "<mark>" + _E(f.printed) + "</mark>" + _E(q[i + len(f.printed):])


def _card(f, name: str) -> str:
    level = f.confidence if f.flagged else "ok"
    computed = f.computed not in ("", "-")
    calc = f'<span>printed&nbsp;&nbsp;<span class="{"x" if f.flagged else "ok"}">{_E(f.printed)}</span></span>'
    if computed:
        calc += f'<span>computed&nbsp;<span class="ok">{_E(f.computed)}</span></span>'
    badges = f'<span class="badge {level}">{_E(f.verdict)}</span>'
    if f.flagged:
        badges += f'<span class="badge {level}">{_E(f.confidence)} confidence</span>'
    badges += f'<span class="badge">{_E(f.check)}</span>'
    if f.second_reader:
        badges += f'<span class="badge">second reader {_E(f.second_reader)}</span>'
    note = f'<p class="rtext">{_E(f.note)}</p>' if f.note else ""
    return (f'<div class="app"><div class="appbar"><span>Page <b>{f.page}</b> · {_E(name)}</span>'
            f'<span>{_E(VERDICTS.get(f.verdict, ""))}</span></div>'
            f'<div class="panes"><div class="pane"><div class="plabel">In the document</div>'
            f'<div class="quote">"…{_quote(f)}"</div></div>'
            f'<div class="pane"><div class="plabel">Recomputed</div><div class="calc">{calc}</div>{note}</div></div>'
            f'<div class="result">{badges}</div></div>')


def write(out: Path, results: dict, checked: dict) -> None:
    """results: {file: findings to show}; checked: {file: all findings of that file}."""
    now = datetime.datetime.now().astimezone().strftime("%Y-%m-%d %H:%M %Z")
    n_docs = len(checked)
    n_numbers = sum(len(fs) for fs in checked.values())
    flagged = [f for fs in checked.values() for f in fs if f.flagged]
    n_high = sum(f.confidence == "high" for f in flagged)
    title = Path(next(iter(checked))).name if n_docs == 1 else f"{n_docs} documents"

    parts = [f'<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">'
             f'<meta name="viewport" content="width=device-width,initial-scale=1">'
             f"<title>numcheck report · {_E(title)}</title><style>{_CSS}</style></head><body>",
             '<div class="nav"><div class="inner"><div class="navbar"><span class="mark"><i></i>numcheck</span>'
             f'<span class="tag">Created on this computer · nothing was sent</span></div></div></div>',
             '<section class="hero"><div class="inner">',
             '<span class="kicker">Number check report</span>',
             f"<h1>{_E(title)}</h1>",
             '<p class="sub">Every number that can be recomputed from other numbers in the same document was '
             "recomputed. The cards below show the ones that do not match.</p>",
             '<div class="facts">',
             f'<div class="fact"><b>{n_numbers:,}</b><span>numbers checked</span></div>',
             f'<div class="fact{" bad" if flagged else ""}"><b>{len(flagged)}</b><span>flagged</span></div>',
             f'<div class="fact{" bad" if n_high else ""}"><b>{n_high}</b><span>with high confidence</span></div>',
             "</div></div></section>"]

    for name, shown in results.items():
        allf = checked[name]
        p = Path(name)
        nf = sum(f.flagged for f in allf)
        parts.append('<section class="doc-sec"><div class="inner"><div class="dochead">'
                     f"<h2>{_E(p.name)}</h2>"
                     f'<div class="meta">{len(allf):,} numbers checked · {nf} flagged · '
                     f'SHA-256 <span class="mono">{_sha256(p)}</span></div></div><div class="stage">')
        cards = sorted(shown, key=lambda f: (_RANK[f.confidence if f.flagged else ""], f.page, f.start))
        if not nf:
            parts.append('<div class="clean">Every checked number matches the other numbers in the document.</div>')
        parts += [_card(f, p.name) for f in cards]
        counts = summary(allf)
        if counts:
            parts.append('<p class="percheck">Numbers per check: ' + ", ".join(
                f"{_E(c)} {sum(v.values())}" for c, v in sorted(counts.items())) + "</p>")
        parts.append("</div></div></section>")

    def dl(d):
        return "<dl>" + "".join(f"<dt>{_E(k)}</dt><dd>{_E(v)}</dd>" for k, v in d.items()) + "</dl>"

    parts += ['<section class="legend"><div class="inner">',
              "<h2>How to read this</h2>",
              '<p class="sub" style="margin-top:10px">A flag means that a number cannot be reproduced from the other '
              "numbers printed in the same document. It is a place to look, not a verdict: there may be a reason the "
              "document does not show.</p>",
              '<div class="grid">',
              f'<div class="cell"><h3>Confidence</h3>{dl(CONFIDENCE)}</div>',
              f'<div class="cell"><h3>Verdicts</h3>{dl(VERDICTS)}</div>',
              f'<div class="cell"><h3>Checks</h3>{dl(CHECKS)}</div>',
              "</div></div></section>",
              f'<footer><div class="inner">numcheck {_E(__version__)} · {_E(now)} · runs locally, no network, '
              "no language model · MIT license</div></footer></body></html>"]
    out.write_text("\n".join(parts), encoding="utf-8")
