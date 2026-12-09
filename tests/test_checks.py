import numcheck


def _on_page(text):
    return numcheck.check({1: text})


def test_fraction_consistent_and_inconsistent():
    b = _on_page("in 27 of 295 patients (9.2%) and in 52 of 307 patients (17.9%)")
    assert [x.verdict for x in b if x.check == "fraction"] == ["consistent", "inconsistent"]


def test_impossible_percentage_with_602_people():
    b = _on_page("A total of 602 patients were enrolled. Notably, 82.3% of patients had it.")
    (e,) = [x for x in b if x.check == "grim_percent"]
    assert e.verdict == "truncated" and e.computed == "496/602"
    b = _on_page("A total of 602 patients were enrolled. Notably, 82.2% of patients had it.")
    assert [x.verdict for x in b if x.check == "grim_percent"] == ["consistent"]


def test_p_value_is_really_the_chi_square_statistic():
    text = ("Indomethacin (N=295) Placebo (N = 307). Bleeding occurred in 11 patients (1.8%): "
            "4 in the indomethacin group and 7 in the placebo group (P = 0.72).")
    (v,) = [x for x in _on_page(text) if x.check == "two_group_test"]
    assert v.verdict == "inconsistent" and "0.716" in v.note


def test_fisher_p_value_matches():
    (v,) = [x for x in _on_page("27 of 295 (9.2%) versus 52 of 307 (16.9%) (P = 0.005).") if x.check == "two_group_test"]
    assert v.verdict == "consistent" and "Fisher" in v.note


def test_table_row_against_header():
    b = _on_page("Drug (N=295) Placebo (N=307) Ampullectomy — no. (%) 9 (3.1) 9 (2.9) Stent — no. (%) 246 (83.4) 250 (82.0)")
    assert [x.verdict for x in b if x.check == "table_cell"] == ["consistent", "consistent", "consistent", "other_denominator"]


def test_t_statistic():
    b = _on_page("difference t(30) = 2.04, P = 0.05 and t(30) = 2.04, P = 0.01")
    assert [x.verdict for x in b if x.check == "test_statistic"] == ["consistent", "inconsistent"]


def test_row_with_its_own_n_is_read_against_that_n():
    # Device variants: each row has its own number of uses, the header N does not apply.
    b = _on_page("Survey (n=6) Bench (n=30) Clinical (n=36) Device n (%) Bentson 18 18 (100%) 16 (89%) 17 (94%) "
                 "Double-Ended 2 2 (100%) 2 (100%) 2 (100%)")
    cells = [x for x in b if x.check == "table_cell"]
    assert [x.verdict for x in cells] == ["consistent"] * 6
    assert "own n" in cells[0].note and "/18" in cells[0].note


def test_row_with_its_own_n_still_finds_a_wrong_cell():
    b = _on_page("Survey (n=6) Bench (n=30) Clinical (n=36) Device n (%) Bentson 18 18 (100%) 16 (79%) 17 (94%)")
    assert "other_denominator" in [x.verdict for x in b if x.check == "table_cell"] or \
        "impossible" in [x.verdict for x in b if x.check == "table_cell"]


def test_row_whose_printed_n_does_not_fit_is_reported():
    # Survey table with an n column: "20 users, 2 (100%)" must not be read as 2/2.
    b = _on_page("Survey (n=6) Bench (n=30) Clinical (n=36) Device n (%) Bentson 18 18 (100%) 16 (89%) 17 (94%) "
                 "PTFE Fixed Core 1 20 2 (100%) 2 (100%) 2 (100%)")
    ptfe = [x for x in b if x.check == "table_cell" and "PTFE" in x.quote]
    assert [x.verdict for x in ptfe] == ["other_denominator"] * 3
    assert "n = 20" in ptfe[0].note and ptfe[0].computed == "10"


def test_printed_n_alone_does_not_override_the_search():
    # Without another row that confirms an n column, the number before the cells
    # may be anything (a footnote, a code); the old reading stays.
    b = _on_page("Survey (n=6) Bench (n=30) Clinical (n=36) Device n (%) PTFE Fixed Core 1 20 2 (100%) 2 (100%) 2 (100%)")
    assert all(x.verdict == "consistent" for x in b if x.check == "table_cell")


