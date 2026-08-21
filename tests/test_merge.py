from tournament_pipeline.merge import merge_results
from tournament_pipeline.scrapers.base import ResultRow


def test_merge_results_dedupes_same_participant_across_sources():
    rows = [
        ResultRow(rank="1", name="Rayssa Leal", points_or_time="95.5", source_url="https://a", source_name="worldskate"),
        ResultRow(rank="1", name="Rayssa  Leal", points_or_time="95.5", source_url="https://b", source_name="wikipedia"),
    ]
    merged = merge_results(rows)
    assert len(merged) == 1
    assert merged[0].all_sources == ["worldskate", "wikipedia"]
    assert merged[0].conflicts == []


def test_merge_results_prefers_higher_priority_source():
    rows = [
        ResultRow(rank="2", name="Bob", points_or_time="80", source_url="https://a", source_name="generic"),
        ResultRow(rank="2", name="Bob", points_or_time="82", source_url="https://b", source_name="worldskate"),
    ]
    merged = merge_results(rows)
    assert len(merged) == 1
    assert merged[0].chosen_source == "worldskate"
    assert merged[0].points_or_time == "82"


def test_merge_results_flags_conflicting_points_instead_of_silently_picking():
    rows = [
        ResultRow(rank="1", name="Alice", points_or_time="100", source_url="https://a", source_name="worldskate"),
        ResultRow(rank="1", name="Alice", points_or_time="98", source_url="https://b", source_name="xgames"),
    ]
    merged = merge_results(rows)
    assert len(merged) == 1
    assert merged[0].chosen_source == "worldskate"
    assert len(merged[0].conflicts) == 1
    assert "points/time mismatch" in merged[0].conflicts[0]


def test_merge_results_sorts_by_numeric_rank():
    rows = [
        ResultRow(rank="10", name="Zed", points_or_time=None, source_url="https://a", source_name="generic"),
        ResultRow(rank="2", name="Amy", points_or_time=None, source_url="https://a", source_name="generic"),
        ResultRow(rank="1", name="Ida", points_or_time=None, source_url="https://a", source_name="generic"),
    ]
    merged = merge_results(rows)
    assert [r.name for r in merged] == ["Ida", "Amy", "Zed"]


def test_merge_results_skips_blank_names():
    rows = [
        ResultRow(rank="1", name="", points_or_time="100", source_url="https://a", source_name="generic"),
        ResultRow(rank="2", name="Real Name", points_or_time="90", source_url="https://a", source_name="generic"),
    ]
    merged = merge_results(rows)
    assert [r.name for r in merged] == ["Real Name"]
