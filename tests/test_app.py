import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from publishmatch import create_app
from publishmatch.db import get_db, init_db


class PublishMatchTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "test.sqlite3"
        self.app = create_app({"TESTING": True, "DATABASE": self.path})
        with self.app.app_context():
            init_db()

    def test_database_and_demo_records(self):
        self.assertTrue(self.path.is_file())
        with self.app.app_context():
            db = get_db()
            self.assertEqual(db.execute("PRAGMA integrity_check").fetchone()[0], "ok")
            self.assertEqual(db.execute("PRAGMA foreign_key_check").fetchall(), [])
            for table, expected in [("projects", 2), ("publishers", 6)]:
                count = db.execute(
                    f"SELECT COUNT(*) FROM {table} WHERE is_demo = 1"
                ).fetchone()[0]
                self.assertEqual(count, expected)
            self.assertEqual(db.execute("SELECT COUNT(*) FROM project_weights").fetchone()[0], 2)
            for table in ["publisher_genres", "publisher_services", "publisher_platforms",
                          "publisher_stages", "publisher_formats"]:
                count = db.execute(
                    f"SELECT COUNT(DISTINCT publisher_id) FROM {table}"
                ).fetchone()[0]
                self.assertEqual(count, 6)

    def test_repeat_initialization(self):
        with self.app.app_context():
            db = get_db()
            with db:
                db.execute("UPDATE projects SET title = 'Правка' WHERE id = 1")
                db.execute("DELETE FROM projects WHERE id = 2")
                db.execute("INSERT INTO genres (name) VALUES ('Новый жанр')")
            before = list(db.iterdump())
            init_db()
            self.assertEqual(list(db.iterdump()), before)
            self.assertEqual(db.execute("SELECT COUNT(*) FROM project_weights").fetchone()[0], 1)

    def test_failed_seed_rolls_back(self):
        def fail(db):
            db.execute("INSERT INTO genres (name) VALUES ('Временный жанр')")
            raise RuntimeError

        with self.app.app_context():
            with patch("publishmatch.db.seed_demo", fail), self.assertRaises(RuntimeError):
                init_db()
            row = get_db().execute("SELECT id FROM genres WHERE name = 'Временный жанр'")
            self.assertIsNone(row.fetchone())

    def test_constraints_on_new_connections(self):
        for _ in range(2):
            with self.app.app_context():
                db = get_db()
                self.assertEqual(db.execute("PRAGMA foreign_keys").fetchone()[0], 1)
                for sql in [
                    "UPDATE projects SET platform_id = -1",
                    "UPDATE project_weights SET marketing = 99",
                    "UPDATE publisher_genres SET games_published = -1",
                    "INSERT INTO project_services SELECT * FROM project_services LIMIT 1",
                ]:
                    with self.subTest(sql=sql), self.assertRaises(sqlite3.IntegrityError):
                        db.execute(sql)

    def test_homepage_and_offer(self):
        client = self.app.test_client()
        response = client.get("/")
        self.assertEqual(response.status_code, 200)
        html = response.get_data(as_text=True)
        for label in ["PublishMatch", "Flask запущен", "SQLite подключена", "вымышлены",
                      "<dd>2</dd>", "<dd>6</dd>", "<dd>0</dd>"]:
            self.assertIn(label, html)

        with self.app.app_context():
            db = get_db()
            with db:
                db.execute("""
                    INSERT INTO offers (project_id, publisher_id, funding_minor_units,
                        currency, developer_share_percent, ip_terms,
                        marketing_commitments, duration_months)
                    VALUES (1, 1, 100000, 'RUB', 70.5, 'У автора', 'Трейлер', 12)
                """)
                with self.assertRaises(sqlite3.IntegrityError):
                    db.execute("UPDATE offers SET developer_share_percent = 101")
        self.assertIn("<dd>1</dd>", client.get("/").get_data(as_text=True))