def test_empty_cell_marked_na_counts_as_a_column():
    # "N/A" is an empty cell, so the cells after it do not start a row.
    b = _on_page("Survey (n=6) Bench (n=30) Device n (%) SS Fixed Core 2 3 3 (100%) N/A 3 (100%) 2 (100%)")
    assert [x for x in b if x.check == "table_cell" and x.verdict != "consistent"] == []


def test_table_cell_reachable_with_no_denominator():
    b = _on_page("Drug (N=295) Placebo (N=307) Stent — no. (%) 246 (38.4) 250 (81.4)")
    assert [x.verdict for x in b if x.check == "table_cell"] == ["impossible", "consistent"]


def test_percentage_of_a_group_is_no_finding():
    text = "Drug (N=84) Placebo (N=86). A total of 254 subjects were randomized. 75.6% of subjects receiving placebo."
    assert [x.verdict for x in _on_page(text) if x.check == "grim_percent"] == ["consistent"]


def test_mean_and_sd_are_no_percent_cells():
    b = _on_page("Drug (N = 222) Placebo (N = 221) Age (years) Mean (StD) 54 (13.9) 54 (13.0)")
    assert [x for x in b if x.check == "table_cell"] == []


def test_header_with_thousands_separator():
    b = _on_page("Drug (N=1,030) Placebo (N=1,011) n (%) 990 (96.1) 907 (89.7)")
    assert [x.verdict for x in b if x.check == "table_cell"] == ["consistent", "consistent"]


def test_number_from_cited_study_is_skipped():
    text = "A total of 106 patients were randomized. No AEs were reported in 73.3% of patients (Zhao, 2023)."
    assert [x for x in _on_page(text) if x.check == "grim_percent"] == []


def test_row_with_more_columns_than_header_is_not_matched():
    b = _on_page("A (N=222) B (N=221) Rash 1 ( 0.5%) 0 1 ( 0.2%) 2 ( 0.9%)")
    assert [x for x in b if x.check == "table_cell"] == []


def test_n_below_lloq_is_no_percent_row():
    b = _on_page("A N = 319 B N = 318 Geometric CV (%) NC NC Day 1 n (n < LLOQ) 289 (5) 287 (3)")
    assert [x for x in b if x.check == "table_cell"] == []


def test_n_missing_is_no_percent_row():
    b = _on_page("Sequence 1 Sequence 2 Total\n(N=618) (N=199) (N=817)\nSex - n (%)\n"
                 "Male 88 (14.2) 29 (14.6) 117 (14.3)\nMissing 0 0 0\nAge (years)\n"
                 "n (missing) 618 (0) 199 (0) 817 (0)\nMean (SD) 41.9 (12.1) 42.0 (12.3) 41.9 (12.1)")
    assert [x.verdict for x in b if x.check == "table_cell" and x.verdict != "consistent"] == []


def test_statistic_within_rounding_range():
    b = _on_page("at T3 (χ2(1) = 0.399, p = 0.527)")
    assert [x.verdict for x in b if x.check == "test_statistic"] == ["consistent"]


def test_thousands_separator_and_glued_numbers():
    b = _on_page("A total of 12,483/21733 (57.4%) had events. Placebo: 8043.4 ± 10.496/202 (47.5%)")
    assert [(x.printed, x.verdict) for x in b if x.check == "fraction"] == [("57.4", "consistent")]


def test_p_value_before_the_pairs_does_not_belong():
    b = _on_page("Statins (P < .001) and β-blockers (11 of 47 [23.4%] vs 3 of 42 [7.1%]; P = .12).")
    assert [x.printed for x in b if x.check == "two_group_test"] == ["P = .12"]


def test_decimal_means_and_thousands_are_no_counts():
    b = _on_page("Group (n = 176) Control (n = 170) No. (%) Baseline 15.58 (3.50) 16.14 (3.07) "
                    "White, n (%) 28,050 (97.0%) 421 (96.6%)")
    assert [x for x in b if x.check == "table_cell"] == []


def test_unit_in_row_is_no_percent_row():
    b = _on_page("A (n = 95) B (n = 95) Gender, female (n (%)) 30 (32) 38 (40) Age (years) 72 (6) 74 (5)")
    assert [x.printed for x in b if x.check == "table_cell"] == ["32", "40"]


