import json
from pathlib import Path

import pytest

from mina.history import build_ranking, load_history, save_match


MATCH = {
    "timestamp": "2026-11-26T14:30:00+00:00",
    "difficulty": "medium",
    "results": [
        {"name": "Ada", "score": 17, "place": 1},
        {"name": "Grace", "score": 17, "place": 1},
        {"name": "Linus", "score": 9, "place": 3},
    ],
}


def test_missing_history_is_empty(tmp_path: Path) -> None:
    assert load_history(tmp_path / "history.json") == ([], None)


def test_save_and_load_round_trip_appends_matches(tmp_path: Path) -> None:
    path = tmp_path / "history.json"
    second_match = {
        "timestamp": "2026-11-27T09:00:00",
        "difficulty": "hard",
        "results": [{"name": "Ada", "score": 4, "place": 1}, {"name": "Grace", "score": 2, "place": 2}],
    }

    save_match(path, MATCH)
    save_match(path, second_match)

    records, warning = load_history(path)
    assert warning is None
    assert records == [MATCH, second_match]
    assert json.loads(path.read_text(encoding="utf-8")) == [MATCH, second_match]


def test_corrupt_json_returns_empty_history_and_warning(tmp_path: Path) -> None:
    path = tmp_path / "history.json"
    path.write_text("{broken", encoding="utf-8")

    records, warning = load_history(path)

    assert records == []
    assert warning


@pytest.mark.parametrize(
    "invalid_match",
    [
        {},
        {**MATCH, "timestamp": "yesterday"},
        {**MATCH, "difficulty": "impossible"},
        {**MATCH, "difficulty": []},
        {**MATCH, "results": "not a list"},
        {
            **MATCH,
            "results": [
                {"name": "Ada", "score": True, "place": 1},
                {"name": "Grace", "score": 17, "place": 2},
            ],
        },
        {
            **MATCH,
            "results": [
                {"name": "Ada", "score": 17, "place": 0},
                {"name": "Grace", "score": 17, "place": 1},
            ],
        },
    ],
)
def test_invalid_history_schema_returns_empty_and_warning(
    tmp_path: Path, invalid_match: dict
) -> None:
    path = tmp_path / "history.json"
    path.write_text(json.dumps([invalid_match]), encoding="utf-8")

    records, warning = load_history(path)

    assert records == []
    assert warning


def test_non_list_history_json_returns_warning(tmp_path: Path) -> None:
    path = tmp_path / "history.json"
    path.write_text(json.dumps({"match": MATCH}), encoding="utf-8")

    records, warning = load_history(path)

    assert records == []
    assert warning


def test_ranking_counts_tied_wins_and_sorts_by_wins_best_then_total_score() -> None:
    matches = [
        MATCH,
        {
            "timestamp": "2026-11-27T09:00:00",
            "difficulty": "easy",
            "results": [
                {"name": "Ada", "score": 100, "place": 1},
                {"name": "Bea", "score": 100, "place": 1},
                {"name": "Edsger", "score": 100, "place": 1},
                {"name": "Linus", "score": 5, "place": 3},
            ],
        },
        {
            "timestamp": "2026-11-28T09:00:00",
            "difficulty": "hard",
            "results": [
                {"name": "Diane", "score": 110, "place": 1},
                {"name": "Bea", "score": 4, "place": 2},
                {"name": "Edsger", "score": 2, "place": 3},
            ],
        },
    ]

    assert build_ranking(matches) == [
        {"name": "Ada", "games": 2, "wins": 2, "best_score": 100, "total_score": 117},
        {"name": "Diane", "games": 1, "wins": 1, "best_score": 110, "total_score": 110},
        {"name": "Bea", "games": 2, "wins": 1, "best_score": 100, "total_score": 104},
        {"name": "Edsger", "games": 2, "wins": 1, "best_score": 100, "total_score": 102},
        {"name": "Grace", "games": 1, "wins": 1, "best_score": 17, "total_score": 17},
        {"name": "Linus", "games": 2, "wins": 0, "best_score": 9, "total_score": 14},
    ]


def test_ranking_orders_wins_before_best_and_total_score() -> None:
    matches = [
        {
            "timestamp": "2026-11-26T14:30:00",
            "difficulty": "medium",
            "results": [
                {"name": "OneWin", "score": 4, "place": 1},
                {"name": "HighScore", "score": 100, "place": 2},
                {"name": "LowerScore", "score": 50, "place": 3},
            ],
        },
        {
            "timestamp": "2026-11-27T14:30:00",
            "difficulty": "medium",
            "results": [
                {"name": "HighScore", "score": 100, "place": 1},
                {"name": "LowerScore", "score": 50, "place": 2},
                {"name": "OneWin", "score": 1, "place": 3},
            ],
        },
        {
            "timestamp": "2026-11-28T14:30:00",
            "difficulty": "medium",
            "results": [
                {"name": "OneWin", "score": 0, "place": 1},
                {"name": "HighScore", "score": 100, "place": 2},
                {"name": "LowerScore", "score": 50, "place": 3},
            ],
        },
    ]

    ranking = build_ranking(matches)

    assert [entry["name"] for entry in ranking] == ["OneWin", "HighScore", "LowerScore"]
    assert ranking[1]["best_score"] == 100
    assert ranking[1]["total_score"] == 300
    assert ranking[2]["best_score"] == 50
    assert ranking[2]["total_score"] == 150


def test_empty_ranking_is_empty() -> None:
    assert build_ranking([]) == []
