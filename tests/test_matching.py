from tournament_pipeline.matching import (
    find_likely_duplicates,
    normalize_country,
    normalize_name,
)


def test_normalize_name_strips_diacritics_and_case():
    assert normalize_name("José Núñez") == "jose nunez"
    assert normalize_name("JOSE NUNEZ") == "jose nunez"


def test_normalize_name_flips_last_first_order():
    assert normalize_name("Smith, John") == "john smith"


def test_normalize_name_collapses_whitespace():
    assert normalize_name("  John   Smith  ") == "john smith"


def test_normalize_country_aliases():
    assert normalize_country("Côte d'Ivoire") == "ivory coast"
    assert normalize_country("cote d'ivoire") == "ivory coast"
    assert normalize_country("USA") == "united states"


def test_find_likely_duplicates_flags_diacritic_and_order_variants():
    names = ["José Núñez", "Jose Nunez", "Nunez, Jose", "Someone Else Entirely"]
    candidates = find_likely_duplicates(names, threshold=90.0)

    pairs = {frozenset((c.name_a, c.name_b)) for c in candidates}
    assert frozenset({"José Núñez", "Jose Nunez"}) in pairs
    assert frozenset({"José Núñez", "Nunez, Jose"}) in pairs
    assert all("Someone Else Entirely" not in p for p in pairs)


def test_find_likely_duplicates_empty_input():
    assert find_likely_duplicates([]) == []