def test_adjusted_p_value_is_other_test():
    text = "16 of 21 (76.2%) vs 3 of 12 (25.0%) (adjusted RR 1.42, 95% CI 0.84-2.41; P = .19)."
    assert [x.verdict for x in _on_page(text) if x.check == "two_group_test"] == ["other_test"]


def _interval(text):
    return [(x.verdict, x.computed) for x in _on_page(text) if x.check == "ci_p"]


def test_interval_consistent():
    assert _interval("hazard ratio 0.75 (95% CI, 0.65-0.86; P < .001)")[0][0] == "consistent"


def test_estimate_outside_interval():
    assert _interval("HR 0.95 (95% CI 0.65 to 0.86), P = 0.01")[0][0] == "impossible"


def test_interval_and_significance_contradict():
    assert _interval("odds ratio 1.40 (95% CI, 1.10-1.78; P = .21)")[0][0] == "inconsistent"


def test_p_value_far_from_approximation_is_unclear():
    assert _interval("risk ratio 0.80 (95% CI, 0.70-0.91; P = .04)")[0][0] == "unclear"


def test_very_wide_ratio_interval_is_not_approximated():
    # 5/83 vs 0/87: zero cell, exact p value; the Wald approximation does not apply
    assert _interval("RR: 11.524 [0.647, 205.20] p = 0.0260") == []


def test_typo_in_a_limit_is_still_reported():
    # "091" for "0.91": the interval looks very wide, but the estimate is far from its centre
    assert _interval("HR 0.61 [0.41, 091] p = 0.013")[0][0] == "unclear"


def test_cell_with_its_own_denominator_is_not_read_as_count():
    text = ("Placebo (N=48) Drug (N=8)\nHepatitis C, n (%)\n"
            "Positive 6 / 48 (12.5) 3 (37.5)\nNegative 42 (87.5) 5 (62.5)")
    cells = [(x.verdict, x.printed) for x in _on_page(text) if x.check == "table_cell"]
    assert ("impossible", "12.5") not in cells
    assert ("consistent", "37.5") in cells


def test_very_wide_ratio_interval_still_checks_the_estimate():
    assert _interval("RR 250.0 [0.647, 205.20] p = 0.0260")[0][0] == "impossible"


def test_difference_with_negative_limits():
    assert _interval("mean difference −2.1 (95% CI, −3.0 to −1.2; P < .001)")[0][0] == "consistent"


def test_other_level_is_not_checked():
    assert _interval("HR 0.80 (97.5% CI, 0.64-1.00; P = .03)") == []


def test_relative_risk_is_a_ratio():
    assert _interval("relative risk, 0.18 [95% CI, 0.07-0.50]; P < .001")[0][0] == "consistent"


def test_csr_notation():
    assert _interval("Hazard ratio (95% CI) 0.599 (0.488, 0.736), p-value <0.0001")[0][0] == "consistent"


def test_more_csr_notations():
    assert _interval("The difference (95% CI, p-value) in FVC [mL] at Week 52 was 44.9 (6.4, 83.3, p = 0.0222)")[0][0] == "consistent"
    assert _interval("Hazard ratio (95% CI)a - 0.75 (0.65, 0.86) Nominal p-valueb - < 0.001*")[0][0] == "consistent"


def test_minus_with_space():
    assert _interval("the difference was - 0.74 (-1.64, 0.16), nominal p-value 0.1132")[0][0] == "consistent"


def test_the_word_or_is_no_odds_ratio():
    assert _interval("a reduction of 8.5 or more points (−12.8 to −3.9; P < .001)") == []


def test_adjusted_hazard_ratio():
    assert _interval("cases (AHR, 0.56 [95% CI, 0.30-0.89]; P = .002) and")[0][0] == "unclear"


def test_categories_exceed_n():
    text = ("Drug (N=945) Placebo (N=943) 1 Day n (%) 8 ( 0.8) 6 ( 0.6) 2 Days n (%) 1 ( 0.1) 0 "
            "3 Days n (%) 2 ( 0.2) 3 ( 0.3) 4 Days n (%) 4 ( 0.4) 5 ( 0.5) 5 Days n (%) 928 (98.3) 929 (98.4) "
            ">5 Days n (%) 1 ( 0.1) 1 ( 0.1) Total number of tablets")
    b = [x for x in _on_page(text) if x.check == "category_sum"]
    assert [(x.printed, x.computed) for x in b] == [("N = 943", "944")]


