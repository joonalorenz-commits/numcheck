from numcheck import cli


def test_html_report_is_self_contained(tmp_path):
    doc = tmp_path / "r.txt"
    doc.write_text("Of the 102 participants randomized, 30 (29.1%) had a diagnosis of rheumatoid arthritis.\n")
    out = tmp_path / "r.html"
    assert cli.main([str(doc), "--html", str(out)]) == 1
    html = out.read_text(encoding="utf-8")
    assert "<b>29.1</b>" in html
    for external in ("http://", "https://", "<script", "<link", "<img"):
        assert external not in html


def test_german_report_with_printed_page(tmp_path):
    page1 = "Dossier zur Nutzenbewertung Seite 1 von 2\nEinleitung ohne Zahlen.\n"
    page2 = ("Dossier zur Nutzenbewertung Seite 2 von 2\n"
             "Ansprechen 30/102 (29,1 %), Abbruch 12/102 (11,8 %), Tod 5/102 (4,9 %).\n")
    doc = tmp_path / "d.txt"
    doc.write_text(page1 + "\f" + page2, encoding="utf-8")
    out = tmp_path / "d.html"
    cli.main([str(doc), "--html", str(out)])
    html = out.read_text(encoding="utf-8")
    assert 'lang="de"' in html
    assert "<b>29,1</b>" in html          # the quote as printed, decimal comma
    assert "Gedruckt 29,1, nachgerechnet 29,4." in html
    assert "<b>Seite 2</b>" in html and "· PDF-Seite" not in html


def test_printed_page_differs_from_pdf_page():
    from numcheck.document import printed_page_numbers
    pages = {1: "Titelblatt", 2: "Kopf\nIsatuximab (SARCLISA®)  Seite 1 von 126\nText", 3: "a\nb\nc\nd\nsiehe Seite 4 von 12 im Anhang\ne\nf\ng\nh"}
    assert printed_page_numbers(pages) == {2: "1"}


def test_german_value_and_note():
    from numcheck.html_report import german_value, note_text
    assert german_value("HR 0.81 (0.67 to 0.79), P = 0.022") == "HR 0,81 [0,67; 0,79], p = 0,022"
    assert note_text("no denominator up to 1,146 gives this with 8 (column 2)", "de") == \
        "kein Nenner bis 1.146 ergibt diesen Wert mit 8 (Spalte 2)"
    assert note_text("the table on page 101 shows 3 (37.5) in the row \"Positiv\": same percentage, different count",
                     "de", lambda n: n - 1) == \
        "die Tabelle auf Seite 100 zeigt 3 (37,5) in der Zeile \"Positiv\": gleicher Prozentwert, andere Anzahl"
