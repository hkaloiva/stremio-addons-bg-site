import csv

from tournament_pipeline.enrichment import EnrichmentResult
from tournament_pipeline.merge import MergedRow
from tournament_pipeline.output import (
    format_enrichment_summary,
    slugify_filename,
    write_enrichment_csv,
    write_results_csv,
)


def test_slugify_filename():
    assert slugify_filename("World Cup Skateboarding Park Doha 2025") == "world-cup-skateboarding-park-doha-2025"
    assert slugify_filename("  ") == "tournament"


def test_write_results_csv_uses_exact_schema_and_blank_comment_by_default(tmp_path):
    rows = [
        MergedRow(rank="1", name="Alice", points_or_time="100", chosen_source="worldskate"),
        MergedRow(rank="2", name="Bob", points_or_time="90", chosen_source="worldskate"),
    ]
    path = write_results_csv(rows, tmp_path, "Test Cup 2025")
    assert path.name == "test-cup-2025.csv"

    with path.open(newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        assert reader.fieldnames == ["Rank", "Participant", "Points", "Comment"]
        read_rows = list(reader)

    assert read_rows[0] == {"Rank": "1", "Participant": "Alice", "Points": "100", "Comment": ""}
    assert read_rows[1] == {"Rank": "2", "Participant": "Bob", "Points": "90", "Comment": ""}


def test_write_results_csv_applies_explicit_high_confidence_comment(tmp_path):
    rows = [MergedRow(rank="1", name="Alice", points_or_time="100", chosen_source="worldskate")]
    path = write_results_csv(rows, tmp_path, "Test Cup 2025", comments={"Alice": "Q"})

    with path.open(newline="", encoding="utf-8") as f:
        read_rows = list(csv.DictReader(f))
    assert read_rows[0]["Comment"] == "Q"


def test_write_enrichment_csv_surfaces_dob_gender_nationality(tmp_path):
    results = [
        EnrichmentResult(name="Alice", found=True, dob="2005-01-01", gender="F", nationality="BRA"),
        EnrichmentResult(name="Bob", found=False, notes="no matching profile found"),
    ]
    path = write_enrichment_csv(results, tmp_path, "Test Cup 2025")
    assert path.name == "test-cup-2025-enrichment.csv"

    with path.open(newline="", encoding="utf-8") as f:
        read_rows = list(csv.DictReader(f))

    assert read_rows[0]["DOB"] == "2005-01-01"
    assert read_rows[0]["Found"] == "yes"
    assert read_rows[1]["Found"] == "no"
    assert read_rows[1]["Notes"] == "no matching profile found"


def test_format_enrichment_summary_lists_missing_participants():
    results = [
        EnrichmentResult(name="Alice", found=True, dob="2005-01-01"),
        EnrichmentResult(name="Bob", found=False),
    ]
    summary = format_enrichment_summary(results)
    assert "1/2" in summary
    assert "Bob" in summary