def test_complete_split_is_consistent():
    text = "A (N=86) B (N=84) Male, n (%) 33 (38.4) 34 (40.5) Female, n (%) 53 (61.6) 50 (59.5)"
    assert [x for x in _on_page(text) if x.check == "category_sum"] == []


def test_sub_rows_do_not_belong_to_split():
    text = ("A (N=945) B (N=943) Ongoing 347 (36.7) 338 (35.8) Completed 557 (58.9) 567 (60.1) "
            "Discontinued 41 ( 4.3) 38 ( 4.0) Reason Adverse event 0 1 ( 0.1) Death 0 2 ( 0.2)")
    assert [x for x in _on_page(text) if x.check == "category_sum"] == []


def test_block_with_exact_sum_is_preferred():
    text = ("All (N = 1810) A (n = 1296) B (n = 514) First device, No. (%) DL 1430 (79.0) 1070 (82.6) 360 (70.0) "
            "VL 315 (17.4) 179 (13.8) 136 (26.5) VLh 48 (2.7) 34 (2.6) 14 (2.7) Other 16 (0.9) 12 (0.9) 4 (0.8) "
            "None 1 (0.1) 1 (0.1) 0 Aux device, No. (%) Stylet 990 (54.7) 792 (61.1) 198 (38.5) "
            "Bougie 574 (31.7) 319 (24.6) 255 (49.6) Other 3 (0.2) 2 (0.2) 1 (0.2) None 241 (13.3) 182 (14.0) 59 (11.5) "
            "Unknown 2 (0.1) 1 (0.1) 1 (0.2) Cormack")
    assert [x for x in _on_page(text) if x.check == "category_sum"] == []


def _of_check(text, art):
    return [(x.printed, x.verdict) for x in _on_page(text) if x.check == art]


def test_partition_without_header_finds_wrong_percentage():
    # Female/Male add up to 100 % per column, so N = 19 + 84 = 103 and 50 + 149 = 199
    text = "Sex Female 19 (18.4) 50 (25.1) Male 84 (81.6) 149 (74.9)"
    assert _of_check(text, "column_partition") == []
    assert ("25.3", "inconsistent") in _of_check(text.replace("25.1", "25.3").replace("74.9", "74.7"), "column_partition")


def test_partition_forced_to_100():
    # 1/3 = 33.3 %; correctly rounded 33.3 + 33.3 + 33.3 = 99.9, printed forced to 100
    text = "Grade A 1 (33.4) 10 (50.0) B 1 (33.3) 5 (25.0) C 1 (33.3) 5 (25.0)"
    assert _of_check(text, "column_partition") == [("33.4", "forced_to_100")]


def test_partition_ignores_cells_with_denominator_and_thousands():
    assert _of_check("Aspirin 256/262 (97.7%) 269 (97.1%) Clopidogrel 6/262 (2.3%) 8 (2.9%)", "column_partition") == []
    assert _of_check("No 58 000 (39.1) 22 002 (38.5) Yes 90 436 (60.9) 35 198 (61.5)", "column_partition") == []


def test_row_total_column():
    kopf = "Hypnosis (n = 126) Sham (n = 124) Total (N = 250) "
    rows = "Asian 5 (4.0) 2 (1.6) 7 (2.8) Black 20 (15.9) 22 (17.7) 42 (16.8) White 90 (71.4) 88 (71.0) 178 (71.2) "
    assert _of_check(kopf + rows + "Other 11 (8.7) 12 (9.7) 23 (9.2)", "row_total") == []
    assert _of_check(kopf + rows + "Other 11 (8.7) 12 (9.7) 24 (9.6)", "row_total") == [("24", "inconsistent")]


def test_unit_exponent_is_no_estimate():
    # "3.9 mm2 [3.3- 4.5" must not read the 2 of mm2 as the estimate (SSCP, 17.11.2026)
    assert _interval("least square means difference: 3.9 mm2 [3.3- 4.5]; p < 0.0001") == []


