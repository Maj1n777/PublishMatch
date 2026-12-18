import tempfile
import unittest
from pathlib import Path

from publishmatch import create_app
from publishmatch.db import get_db, init_db


PROJECT = {
    "title": "Станция Луна", "description": "Симулятор базы", "genre_id": "6",
    "platform_id": "1", "stage_id": "2", "preferred_format_id": "3",
    "needs_funding": "1", "services": ["1", "3"],
}
PUBLISHER = {
    "name": "Космическое перо", "description": "Игры для ПК", "provides_funding": "1",
    "genres": ["1", "6"], "games_1": "11", "games_6": "0", "services": ["2", "4"],
    "platforms": ["1", "2"], "formats": ["2"], "stages": ["1", "3"],
}


class ManagementTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.app = create_app({"TESTING": True, "DATABASE": Path(temp.name) / "test.sqlite3"})
        with self.app.app_context():
            init_db()
        self.client = self.app.test_client()
        self.client.get("/")
        with self.client.session_transaction() as session:
            self.token = session["csrf"]

    def post(self, url, data, status=200):
        response = self.client.post(url, data=dict(data, csrf=self.token), follow_redirects=True)
        self.assertEqual(response.status_code, status)
        return response.get_data(as_text=True)

    def rows(self, sql, args=()):
        with self.app.app_context():
            return [tuple(row) for row in get_db().execute(sql, args)]

    def snapshot(self):
        with self.app.app_context():
            return list(get_db().iterdump())

    def test_form_titles_and_references(self):
        with self.app.app_context():
            db = get_db()
            with db:
                db.execute("INSERT INTO genres (name) VALUES ('Визуальная новелла')")
        for path, heading in [
            ("/projects/new", "Новый проект"), ("/projects/1/edit", "Редактирование проекта"),
            ("/publishers/new", "Новый издатель"),
            ("/publishers/1/edit", "Редактирование издателя"),
        ]:
            with self.subTest(path=path):
                html = self.client.get(path).get_data(as_text=True)
                self.assertIn(f"<h1>{heading}</h1>", html)
                self.assertIn("Визуальная новелла", html)
                self.assertIn('name="csrf"', html)

    def test_project_lifecycle(self):
        html = self.post("/projects/new", PROJECT)
        self.assertIn("Проект добавлен", html)
        self.assertIn("Станция Луна", html)
        self.assertIn("Станция Луна", self.client.get("/").get_data(as_text=True))
        self.assertEqual(self.rows("SELECT * FROM project_weights WHERE project_id=3"),
                         [(3, 20, 20, 20, 20, 20)])
        self.assertEqual(self.rows("SELECT * FROM project_services WHERE project_id=3"),
                         [(3, 1), (3, 3)])
        edit = dict(PROJECT, title="Луна-2", services=["2"], genre_id="1", stage_id="3",
                    platform_id="2", preferred_format_id="1", weight_genre="40",
                    weight_marketing="10", weight_experience="10", weight_funding="20",
                    weight_cooperation="20")
        del edit["needs_funding"]
        html = self.post("/projects/3/edit", edit)
        self.assertIn("Луна-2", html)
        self.assertIn("Локализация", html)
        self.assertIn("40%", html)
        self.assertEqual(self.rows("""SELECT genre_id, stage_id, platform_id, preferred_format_id,
                                   needs_funding, is_demo FROM projects WHERE id=3"""),
                         [(1, 3, 2, 1, 0, 0)])
        self.assertEqual(self.rows("SELECT * FROM project_services WHERE project_id=3"), [(3, 2)])
        self.assertIn("Проект удалён", self.post("/projects/3/delete", {"confirm": "1"}))
        for table in ("project_weights", "project_services"):
            self.assertFalse(self.rows(f"SELECT * FROM {table} WHERE project_id=3"))
        self.assertEqual(self.client.get("/projects/3").status_code, 404)

    def test_publisher_lifecycle(self):
        html = self.post("/publishers/new", PUBLISHER)
        self.assertIn("Издатель добавлен", html)
        self.assertNotIn("Вымышленный издатель", html)
        self.assertEqual(self.rows("SELECT * FROM publisher_genres WHERE publisher_id=7"),
                         [(7, 1, 11), (7, 6, 0)])
        edit = dict(PUBLISHER, name="Орбита", genres=["6"], games_6="9", platforms=["3"],
                    stages=["2"], services=["1"], formats=["1", "3"])
        del edit["provides_funding"]
        html = self.post("/publishers/7/edit", edit)
        self.assertIn("Орбита", html)
        self.assertIn("Не предоставляется", html)
        self.assertIn("Мобильные устройства", html)
        links = {
            "genres": [(7, 6, 9)], "platforms": [(7, 3)], "stages": [(7, 2)],
            "formats": [(7, 1), (7, 3)], "services": [(7, 1)],
        }
        for table, rows in links.items():
            self.assertEqual(self.rows(f"SELECT * FROM publisher_{table} WHERE publisher_id=7"), rows)
        self.assertIn("Издатель удалён", self.post("/publishers/7/delete", {"confirm": "1"}))
        self.assertEqual(self.client.get("/publishers/7").status_code, 404)
        for table in links:
            self.assertFalse(self.rows(f"SELECT * FROM publisher_{table} WHERE publisher_id=7"))
        self.assertFalse(self.rows("PRAGMA foreign_key_check"))

    def test_demo_label_survives_edit(self):
        html = self.post("/publishers/1/edit", dict(PUBLISHER, is_demo="0"))
        self.assertIn("Вымышленный издатель", html)
        self.assertEqual(self.rows("SELECT is_demo FROM publishers WHERE id=1"), [(1,)])

    def test_search_and_filters(self):
        for params, names in [
            ({"q": " мАяК "}, ["Маяк Семи Морей"]),
            ({"genre": "3"}, ["Лисья Орбита"]),
            ({"platform": "3"}, ["Кубик Севера", "Соты Луны"]),
            ({"genre": "1", "platform": "3"}, ["Соты Луны"]),
            ({"genre": "2", "platform": "3", "q": "КУБ"}, ["Кубик Севера"]),
            ({"q": "%"}, []),
        ]:
            with self.subTest(params=params):
                html = self.client.get("/publishers", query_string=params).get_data(as_text=True)
                self.assertIn(f"Найдено издателей — {len(names)}", html)
                for name in names:
                    self.assertIn(name, html)
        self.assertEqual(self.client.get("/publishers?genre=999").status_code, 400)

    def test_invalid_forms_leave_database_intact(self):
        before = self.snapshot()
        for path, values in [
            ("/projects/new", dict(PROJECT, title="   ")),
            ("/projects/new", dict(PROJECT, services=["1", "1"])),
            ("/projects/1/edit", dict(PROJECT, platform_id="999")),
            ("/projects/1/edit", dict(PROJECT, weight_genre="60")),
            ("/publishers/new", dict(PUBLISHER, name="Маяк Семи Морей")),
            ("/publishers/1/edit", dict(PUBLISHER, platforms=[])),
            ("/publishers/new", dict(PUBLISHER, games_1="-1")),
            ("/publishers/new", dict(PUBLISHER, games_1="2.5")),
            ("/publishers/new", dict(PUBLISHER, genres=["9"])),
            ("/publishers/new", dict(PUBLISHER, provides_funding="yes")),
        ]:
            with self.subTest(path=path, values=values):
                html = self.post(path, values, 422)
                self.assertIn('role="alert"', html)
                self.assertIn(values["description"], html)
                self.assertEqual(before, self.snapshot())

    def test_transaction_rolls_back_after_link_failure(self):
        with self.app.app_context():
            get_db().execute("""
                CREATE TRIGGER reject_link BEFORE INSERT ON publisher_services
                BEGIN SELECT RAISE(ABORT, 'link failed'); END
            """)
        before = self.snapshot()
        self.post("/publishers/1/edit", PUBLISHER, 422)
        self.assertEqual(self.snapshot(), before)

    def test_confirmation_and_csrf(self):
        before = self.snapshot()
        for url in ("/projects/1/delete", "/publishers/1/delete"):
            self.assertIn("Да, удалить", self.client.get(url).get_data(as_text=True))
            self.post(url, {}, 400)
            self.assertEqual(self.client.post(url, data={"confirm": "1"}).status_code, 400)
        self.assertEqual(before, self.snapshot())

    def test_offer_restricts_publisher_but_cascades_with_project(self):
        with self.app.app_context():
            db = get_db()
            with db:
                db.execute("""
                    INSERT INTO offers (project_id, publisher_id, funding_minor_units, currency,
                        developer_share_percent, ip_terms, marketing_commitments, duration_months)
                    VALUES (1, 1, 0, 'RUB', 70, 'У автора', 'Трейлер', 12)
                """)
        html = self.post("/publishers/1/delete", {"confirm": "1"}, 409)
        self.assertIn("Удаление недоступно", html)
        self.assertTrue(self.rows("SELECT id FROM publishers WHERE id=1"))
        self.assertIn("предложения (1)", self.client.get("/projects/1/delete").get_data(as_text=True))
        self.post("/projects/1/delete", {"confirm": "1"})
        self.assertFalse(self.rows("SELECT * FROM offers"))
        self.assertFalse(self.rows("PRAGMA foreign_key_check"))
