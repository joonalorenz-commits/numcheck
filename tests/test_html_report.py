from numcheck import cli


def test_html_report_is_self_contained(tmp_path):
    doc = tmp_path / "r.txt"
    doc.write_text("Of the 102 participants randomized, 30 (29.1%) had a diagnosis of rheumatoid arthritis.\n")
    out = tmp_path / "r.html"
    assert cli.main([str(doc), "--html", str(out)]) == 1
    html = out.read_text(encoding="utf-8")
    assert "29.1" in html and "<mark>" in html
    for external in ("http://", "https://", "<script", "<link", "<img"):
        assert external not in html
