import csv

from tournament_pipeline.spocoto import apply_progression_comments, write_results_csv


def test_apply_progression_comments_final_event_adds_medals():
    rows = [
        {"Rank": "1", "Participant": "A", "Points": "100", "Comment": ""},
        {"Rank": "2", "Participant": "B", "Points": "90", "Comment": ""},
        {"Rank": "3", "Participant": "C", "Points": "80", "Comment": ""},
        {"Rank": "4", "Participant": "D", "Points": "70", "Comment": ""},
    ]
    out = apply_progression_comments(rows, is_final_event=True)
    comments = {r["Participant"]: r["Comment"] for r in out}
    assert comments == {"A": "Gold", "B": "Silver", "C": "Bronze", "D": ""}


def test_apply_progression_comments_non_final_event_adds_q():
    rows = [
        {"Rank": "1", "Participant": "A", "Points": "100", "Comment": ""},
        {"Rank": "8", "Participant": "B", "Points": "50", "Comment": ""},
        {"Rank": "9", "Participant": "C", "Points": "40", "Comment": ""},
    ]
    out = apply_progression_comments(rows, is_final_event=False, qualifying_places=8)
    comments = {r["Participant"]: r["Comment"] for r in out}
    assert comments == {"A": "Q", "B": "Q", "C": ""}


def test_apply_progression_comments_never_overwrites_existing_comment():
    rows = [{"Rank": "1", "Participant": "A", "Points": "100", "Comment": "DNS"}]
    out = apply_progression_comments(rows, is_final_event=True)
    assert out[0]["Comment"] == "DNS"


def test_write_results_csv_roundtrip(tmp_path):
    rows = [
        {"Rank": "1", "Participant": "A", "Points": "100", "Comment": "Gold"},
        {"Rank": "2", "Participant": "B", "Points": "90", "Comment": "Silver"},
    ]
    out_path = tmp_path / "out" / "event.csv"
    write_results_csv(rows, out_path)

    with out_path.open(newline="", encoding="utf-8") as f:
        read_back = list(csv.DictReader(f))

    assert read_back == rows