def test_confidence_levels():
    from numcheck.finding import confidence
    assert confidence("fraction", "inconsistent", "97", "94") == "high"
    assert confidence("fraction", "inconsistent", "0.479", "0.478") == "medium"
    assert confidence("table_cell", "impossible", "38.4", "-") == "medium"
    assert confidence("grim_percent", "impossible", "85.6", "-") == "low"
    assert confidence("fraction", "truncated", "0.5", "0.6") == "low"
    assert confidence("fraction", "consistent", "50", "50") == ""


def test_confidence_in_json():
    (f,) = [x for x in _on_page("11 of 137 (8.8%) patients died.") if x.check == "fraction"]
    assert f.as_dict()["confidence"] == "high"


def test_two_columns_per_n_with_empty_cells():
    # Adverse event table: Any grade and Grade >=3 under each arm, "0" for empty cells.
    text = ("Cilta-cel N=188 Standard Therapy N=208 n (%) "
            "ALK increased 86 (45.7) 11 (5.9) 30 (14.4) 4 (1.9) AST increased 25 (28) 0 30 (14.4) 4 (1.9) "
            "HLH/MAS 2 (1) 1 (0.5) 1 (2) 0 Infections 107 (57) 46 (24.5) 30 (14.4) 4 (1.9)")
    cells = [(x.printed, x.verdict) for x in _on_page(text) if x.check == "table_cell"]
    assert ("28", "inconsistent") in cells      # 25 of 188 is 13 %; 28 % would need n = 89
    assert ("2", "inconsistent") in cells       # 1 of 208 is 0.5 %
    assert ("45.7", "consistent") in cells and ("24.5", "consistent") in cells


def test_subgroup_mean_outside_both_subgroups():
    # SIRONA 2, Table 1 (Sharif 2022): the overall heart rate is below both subgroups.
    kopf = "Characteristic Implanted (n = 70) HFpEF (n = 27) HFrEF (n = 43) "
    counts = ("Male sex, n (%) 50 (71.4) 16 (59.3) 34 (79.1) White race, n (%) 66 (94.3) 25 (92.6) 41 (95.3) "
              "Diabetes mellitus, n (%) 32 (45.7) 14 (51.9) 18 (41.8) ")
    means = ("Age (years), mean (SD) 71.0 (10.0) 74.0 (9.6) 69.0 (9.9) "
             "Heart rate (beats per min), mean (SD) 71.4 (10.5) 78.0 (19.7) 72.0 (11.8) "
             "Cardiac Index (L/min/m2), mean (SD) 2.8 (3.2) 2.5 (0.9) 2.3 (0.6)")
    assert _of_check(kopf + counts + means, "subgroup_mean") == [
        ("71.0", "consistent"), ("71.4", "impossible"), ("2.8", "impossible")]


def test_subgroup_mean_allows_rounding_and_needs_confirmed_columns():
    kopf = "All (N = 100) A (N = 40) B (N = 60) "
    counts = "Female 50 (50.0) 20 (50.0) 30 (50.0) Smoker 30 (30.0) 12 (30.0) 18 (30.0) "
    # 72.0 against 72.1: within rounding of the printed values
    assert _of_check(kopf + counts + "Weight, mean ± SD 72.0 ± 9 72.1 ± 8 75.3 ± 10", "subgroup_mean") == [("72.0", "consistent")]
    assert _of_check(kopf + counts + "Weight, mean ± SD 71.9 ± 9 72.1 ± 8 75.3 ± 10", "subgroup_mean") == [("71.9", "impossible")]
    # no count rows that confirm which column is the total: no finding
    assert _of_check(kopf + "Weight, mean ± SD 60.0 ± 9 72.1 ± 8 75.3 ± 10", "subgroup_mean") == []
    # the N of no column is the sum of the others: no finding
    assert _of_check("A (N = 50) B (N = 40) C (N = 60) " + counts + "Weight, mean ± SD 60.0 ± 9 72.1 ± 8 75.3 ± 10",
                     "subgroup_mean") == []


def test_page_footer_is_not_a_fraction():
    # Mizuho SSCP: the footer runs into the next line of text
    text = "EFFECTIVE DATE: 04-MAR-2024 Page 21 of 57 patients (95.7%), poor outcome was rare"
    assert _of_check(text, "fraction") == []
    assert _of_check("in 21 of 57 patients (36.8%)", "fraction") == [("36.8", "consistent")]


