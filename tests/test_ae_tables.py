from numcheck import ae_tables, check

ANY = """Tabelle 4-54: Ergebnisse für den Endpunkt „Jegliche UE“ aus RCT mit dem zu bewertenden
Arzneimittel (SAS)
Studie Drug Placebo
Patienten mit Ereignis n/N (%) [95 %-KI]
Jegliche UE nach SOC und PT (bei ≥ 10 % der Patienten)
Erkrankungen des
Gastrointestinal-
trakts
17 (29.8)
[18.4, 43.4]
9 (31.0)
[15.3, 50.8] 0.96 [0.49, 2.17] 1.0000
Übelkeit 5 (8.8)
[2.9, 19.3]
3 (10.3)
[2.2, 27.4] 0.85 [0.20, 7.42] 1.0000
Asthenie 0
[0.0, 6.3]
4 (13.8)
[3.9, 31.7] 0.00 [0.00, 0.52] 0.0112
"""

SEVERE = """Tabelle 4-56: Ergebnisse für den Endpunkt „Schwere UE“ aus RCT mit dem zu bewertenden
Arzneimittel (SAS)
Studie Drug Placebo
Schwere UE (CTCAE Grad ≥ 3) nach SOC und PT (bei ≥ 5 % der Patienten in mindestens einem Arm)
Erkrankungen des Gastrointestinaltrakts
6 (10.5)
[4.0, 21.5]
2 (6.9)
[0.8, 22.8] 1.5 [0.3, 7.0] 0.71
Übelkeit 3 (5.3)
[1.1, 14.6]
1 (3.4)
[0.1, 17.8] 1.5 [0.2, 14.0] 1.00
"""


def _flags(pages):
    return [f for f in ae_tables.check(pages) if f.flagged]


def test_severe_within_any_is_consistent():
    found = ae_tables.check({1: ANY, 2: SEVERE})
    assert len(found) == 4 and not [f for f in found if f.flagged]
    assert {f.page for f in found} == {2}


def test_more_severe_than_any_is_impossible():
    flags = _flags({1: ANY, 2: SEVERE.replace("Übelkeit 3 (5.3)", "Übelkeit 7 (12.3)")})
    assert [(f.page, f.printed, f.computed, f.verdict) for f in flags] == [(2, "7", "5", "impossible")]
    assert "page 1" in flags[0].note


def test_zero_cell_is_read():
    # "Asthenie 0" in the table of all events: one person with a severe asthenia cannot be
    severe = SEVERE + "Asthenie 1 (1.8)\n[0.0, 9.4]\n2 (6.9)\n(0.8, 22.8] n.b. n.b.\n"
    flags = _flags({1: ANY, 2: severe})
    assert [(f.printed, f.computed) for f in flags] == [("1", "0")]


def test_other_analysis_is_not_compared():
    other = SEVERE.replace("(SAS)", "(SAS), Woche 52").replace("Übelkeit 3 (5.3)", "Übelkeit 7 (12.3)")
    assert not ae_tables.check({1: ANY, 2: other})


def test_other_arm_sizes_are_not_compared():
    # 7 (25.0) and 3 (12.0): arms of 28 and 25 people, not 57 and 29
    other = SEVERE.replace("Übelkeit 3 (5.3)", "Übelkeit 7 (25.0)").replace("1 (3.4)\n[0.1", "3 (12.0)\n[0.1")
    assert not _flags({1: ANY, 2: other})


def test_one_column_table_is_not_read_as_two_arms():
    one = ("Tabelle 7: Schwere UE (CTCAE Grad ≥ 3), Studie X (SAS)\n"
           "Erkrankungen des Nervensystems 7 (14.0)\nKopfschmerzen 3 (6.0)\n")
    whole = ("Tabelle 6: Jegliche UE, Studie X (SAS)\n"
             "Erkrankungen des Nervensystems 9 (18.0)\nKopfschmerzen 5 (10.0)\n")
    assert not ae_tables.check({1: whole, 2: one})


def test_titles_naming_two_kinds_or_subgroups_are_left_out():
    assert ae_tables._kind("Ergebnisse für schwere und schwerwiegende UE") == ""
    assert ae_tables._kind("Subgruppenanalysen für den Endpunkt „Schwere UE“") == ""
    assert ae_tables._kind("Ergebnisse für den Endpunkt „Nicht schwere UE“") == "nonsevere"
    assert ae_tables._kind("Ergebnisse für den Endpunkt „Jegliche UE“") == "any"
    assert ae_tables._kind("Ergebnisse für den Endpunkt „Therapieabbruch aufgrund UE“") == "stopped"


def test_through_check_with_confidence():
    flags = [f for f in check({1: ANY, 2: SEVERE.replace("Übelkeit 3 (5.3)", "Übelkeit 7 (12.3)")})
             if f.check == "severe_vs_any" and f.flagged]
    assert [(f.printed, f.confidence) for f in flags] == [("7", "medium")]
