from numcheck import check, cross_table

BASELINE = """Table 1 Baseline characteristics
Characteristic Drug (N=92) Placebo (N=88)
Prior therapies
Taxane chemotherapy 26 (28.3%) 29 (33.0%)
Endocrine therapy at start, n (%)
Aromatase inhibitor 70 (76.1%) 60 (68.2%)
Tamoxifen 22 (23.9%) 28 (31.8%)
"""

SUBGROUPS = """Table 9 Overall survival by subgroup
Overall survival, subgroup: prior taxane chemotherapy, interaction: p=0.029
Yes 18/26 (69.2%) 25.4 15/27 (55.6%) 31.3 1.19 [0.59, 2.41]
No 26/66 (39.4%) NA 43/61 (70.5%) 28.3 0.46 [0.28, 0.75]
Endocrine therapy at start (interaction p = 0.40)
Aromatase inhibitor 30/70 (42.9%) 25.0 30/60 (50.0%) 22.0 0.80 [0.50, 1.20]
Tamoxifen 10/22 (45.5%) 30.0 14/28 (50.0%) 25.0 0.90 [0.40, 2.00]
"""


def _flags(pages):
    return [f for f in cross_table.check(pages) if f.flagged]


def test_baseline_count_differs_from_subgroup_size():
    flags = _flags({1: BASELINE, 2: SUBGROUPS})
    assert [(f.page, f.printed, f.computed) for f in flags] == [(1, "29", "27")]
    assert "page 2" in flags[0].note and "(column 2)" in flags[0].note


def test_matching_counts_are_consistent():
    found = cross_table.check({1: BASELINE.replace("29 (33.0%)", "27 (30.7%)"), 2: SUBGROUPS})
    assert found and not [f for f in found if f.flagged]
    labels = {f.quote.split(" ")[0] for f in found}
    assert {"Taxane", "Aromatase", "Tamoxifen"} <= labels


def test_most_frequent_size_over_several_analyses():
    other = SUBGROUPS.replace("Overall survival", "Progression-free survival").replace("15/27", "15/28")
    flags = _flags({1: BASELINE, 2: SUBGROUPS, 3: SUBGROUPS, 4: other})
    assert [(f.printed, f.computed) for f in flags] == [("29", "27")]


def test_other_population_is_not_compared():
    # the subgroups add up to 92 + 88, the baseline table describes 184 + 176 patients
    wider = BASELINE.replace("26 (28.3%) 29 (33.0%)", "26 (14.1%) 29 (16.5%)")
    assert not [f for f in cross_table.check({1: wider, 2: SUBGROUPS}) if f.quote.startswith("Taxane")]


def test_swapped_arms_are_not_reported():
    swapped = BASELINE.replace("26 (28.3%) 29 (33.0%)", "27 (29.3%) 26 (29.5%)")
    assert not _flags({1: swapped, 2: SUBGROUPS})


def test_generic_category_needs_the_same_heading():
    # "Positive" under "Oestrogen receptor" is not the "Positive" of the progesterone subgroup
    base = "Oestrogen receptor, n (%)\nPositive 90 (97.8%) 86 (97.7%)\nNegative 2 (2.2%) 2 (2.3%)\n"
    sub = ("Progesterone receptor (interaction p = 0.5)\n"
           "Positive 30/80 (37.5%) 1.0 30/76 (39.5%) 1.0 0.9 [0.5, 1.5]\n"
           "Negative 5/12 (41.7%) 1.0 5/12 (41.7%) 1.0 1.0 [0.3, 3.0]\n")
    assert not cross_table.check({1: base, 2: sub})


def test_catch_all_category_is_not_compared():
    base = "Region, n (%)\nEurope 52 (56.5%) 48 (54.5%)\nOther 40 (43.5%) 40 (45.5%)\n"
    sub = ("Region (interaction p = 0.5)\n"
           "Europe 20/52 (38.5%) 1.0 20/48 (41.7%) 1.0 0.9 [0.5, 1.5]\n"
           "Other 20/43 (46.5%) 1.0 20/40 (50.0%) 1.0 1.0 [0.3, 3.0]\n")
    flags = _flags({1: base, 2: sub})
    assert not flags


def test_german_report_through_check():
    base = ("Charakteristikum Niraparib (N=92) Placebo (N=88)\nVortherapien\n"
            "Taxanhaltige Chemotherapie 26 (28,3 %) 29 (33,0 %)\n"
            "Radiotherapie 44 (47,8 %) 36 (40,9 %)\n")
    sub = ("Gesamtüberleben, Subgruppe: Vorherige taxanhaltige Chemotherapie, Interaktion: p=0,029\n"
           "Ja 18/26 (69,2 %) 25,4 15/27 (55,6 %) 31,3 1,19 [0,59; 2,41]\n"
           "Nein 26/66 (39,4 %) NA 43/61 (70,5 %) 28,3 0,46 [0,28; 0,75]\n")
    flags = [f for f in check({1: base, 2: sub}) if f.check == "subgroup_vs_baseline" and f.flagged]
    assert [(f.printed, f.computed, f.confidence) for f in flags] == [("29", "27", "medium")]


def test_same_label_in_two_baseline_rows():
    # "exposed" and "refractory" both list the drug; the subgroup is one of them
    base = ("Prior therapies, exposed (N=92) (N=88)\nTaxane chemotherapy 26 (28.3%) 27 (30.7%)\n"
            "Refractory\nTaxane chemotherapy 20 (21.7%) 22 (25.0%)\n")
    assert not _flags({1: base, 2: SUBGROUPS})
    base = base.replace("27 (30.7%)", "29 (33.0%)")
    assert not _flags({1: base, 2: SUBGROUPS})


def test_large_difference_is_another_definition():
    base = BASELINE.replace("29 (33.0%)", "50 (56.8%)").replace("26 (28.3%)", "60 (65.2%)")
    assert not [f for f in _flags({1: base, 2: SUBGROUPS}) if f.quote.startswith("Taxane")]


def test_smaller_analysis_population_is_not_compared():
    # 25 + 66 and 27 + 60: one patient fewer in each arm than in the baseline table (92, 88)
    sub = SUBGROUPS.replace("18/26", "18/25").replace("43/61", "43/60")
    assert not [f for f in _flags({1: BASELINE, 2: sub}) if f.quote.startswith("Taxane")]


def test_safety_set_smaller_in_one_arm_is_not_compared():
    # two patients of the first arm were never treated: 25 + 65 = 90 of 92, the other arm complete
    sub = SUBGROUPS.replace("18/26", "18/25").replace("26/66", "26/65")
    assert not [f for f in _flags({1: BASELINE, 2: sub}) if f.quote.startswith("Taxane")]