def test_header_broken_over_two_lines():
    from numcheck import checks
    assert checks.header_counts("Year 1 (N=23 0) Year 2 (N=23 0)") == [230, 230]
    assert checks.header_counts("Drug (N=295) Placebo (N = 1,030)") == [295, 1030]


def test_header_with_thousands_point():
    # German page without decimal commas is not converted: "1.146" is still a group size
    from numcheck import checks
    assert checks.header_counts("Mepolizumab N = 568 Placebo N = 578 Gesamt N = 1.146") == [568, 578, 1146]
    text = ("Mepolizumab N = 568 Placebo N = 578 Gesamt N = 1.146\nKomorbidität, n (%)\n"
            "Ja 142 (25) 141 (24) 283 (25)\nNein 426 (75) 437 (76) 863 (75)")
    assert not [x for x in _on_page(text) if x.check == "table_cell" and x.verdict == "impossible"]


def test_count_split_in_pdf_text_is_joined():
    fr = lambda text: [(x.verdict, x.note[:6]) for x in _on_page(text) if x.check == "fraction"]
    # "1 7/105": the count is 17
    assert fr("Für 1 7/105 (16.2 %) Patienten wurde ein Therapieabbruch berichtet.") == [("consistent", "17/105")]
    # joined, and still wrong: the denominator should be 117, so the error stays reported, as 88/177
    assert fr("und 8 8/177 (75.2 %) der Patienten hatten ein SUE.") == [("inconsistent", "88/177")]
    # a label digit before a fraction that adds up is left alone
    assert fr("Woche 2 5/10 (50.0 %)") == [("consistent", "5/10")]
    # joined count larger than the denominator: not a split count
    assert fr("Woche 2 5/10 (60.0 %)")[0][1] == "5/10"


def test_level_named_before_the_estimate():
    # "Anhebungsregel": an 85% interval, so the 95% rule for significance does not apply
    assert _interval("Diarrhö (HR [85 %-KI]: 0.48 [0.28, 0.84], p=0.0546)") == []
    assert _interval("Fatigue (HR [95 %-KI]: 0.54 [0.32, 0.92], p=0.0243)")[0][0] == "consistent"
    assert _interval("Ereignis (RR [95-%-KI]: 3.14 [1.48, 6.64]; p = 0.0021)")[0][0] == "consistent"


def test_category_digit_after_comparison_sign_is_not_joined():
    fr = lambda text: [(x.verdict, x.note[:6]) for x in _on_page(text) if x.check == "fraction"]
    assert fr("ECOG-PS zu Baseline ≥1 46/160 (28.7%) NA [13.04; NA]")[0][1] == "46/160"
    assert fr("Anzahl ≥ 1 46/160 (28.7%)")[0][1] == "46/160"


def test_single_n_header_ends_table_continued_from_page_before():
    from numcheck import check
    page1 = "Tabelle 1 Arm A (N = 22) Arm B (N = 31)\nn (%)\nUE 11 (50.0) 15 (48.4)\n"
    page2 = ("Tabelle 2 Sicherheitspopulation (N = 103)\nPatienten mit Ereignis n (%)\n"
             "AESI 98 (95.1) 98 (95.1)\nGrad 1 9 (8.7) 9 (8.7)\n")
    flagged = [f for f in check({1: page1, 2: page2}) if f.flagged]
    assert flagged == []


def _cells(text):
    return [(x.printed, x.verdict) for x in _on_page(text) if x.check == "table_cell"]


def test_wrong_percentage_is_not_explained_by_an_invented_denominator():
    # 25/200 is 12.5 %, not 14.0 %. 14.0 % would need 178 or 179 patients, which the page
    # nowhere shows and no other cell uses: reported instead of read as "another denominator".
    cells = _cells("Drug (N=200) Placebo (N=198) Nausea, n (%) 25 (14.0) 20 (10.1)")
    assert cells == [("14.0", "inconsistent"), ("10.1", "consistent")]


def test_other_population_printed_on_the_page_explains_the_cell():
    # The safety set (190 patients) is printed: 19/190 = 10.0 % is no error.
    cells = _cells("Drug (N=200) Placebo (N=198) Safety set: 190 vs 188 patients. "
                   "Nausea, n (%) 19 (10.0) 20 (10.1)")
    assert cells == [("10.0", "other_denominator"), ("10.1", "consistent")]


