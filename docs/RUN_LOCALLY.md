# Running numcheck on your own computer

numcheck runs entirely on your machine. Your documents are read from disk, the
report is written to disk, and nothing is sent anywhere. This page is for teams
that want to check confidential drafts (AMNOG dossiers, clinical study reports,
clinical evaluation reports) without sharing them with anyone.

German version: [LOKAL.de.md](LOKAL.de.md).

## In three steps

You need Python 3.9 or newer.

**1. Install** (once)

macOS or Linux:

```bash
python3 -m venv numcheck-env
numcheck-env/bin/pip install "numcheck[pdf] @ git+https://github.com/joonalorenz-commits/numcheck"
```

Windows (PowerShell):

```powershell
py -m venv numcheck-env
numcheck-env\Scripts\pip install "numcheck[pdf] @ git+https://github.com/joonalorenz-commits/numcheck"
```

**2. Check the installation**

```bash
numcheck-env/bin/numcheck --selftest          # Windows: numcheck-env\Scripts\numcheck --selftest
```

All cases must pass.

**3. Check a document**

```bash
numcheck-env/bin/numcheck draft.pdf --html report.html
```

Open `report.html` in any browser. It lists every number that cannot be
reproduced from the other numbers in the document, with the page, the printed
and the recomputed value and the passage, sorted by confidence. A dossier of
several hundred pages takes about 20 seconds.

The report is in German when the document uses German number notation
("19,4 %"), otherwise in English; `--lang de` or `--lang en` fixes the
language. Page numbers are the ones printed in the document ("Seite 219 von
611"), with the PDF page next to them where it differs.

Useful options:

| option | what it does |
|---|---|
| `--min-confidence medium` | leave out low-confidence flags (rounding conventions, assumed group sizes) |
| `--min-confidence high` | only flags a reader can verify in seconds |
| `--audit-log runs.jsonl` | record version, file hash and a hash of the findings for each run |
| `--csv findings.csv` | all findings as a table, for many documents at once |
| `--second-reader` | read flagged PDF pages again with a second PDF library (`numcheck[pdf2]`) |

## Installing without internet access

On a computer with internet access, download the two files numcheck needs:

```bash
pip wheel "numcheck[pdf] @ git+https://github.com/joonalorenz-commits/numcheck" -w numcheck-wheels
```

This gives `numcheck-<version>-py3-none-any.whl` and `pypdf-<version>-py3-none-any.whl`.
Copy the folder to the target computer and install from it:

```bash
python3 -m venv numcheck-env
numcheck-env/bin/pip install --no-index --find-links numcheck-wheels "numcheck[pdf]"
```

## For IT and legal review

| question | answer |
|---|---|
| Does it send data anywhere? | No. The `numcheck` command opens no network connection. It reads the files you name and writes only the report files you ask for. (The separate commands `numcheck-source` and `numcheck-mcp` do use the network; they are not needed for checking documents and can be left unused.) |
| Does it store anything? | Only the output files you name (`--html`, `--csv`, `--audit-log`). No cache, no telemetry, no account. |
| Does it use AI or a language model? | No. Every check is a fixed calculation. The same input and version always give the same output. |
| Dependencies | Python standard library and `pypdf` (BSD-3-Clause) for reading PDFs. Optional: `pdfplumber` (MIT) for `--second-reader`. |
| License | MIT. Free for commercial use; the source code can be read and audited in full. |
| Can a run be reproduced later? | Yes. `--audit-log` stores the version, the SHA-256 of the input file and a hash of all findings. |
| Validation | See [VALIDATION.md](VALIDATION.md): intended use, requirements, self test, benchmarks, procedure for installation and change control. |

To confirm that nothing leaves the computer, run it with the network switched
off: the results are the same.

## What a flag means

A flag means "this number cannot be reproduced from the other numbers on the
page". It is a place to look, not a verdict: there may be a reason the document
does not show. Every flag should be checked by a person against the document.
