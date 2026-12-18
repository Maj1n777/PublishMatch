import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from publishmatch import create_app
from publishmatch.db import get_db, init_db
from publishmatch.seed import DEMO_OFFER_PREFIX


OFFER = {
    "project_id": "2", "publisher_id": "2", "amount": "123456,78", "currency": "rub",
    "developer_share_percent": "72,5", "duration_months": "12",
    "ip_terms": "Права у студии", "marketing_commitments": "Трейлер и реклама",
    "additional_terms": "",
}


class OfferTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.app = create_app({"TESTING": True, "DATABASE": Path(temp.name) / "offers.sqlite3"})
        with self.app.app_context():
            init_db()
        self.client = self.app.test_client()
        self.client.get("/offers")
        with self.client.session_transaction() as session:
            self.csrf = session["csrf"]

    def post(self, url, data, status=200):
        response = self.client.post(url, data=dict(data, csrf=self.csrf), follow_redirects=True)
        self.assertEqual(response.status_code, status)
        return response.get_data(as_text=True)

    def rows(self, sql="SELECT * FROM offers ORDER BY id"):
        with self.app.app_context():
            return [tuple(row) for row in get_db().execute(sql)]

    def compare(self, ids, project_id="1"):
        return self.client.get("/offers/compare", query_string={
            "project_id": project_id, "offer_id": ids,
        })

    def test_create_and_filter(self):
        page = self.post("/offers/new", OFFER)
        self.assertIn("Предложение добавлено", page)
        self.assertIn("Сад из шестерёнок", page)
        self.assertIn("Кубик Севера", page)
        self.assertIn("123\u202f456,78 RUB", page)
        self.assertIn("72,5%", page)
        self.assertIn("Не указано", page)
        self.assertNotIn("Вымышленное демонстрационное предложение", page)
        self.assertEqual(self.rows()[-1][1:], (
            2, 2, 12345678, "RUB", 72.5, "Права у студии", "Трейлер и реклама", 12, "",
        ))
        page = self.client.get("/offers?project_id=2").get_data(as_text=True)
        self.assertIn("Кубик Севера", page)
        self.assertNotIn("Маяк Семи Морей", page)
        self.assertIn("<dd>4</dd>", self.client.get("/").get_data(as_text=True))

    def test_edit_changes_links_and_terms(self):
        self.post("/offers/new", OFFER)
        page = self.client.get("/offers/4/edit").get_data(as_text=True)
        self.assertIn('value="123456.78"', page)
        self.assertIn('value="72.5"', page)
        edited = dict(OFFER, project_id="1", publisher_id="4", amount="0", currency="EUR",
                      developer_share_percent="100", duration_months="36", ip_terms="Лицензия",
                      marketing_commitments="Фестивали", additional_terms="Этап 1\nЭтап 2")
        page = self.post("/offers/4/edit", edited)
        self.assertIn("Предложение сохранено", page)
        self.assertIn("0,00 EUR", page)
        self.assertEqual(self.rows()[-1], (4, 1, 4, 0, "EUR", 100, "Лицензия",
                                           "Фестивали", 36, "Этап 1\nЭтап 2"))
        self.assertFalse(self.rows("PRAGMA foreign_key_check"))

    def test_delete_requires_confirmation(self):
        self.post("/offers/new", OFFER)
        url = "/offers/4/delete"
        self.assertIn("Да, удалить", self.client.get(url).get_data(as_text=True))
        self.post(url, {}, 400)
        self.assertEqual(self.client.post(url, data={"confirm": "1"}).status_code, 400)
        self.assertEqual(len(self.rows()), 4)
        self.assertIn("Предложение удалено", self.post(url, {"confirm": "1"}))
        self.assertEqual(self.client.get("/offers/4").status_code, 404)
        self.assertEqual(len(self.rows()), 3)
        self.assertEqual(self.client.get("/projects/2").status_code, 200)
        self.assertEqual(self.client.get("/publishers/2").status_code, 200)

    def test_required_fields_and_foreign_keys(self):
        before = self.rows()
        for key in OFFER.keys() - {"additional_terms"}:
            with self.subTest(field=key):
                self.post("/offers/new", dict(OFFER, **{key: " "}), 422)
        for key in ("publisher_id", "project_id"):
            self.post("/offers/1/edit", dict(OFFER, **{key: "999999"}), 422)
        self.assertEqual(self.rows(), before)

    def test_invalid_funding_and_currency(self):
        before = self.rows()
        for value in ["-1", "-0.01", "0.001", "NaN", "1e10", "92233720368547758.08", "1,2.3"]:
            with self.subTest(value=value):
                self.post("/offers/new", dict(OFFER, amount=value), 422)
        for code in ["R", "РУБ", "A10", "EURO", "JPY"]:
            self.post("/offers/new", dict(OFFER, currency=code), 422)
        self.assertEqual(self.rows(), before)

    def test_invalid_share_and_duration(self):
        before = self.rows()
        for value in ["-1", "100.01", "NaN", "Infinity", "0.1.1"]:
            self.post("/offers/2/edit", dict(OFFER, developer_share_percent=value), 422)
        for value in ["0", "-1", "1.5", "many"]:
            self.post("/offers/2/edit", dict(OFFER, duration_months=value), 422)
        self.assertEqual(self.rows(), before)

    def test_prefill_from_project_and_publisher(self):
        for kind, field in [("projects", "project_id"), ("publishers", "publisher_id")]:
            url = f"/offers/new?{field}=2"
            self.assertIn(url, self.client.get(f"/{kind}/2").get_data(as_text=True))
            self.assertIn('value="2" selected', self.client.get(url).get_data(as_text=True))

    def test_compare_two_three_and_four(self):
        self.post("/offers/new", dict(OFFER, project_id="1", additional_terms="<договор>" * 100))
        for count in (2, 3, 4):
            response = self.compare([4, 1, 3, 2][:count])
            self.assertEqual(response.status_code, 200)
            page = response.get_data(as_text=True)
            self.assertEqual(page.count('scope="col"'), count + 1)
            for label in ("Финансирование", "Доля разработчика",
                          "Права на интеллектуальную собственность",
                          "Маркетинговые обязательства", "Срок сотрудничества",
                          "Дополнительные условия"):
                self.assertIn(f'<th scope="row">{label}</th>', page)
            self.assertEqual(page.count("<td "), 6 * count)
            self.assertLess(page.index("Кубик Севера"), page.index("Лисья Орбита"))
            for text in ["Не указано", "разных валютах", "123\u202f456,78 RUB", "25\u202f000,00 USD",
                         "Права у студии", "Трейлер и реклама", "&lt;договор&gt;", "72,5%", "12 мес."]:
                self.assertIn(text, page)

    def test_compare_rejects_mixed_projects_and_bad_ids(self):
        self.post("/offers/new", OFFER)
        for ids in [[], [1], [1, 1], [1, 2, 3, 4, 5], [2, 900], [2, "abc"], [1, 4]]:
            with self.subTest(ids=ids):
                self.assertEqual(self.compare(ids, "").status_code, 400)
        self.assertEqual(self.compare([1, 2], "2").status_code, 400)

    def test_explicit_zero_and_missing_text(self):
        self.post("/offers/new", dict(OFFER, amount="0", developer_share_percent="0",
                                      additional_terms="   "))
        self.post("/offers/new", dict(OFFER, currency="JPY", amount="12000"))
        page = self.compare([4, 5], "2").get_data(as_text=True)
        for text in ["0,00 RUB", "0%", "12\u202f000 JPY", "Не указано"]:
            self.assertIn(text, page)

    def test_demo_upgrade_preserves_user_offers_and_deletions(self):
        with self.app.app_context():
            self.app.config["DATABASE"] = Path(self.app.config["DATABASE"]).with_name("old.sqlite3")
            with patch("publishmatch.db.seed_offers"):
                init_db()
        self.post("/offers/new", dict(OFFER, project_id="1", publisher_id="1"))
        existing = self.rows()[0]
        with self.app.app_context():
            init_db()
            init_db()
        rows = self.rows()
        self.assertEqual(rows[0], existing)
        self.assertEqual(len({r[2] for r in rows[1:]}), 3)
        self.assertTrue(all(r[1] == 1 and r[-1].startswith(DEMO_OFFER_PREFIX) for r in rows[1:]))
        self.post("/offers/2/delete", {"confirm": "1"})
        with self.app.app_context():
            init_db()
        self.assertEqual(self.rows(), [existing, *rows[2:]])

    def test_demo_mark_survives_edit_without_leaking_to_reused_id(self):
        html = self.post("/offers/3/edit", OFFER)
        self.assertIn("Вымышленное демонстрационное предложение", html)
        self.post("/offers/3/delete", {"confirm": "1"})
        self.post("/offers/new", OFFER)
        self.assertEqual(self.rows()[-1][-1], "")