def test_subgroup_shared_by_several_cells_of_a_column_explains_them():
    # 150 patients answered: not printed, but both rows of the column use it.
    cells = _cells("Drug (N=200) Placebo (N=198) Answered, n (%) Yes 30 (20.0) 20 (10.1) "
                   "No 120 (80.0) 178 (89.9)")
    assert cells == [("20.0", "other_denominator"), ("10.1", "consistent"),
                     ("80.0", "other_denominator"), ("89.9", "consistent")]


def test_a_few_missing_values_explain_the_cell():
    # 47/196 = 24.0 %: four patients without a value, a common reason.
    cells = _cells("Drug (N=200) Placebo (N=198) Smoker, n (%) 47 (24.0) 20 (10.1)")
    assert cells == [("24.0", "other_denominator"), ("10.1", "consistent")]


def test_truncated_percentage_is_reported_as_truncated():
    # 15/240 = 6.25 %, printed 6.2: a rounding convention, not another denominator.
    cells = _cells("Drug (N=240) Placebo (N=238) Other, n (%) 15 (6.2) 20 (8.4)")
    assert cells == [("6.2", "truncated"), ("8.4", "consistent")]


def test_denominator_recurring_over_pages_is_a_cohort():
    # A cohort of 46 whose N stands elsewhere: three pages, each with one cell needing 46.
    rows = ["Nausea 6 (13.0) 20 (10.1)", "Fatigue 4 (8.7) 30 (15.2)", "Rash 20 (43.5) 10 (5.1)"]
    pages = {i + 1: f"Drug (N=58) Placebo (N=198) AE, n (%) {row}" for i, row in enumerate(rows)}
    verdicts = [x.verdict for x in numcheck.check(pages) if x.check == "table_cell"]
    assert verdicts == ["other_denominator", "consistent"] * 3


def test_one_arm_table_cell_that_fits_no_denominator():
    t = ("Vortherapien N = 43 n (%) Taxanhaltige Chemotherapie 14 (32.6%) AR-gerichtete Therapie 43 (100%) "
         "AAP 5 (34.9%) Radium 3 (7.0%) Docetaxel 10 (23.3%)")
    f = [x for x in numcheck.checks.one_arm_cells(1, t, numcheck.checks.header_counts(t)) if x.verdict != "consistent"]
    assert [(x.printed, x.verdict) for x in f] == [("34.9", "impossible")]


def test_one_arm_table_subgroup_and_prose_are_not_reported():
    t = ("Safety-Population (N = 40) n (%) Männlich 20 (50.0) Weiblich 20 (50.0) Ansprechen 12 (30.0) "
         "Biomarker auswertbar 25 davon positiv 10 (40.0) Tod 2 (5.0) "
         "Eine Verfärbung wurde bei 35 (63%) der behandelten Patienten beobachtet. CTCAE-Grad 2 (46.7 %)")
    f = [x for x in numcheck.checks.one_arm_cells(1, t, numcheck.checks.header_counts(t)) if x.verdict not in ("consistent", "other_denominator")]
    assert f == []


def test_n_row_header_finds_a_wrong_cell():
    t = ("Studie 281102 rADAMTS13 SoC N 49 49 Anzahl der Patienten mit UE n (%) 42 (86%) 44 (90%) "
         "Anzahl der Patienten mit SUE n (%) 1 (2%) 8 (9%) Anzahl der Patienten mit schweren UE n (%) 4 (8%) 8 (16%)")
    f = [x for x in numcheck.check({1: t}) if x.check == "table_cell" and x.verdict != "consistent"]
    assert [(x.printed, x.verdict) for x in f] == [("9", "impossible")]


def test_n_row_header_skips_event_counts_and_rounding_up():
    t = ("Liso-Cel SoC N 92 91 n (%) 76 (82.6) 50 (55.0) "
         "Anzahl an Attacken mit n (%) 1 Dosis 53 (61.6) 56 (58.9)")
    f = [x for x in numcheck.check({1: t}) if x.check == "table_cell" and x.verdict in ("impossible", "inconsistent")]
    assert f == []
