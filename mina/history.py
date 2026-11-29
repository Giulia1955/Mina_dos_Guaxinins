from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime
import json
import os
from pathlib import Path
import tempfile
from typing import Any


_DIFFICULTIES = {"easy", "medium", "hard"}


def _is_valid_match(match: object) -> bool:
	if not isinstance(match, dict):
		return False

	timestamp = match.get("timestamp")
	if not isinstance(timestamp, str) or "T" not in timestamp:
		return False
	try:
		datetime.fromisoformat(timestamp)
	except ValueError:
		return False

	difficulty = match.get("difficulty")
	if not isinstance(difficulty, str) or difficulty not in _DIFFICULTIES:
		return False

	results = match.get("results")
	if not isinstance(results, list) or len(results) < 2:
		return False

	names: set[str] = set()
	for result in results:
		if not isinstance(result, dict):
			return False
		name = result.get("name")
		score = result.get("score")
		place = result.get("place")
		if not isinstance(name, str) or not name.strip() or name in names:
			return False
		if isinstance(score, bool) or not isinstance(score, int) or score < 0:
			return False
		if isinstance(place, bool) or not isinstance(place, int):
			return False
		if not 1 <= place <= len(results):
			return False
		names.add(name)

	return True


def load_history(path: Path) -> tuple[list[dict], str | None]:
	"""Load match records, treating missing or malformed history as empty."""
	try:
		contents = path.read_text(encoding="utf-8")
	except FileNotFoundError:
		return [], None
	except (OSError, UnicodeDecodeError) as error:
		return [], f"Could not read match history: {error}"

	try:
		records = json.loads(contents)
	except json.JSONDecodeError as error:
		return [], f"Could not parse match history: {error}"

	if not isinstance(records, list) or any(
		not _is_valid_match(record) for record in records
	):
		return [], "Match history has an invalid schema; starting with empty history."

	return records, None


def save_match(path: Path, match: dict) -> None:
	"""Append a validated match record and atomically replace the JSON file."""
	if not _is_valid_match(match):
		raise ValueError("Match record does not match the history schema.")

	records, _warning = load_history(path)
	records.append(match)
	path.parent.mkdir(parents=True, exist_ok=True)
	temporary_path: Path | None = None
	try:
		with tempfile.NamedTemporaryFile(
			mode="w",
			encoding="utf-8",
			dir=path.parent,
			prefix=f".{path.name}.",
			suffix=".tmp",
			delete=False,
		) as temporary_file:
			temporary_path = Path(temporary_file.name)
			json.dump(records, temporary_file, ensure_ascii=False, indent=2)
			temporary_file.write("\n")
			temporary_file.flush()
			os.fsync(temporary_file.fileno())
		os.replace(temporary_path, path)
	finally:
		if temporary_path is not None:
			temporary_path.unlink(missing_ok=True)


def build_ranking(matches: Sequence[dict]) -> list[dict]:
	"""Aggregate results by exact player name and apply ranking tie-breakers."""
	aggregates: dict[str, dict[str, Any]] = {}
	for match in matches:
		if not _is_valid_match(match):
			raise ValueError("Match record does not match the history schema.")
		for result in match["results"]:
			name = result["name"]
			score = result["score"]
			entry = aggregates.setdefault(
				name,
				{
					"name": name,
					"games": 0,
					"wins": 0,
					"best_score": score,
					"total_score": 0,
				},
			)
			entry["games"] += 1
			entry["wins"] += result["place"] == 1
			entry["best_score"] = max(entry["best_score"], score)
			entry["total_score"] += score

	return sorted(
		aggregates.values(),
		key=lambda entry: (
			-entry["wins"],
			-entry["best_score"],
			-entry["total_score"],
		),
	)
