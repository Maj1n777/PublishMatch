"""Сверка вычисленных результатов Python и Java на общем TSV."""

import csv
import subprocess
import sys
from collections import defaultdict
from pathlib import Path

from publishmatch.matching import match_publishers
from tests.test_matching import ids, read_publisher, vector


ROOT = Path(__file__).resolve().parents[1]
FIELDS = ("genre_id", "platform_id", "stage_id", "preferred_format_id", "needs_funding")


def python_rows(path):
    scenarios = defaultdict(list)
    with path.open(encoding="utf-8", newline="") as file:
        for row in csv.DictReader(file, delimiter="\t"):
            scenarios[row["case"]].append(row)

    for scenario, rows in scenarios.items():
        first = rows[0]
        project = {key: int(first[key]) for key in FIELDS}
        project["services"] = ids(first["required_services"])
        catalog = [read_publisher(row) for row in rows]
        try:
            weights = vector(map(int, first["weights"].split("|")))
            results = match_publishers(project, catalog, weights)
        except ValueError:
            for publisher in catalog:
                yield (scenario, str(publisher["id"]), "invalid", "-", "-", "-", "-", "-")
            continue

        by_id = {}
        for status, group in results.items():
            for position, row in enumerate(group, start=1):
                scores = "-" if row["scores"] is None else "|".join(
                    "?" if value is None else str(value) for value in row["scores"].values()
                )
                publisher_id = row["publisher"]["id"]
                by_id[publisher_id] = (
                    scenario, str(publisher_id), status, "|".join(row["rejected"]) or "-",
                    "|".join(row["missing"]) or "-", scores,
                    "-" if row["total"] is None else str(row["total"]),
                    str(position) if status == "ranked" else "-",
                )
        for publisher in catalog:
            yield by_id[publisher["id"]]


def main():
    path = ROOT / "tests" / "matching.tsv"
    command = ["java", "-cp", str(ROOT / "java" / "out"), "publishmatch.MatchingTest", str(path)]
    subprocess.run(command, check=True)
    java = subprocess.check_output([*command, "--emit"], encoding="utf-8")
    actual = [tuple(line.split("\t")) for line in java.splitlines()]
    expected = list(python_rows(path))
    if len(actual) != len(expected):
        sys.exit(f"Количество результатов различается. Python — {len(expected)}, Java — {len(actual)}.")
    for reference, observed in zip(expected, actual, strict=True):
        if reference != observed:
            sys.exit(f"Результаты различаются. Python — {reference!r}, Java — {observed!r}.")
    print(f"Python и Java совпали в {len(actual)} строках TSV.")


if __name__ == "__main__":
    main()
