"""
One self-contained HTML file with the findings of one or more documents.

The file has no scripts, fonts, images or links to other sites, so it can be
opened offline and passed around inside a company like any other document.
"""

from __future__ import annotations

import datetime
import hashlib
import html
from pathlib import Path

from numcheck import CHECKS, CONFIDENCE, VERDICTS, __version__, summary

_RANK = {"high": 0, "medium": 1, "low": 2, "": 3}

_CSS = """
body{font:15px/1.5 -apple-system,"Segoe UI",Helvetica,Arial,sans-serif;color:#1d1d1f;max-width:960px;margin:32px auto;padding:0 20px}
h1{font-size:22px;margin:0 0 4px}h2{font-size:18px;margin:36px 0 6px;border-top:1px solid #ddd;padding-top:20px}
.meta{color:#666;font-size:13px}.meta code{font-size:12px}
.sum{margin:8px 0 16px}.sum b{font-size:17px}
.f{border:1px solid #ddd;border-left:4px solid #999;border-radius:4px;padding:10px 14px;margin:10px 0;break-inside:avoid}
.f.high{border-left-color:#c0392b}.f.medium{border-left-color:#d68910}.f.low{border-left-color:#999}
.f.ok{border-left-color:#27ae60}
.head{font-weight:600}.tag{display:inline-block;font-size:12px;padding:1px 7px;border-radius:9px;background:#eee;margin-left:6px;font-weight:400}
.note{margin:4px 0}.q{color:#444;background:#f7f7f7;padding:6px 10px;border-radius:3px;font-size:14px}
mark{background:#ffe08a;padding:0 2px}
table{border-collapse:collapse;font-size:13px;margin-top:8px}td{padding:2px 12px 2px 0;vertical-align:top}
.none{color:#27ae60}
@media print{body{margin:0}.f{page-break-inside:avoid}}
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
        return html.escape(q)
    return html.escape(q[:i]) + "<mark>" + html.escape(f.printed) + "</mark>" + html.escape(q[i + len(f.printed):])


def _finding(f) -> str:
    level = f.confidence if f.flagged else "ok"
    head = f"Page {f.page} · printed {html.escape(f.printed)}"
    if f.computed not in ("", "-"):
        head += f", computed {html.escape(f.computed)}"
    tags = f'<span class="tag">{html.escape(f.verdict)}</span><span class="tag">{html.escape(f.check)}</span>'
    if f.flagged:
        tags += f'<span class="tag">{html.escape(f.confidence)} confidence</span>'
    if f.second_reader:
        tags += f'<span class="tag">second reader {html.escape(f.second_reader)}</span>'
    note = f'<div class="note">{html.escape(f.note)}</div>' if f.note else ""
    return (f'<div class="f {level}"><div class="head">{head}{tags}</div>{note}'
            f'<div class="q">"…{_quote(f)}"</div></div>')


def write(out: Path, results: dict, checked: dict) -> None:
    """results: {file: findings to show}; checked: {file: all findings of that file}."""
    now = datetime.datetime.now().astimezone().strftime("%Y-%m-%d %H:%M %Z")
    parts = [f"<!DOCTYPE html><html lang=\"en\"><head><meta charset=\"utf-8\">"
             f"<title>numcheck report</title><style>{_CSS}</style></head><body>",
             "<h1>numcheck report</h1>",
             f'<div class="meta">numcheck {html.escape(__version__)} · {html.escape(now)} · '
             f"created on this computer; no document or result was sent anywhere</div>"]
    for name, shown in results.items():
        allf = checked[name]
        flagged = [f for f in allf if f.flagged]
        high = sum(f.confidence == "high" for f in flagged)
        p = Path(name)
        parts.append(f"<h2>{html.escape(p.name)}</h2>")
        parts.append(f'<div class="meta">SHA-256 <code>{_sha256(p)}</code></div>')
        parts.append(f'<div class="sum"><b>{len(flagged)}</b> of {len(allf)} checked numbers flagged'
                     f" ({high} with high confidence)</div>")
        if not flagged:
            parts.append('<p class="none">Every checked number matches the other numbers in the document.</p>')
        for f in sorted(shown, key=lambda f: (_RANK[f.confidence if f.flagged else ""], f.page, f.start)):
            parts.append(_finding(f))
        counts = summary(allf)
        if counts:
            parts.append('<div class="meta">Per check: ' + ", ".join(
                f"{html.escape(c)} {sum(v.values())}" for c, v in sorted(counts.items())) + "</div>")
    parts.append("<h2>How to read this</h2><p>A flag means that a number cannot be reproduced from the other "
                 "numbers printed in the same document. It is a place to look, not a verdict: there may be a reason "
                 "the document does not show.</p><table>")
    parts += [f"<tr><td><b>{k}</b></td><td>{html.escape(v)}</td></tr>" for k, v in CONFIDENCE.items()]
    parts.append("</table><table>")
    parts += [f"<tr><td><b>{k}</b></td><td>{html.escape(v)}</td></tr>" for k, v in VERDICTS.items()]
    parts.append("</table><table>")
    parts += [f"<tr><td><b>{k}</b></td><td>{html.escape(v)}</td></tr>" for k, v in CHECKS.items()]
    parts.append("</table></body></html>")
    out.write_text("\n".join(parts), encoding="utf-8")
