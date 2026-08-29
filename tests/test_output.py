import csv

from tournament_pipeline.merge import MergedRow
from tournament_pipeline.output import slugify_filename, write_results_csv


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
