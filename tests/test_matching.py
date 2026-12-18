import csv
import tempfile
import unittest
from collections import defaultdict
from fractions import Fraction
from pathlib import Path

from publishmatch import create_app
from publishmatch.db import get_db, init_db
from publishmatch.matching import (
    CRITERIA, check_eligibility, criterion_scores, experience_score, match_publishers,
    service_score, validate_weights, weighted_score,
)


def vector(values):
    return dict(zip(CRITERIA, values, strict=True))


EQUAL = vector([20] * 5)
GAME = dict(genre_id=1, platform_id=2, stage_id=3, preferred_format_id=4,
            needs_funding=True, services={1, 2, 3, 4})
PUBLISHER = dict(id=1, genres={1}, platforms={2}, stages={3}, formats={4},
                 provides_funding=True, services={2, 3, 4, 5}, experience={1: 1})


def ids(field):
    if field == "?":
        return None
    return set() if field == "-" else set(map(int, field.split("|")))


def read_publisher(row):
    genre = int(row["genre_id"])
    games = row["games_in_genre"]
    funding = row["provides_funding"]
    return {
        "id": int(row["publisher_id"]),
        "provides_funding": None if funding == "?" else int(funding),
        "experience": {} if games == "?" else {genre: int(games)},
        **{key: ids(row[key]) for key in ("genres", "platforms", "stages", "formats", "services")},
    }


class MatchingTests(unittest.TestCase):
    def test_control_example(self):
        scores = criterion_scores(GAME, PUBLISHER)
        self.assertEqual(scores, vector([100, 75, 100, 100, 50]))
        weights = vector([30, 25, 20, 15, 10])
        self.assertEqual(weighted_score(scores, weights), Fraction("88.75"))
        first = match_publishers(GAME, [PUBLISHER], weights)["ranked"][0]
        self.assertEqual(first["parts"], vector([30, Fraction("18.75"), 20, 15, 5]))
        self.assertEqual(first["matched_services"], {2, 3, 4})

    def test_preselection_reports_both_reasons(self):
        other = dict(PUBLISHER, platforms={3}, stages={4})
        self.assertEqual(check_eligibility(GAME, other), (["platforms", "stages"], []))
        self.assertEqual(check_eligibility(GAME, dict(other, stages=None)),
                         (["platforms"], ["stages"]))

    def test_no_candidates(self):
        for catalog in ([], [dict(PUBLISHER, stages={2})], [dict(PUBLISHER, platforms=None)]):
            self.assertEqual(match_publishers(GAME, catalog, EQUAL)["ranked"], [])

    def test_zero_on_confirmed_mismatch(self):
        other = dict(PUBLISHER, genres={2}, formats={1}, services={5},
                     provides_funding=False, experience={1: 0})
        self.assertEqual(criterion_scores(GAME, other), vector([0] * 5))

    def test_missing_and_optional_requirements(self):
        self.assertEqual(criterion_scores(GAME, {}), vector([None] * 5))
        optional = dict(GAME, services=set(), needs_funding=False)
        self.assertEqual(criterion_scores(optional, {}), vector([None, 100, None, 100, None]))
        self.assertIsNone(service_score({1}, None))
        self.assertEqual(service_score({1}, set()), 0)
        self.assertIsNone(weighted_score(criterion_scores(optional, {}), EQUAL))
        self.assertEqual(weighted_score(criterion_scores(optional, {}),
                                        vector([0, 50, 0, 50, 0])), 100)

    def test_experience_boundaries(self):
        for games, expected in [(None, None), (0, 0), (1, 50), (2, 100), (16, 100)]:
            self.assertEqual(experience_score(games), expected)

    def test_weights_invalid_even_without_publishers(self):
        for weights in [dict(EQUAL, genre=19), dict(EQUAL, genre=-1, funding=41),
                        dict(EQUAL, genre=20.1), {}, dict(EQUAL, extra=0)]:
            with self.assertRaises(ValueError):
                match_publishers(GAME, [], weights)

    def test_exact_order_before_rounding_then_by_id(self):
        game = dict(GAME, services=set(range(1000)))
        catalog = [dict(PUBLISHER, id=i, services={1} if i > 1 else set()) for i in [3, 1, 2]]
        result = match_publishers(game, catalog, vector([99, 1, 0, 0, 0]))
        self.assertEqual([r["publisher"]["id"] for r in result["ranked"]], [2, 3, 1])
        self.assertEqual(result["ranked"][0]["total"], Fraction("99.001"))

    def test_shared_tsv(self):
        cases = defaultdict(list)
        with Path(__file__).with_name("matching.tsv").open(encoding="utf-8", newline="") as file:
            for row in csv.DictReader(file, delimiter="\t"):
                cases[row["case"]].append(row)
        self.assertIn("control", cases)
        for case, rows in cases.items():
            with self.subTest(case=case):
                first = rows[0]
                game = {key: int(first[key]) for key in
                        ("genre_id", "stage_id", "platform_id", "preferred_format_id", "needs_funding")}
                game["services"] = ids(first["required_services"])
                weights = vector(map(int, first["weights"].split("|")))
                publishers = [read_publisher(row) for row in rows]
                if first["status"] == "invalid":
                    with self.assertRaises(ValueError):
                        validate_weights(weights)
                    continue
                groups = match_publishers(game, publishers, weights)
                self.assertEqual(sum(map(len, groups.values())), len(rows))
                for row in rows:
                    group = groups[row["status"]]
                    position = next(i for i, item in enumerate(group)
                                    if item["publisher"]["id"] == int(row["publisher_id"]))
                    actual = group[position]
                    for key in ("rejected", "missing"):
                        self.assertEqual("|".join(actual[key]) or "-", row[key])
                    scores = None if row["scores"] == "-" else vector(
                        None if s == "?" else Fraction(s) for s in row["scores"].split("|")
                    )
                    self.assertEqual(actual["scores"], scores)
                    total = None if row["total"] == "-" else Fraction(row["total"])
                    self.assertEqual(actual["total"], total)
                    if row["status"] == "ranked":
                        self.assertEqual(position + 1, int(row["rank"]))


class MatchingPageTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.app = create_app({"TESTING": True, "DATABASE": Path(folder.name) / "test.sqlite3"})
        with self.app.app_context():
            init_db()
        self.client = self.app.test_client()

    def test_demo_and_recalculation_without_write(self):
        html = self.client.get("/matching?project_id=1").get_data(as_text=True)
        for label in ["Маяк Семи Морей", "100,00%", "Недостаточно данных · 1",
                      "Исключены из подбора · 4", "Не поддерживает платформу",
                      "Не принимает проекты", 'href="/publishers/1"']:
            self.assertIn(label, html)
        query = {"weight_" + key: value for key, value in vector([40, 20, 20, 20, 0]).items()}
        query["project_id"] = 1
        html = self.client.get("/matching", query_string=query).get_data(as_text=True)
        self.assertIn("В рейтинге — 2", html)
        self.assertIn("40,00%", html)
        self.assertIn("Нет данных", html)
        with self.app.app_context():
            saved = get_db().execute("SELECT * FROM project_weights WHERE project_id=1").fetchone()
            self.assertEqual(tuple(saved), (1, 20, 20, 20, 20, 20))

    def test_invalid_query(self):
        for genre in ["-1", "19", "0.5", "", "abc"]:
            params = {"weight_" + key: "20" for key in CRITERIA}
            params["weight_genre"] = genre
            response = self.client.get("/matching", query_string=params)
            self.assertEqual(response.status_code, 422)
            self.assertNotIn("Рейтинг издателей", response.get_data(as_text=True))
        self.assertEqual(self.client.get("/matching?project_id=900").status_code, 404)

    def test_missing_data_in_database(self):
        with self.app.app_context():
            db = get_db()
            with db:
                db.execute("DELETE FROM publisher_services WHERE publisher_id=2")
                db.execute("DELETE FROM publisher_stages WHERE publisher_id=6")
        html = self.client.get("/matching?project_id=2").get_data(as_text=True)
        self.assertIn("Недостаточно данных · 2", html)
        self.assertIn("Нет издателей для рейтинга", html)
        self.assertIn("Принимаемые стадии разработки", html)
        self.assertNotIn('class="total"', html)

    def test_empty_projects(self):
        with self.app.app_context():
            db = get_db()
            with db:
                db.execute("DELETE FROM projects")
        self.assertIn("создайте проект", self.client.get("/matching").get_data(as_text=True))
