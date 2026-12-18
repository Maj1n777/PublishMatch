"""Предложения издателей. Денежные суммы хранятся в целых минимальных единицах."""

import re
from decimal import Decimal

from flask import abort

from .db import get_db
from .seed import DEMO_OFFER_PREFIX


CURRENCIES = ("RUB", "USD", "EUR", "CNY", "GBP", "JPY", "KZT", "BYN", "AMD", "INR")
TERMS = (
    ("funding", "Финансирование"),
    ("share", "Доля разработчика"),
    ("ip_terms", "Права на интеллектуальную собственность"),
    ("marketing_commitments", "Маркетинговые обязательства"),
    ("duration", "Срок сотрудничества"),
    ("additional_terms", "Дополнительные условия"),
)

SELECT_OFFER = """
    SELECT o.*, p.title AS project_title, b.name AS publisher_name,
           b.is_demo AS publisher_demo
    FROM offers o
    JOIN projects p ON p.id = o.project_id
    JOIN publishers b ON b.id = o.publisher_id
"""


def decimal_places(currency):
    if currency in {"BIF", "CLP", "DJF", "GNF", "ISK", "JPY", "KMF", "KRW", "PYG",
                    "RWF", "UGX", "VND", "VUV", "XAF", "XOF", "XPF"}:
        return 0
    if currency in {"BHD", "IQD", "JOD", "KWD", "LYD", "OMR", "TND"}:
        return 3
    if currency in {"CLF", "UYW"}:
        return 4
    return 2


def present(row):
    offer = dict(row)
    text = offer["additional_terms"] or ""
    offer["is_demo"] = text.startswith(DEMO_OFFER_PREFIX)
    offer["additional_terms"] = text.removeprefix(DEMO_OFFER_PREFIX).strip()
    currency = offer["currency"]
    if offer["funding_minor_units"] is not None and currency:
        places = decimal_places(currency)
        amount = Decimal(offer["funding_minor_units"]).scaleb(-places)
        offer["amount"] = format(amount, "f")
        formatted = format(amount, ",f").replace(",", "\u202f").replace(".", ",")
        offer["funding"] = f"{formatted} {currency}"
    if offer["developer_share_percent"] is not None:
        share = format(Decimal(str(offer["developer_share_percent"])).normalize(), "f")
        offer["developer_share_percent"] = share
        offer["share"] = share.replace(".", ",") + "%"
    if offer["duration_months"] is not None:
        offer["duration"] = f"{offer['duration_months']} мес."
    return offer


def references():
    db = get_db()
    projects = db.execute("SELECT id, title AS name FROM projects ORDER BY id DESC")
    publishers = db.execute("SELECT id, name FROM publishers ORDER BY name")
    return ({str(p["id"]): p["name"] for p in projects},
            {str(b["id"]): b["name"] for b in publishers})


def listing(project_id):
    sql = SELECT_OFFER
    params = ()
    if project_id:
        sql += " WHERE o.project_id = ?"
        params = (project_id,)
    return [present(row) for row in get_db().execute(sql + " ORDER BY o.id DESC", params)]


def read(item_id):
    if item_id > 2**63 - 1:
        abort(404)
    row = get_db().execute(SELECT_OFFER + " WHERE o.id = ?", (item_id,)).fetchone()
    if row is None:
        abort(404)
    return present(row)


def compare(ids, project_id):
    if not 2 <= len(ids) <= 4 or len(set(ids)) != len(ids):
        raise ValueError("Выберите от двух до четырёх разных предложений.")
    if any(not re.fullmatch(r"[1-9][0-9]{0,18}", key) or int(key) > 2**63 - 1 for key in ids):
        raise ValueError("Проверьте номера предложений.")
    placeholders = ", ".join("?" for _ in ids)
    rows = get_db().execute(SELECT_OFFER + f" WHERE o.id IN ({placeholders})", ids)
    selected = {str(row["id"]): present(row) for row in rows}
    if len(selected) != len(ids):
        raise ValueError("Одно из предложений больше не существует. Обновите выбор.")
    project_ids = {str(offer["project_id"]) for offer in selected.values()}
    if len(project_ids) != 1 or (project_id and project_id not in project_ids):
        raise ValueError("Для сравнения выберите предложения одного проекта.")
    return [selected[key] for key in ids]


def validate(form, projects, publishers):
    fields = ("project_id", "publisher_id", "amount", "currency", "developer_share_percent",
              "ip_terms", "marketing_commitments", "duration_months", "additional_terms")
    values = {key: form.get(key, "").strip() for key in fields}
    errors = []
    if values["project_id"] not in projects:
        errors.append("Выберите существующий игровой проект.")
    if values["publisher_id"] not in publishers:
        errors.append("Выберите издателя из каталога.")

    code = values["currency"].upper()
    if not re.fullmatch("[A-Z]{3}", code):
        errors.append("Укажите код валюты из трёх латинских букв.")
    values["currency"] = code
    places = decimal_places(code)
    amount = values["amount"].replace(",", ".")
    if not re.fullmatch(r"[0-9]{1,19}(?:\.[0-9]{1,4})?", amount):
        errors.append("Укажите неотрицательную сумму финансирования.")
    elif len(amount.partition(".")[2]) > places:
        errors.append(f"Допустимое число знаков после запятой для {code} — {places}.")
    else:
        units = int(Decimal(amount).scaleb(places))
        if units > 2**63 - 1:
            errors.append("Сумма финансирования слишком велика.")
        values["funding_minor_units"] = units

    share = values["developer_share_percent"].replace(",", ".")
    if not re.fullmatch(r"[0-9]{1,3}(?:\.[0-9]{1,16})?", share) or Decimal(share) > 100:
        errors.append("Укажите долю дохода разработчика от 0 до 100%.")
    else:
        values["developer_share_percent"] = share

    months = values["duration_months"]
    if not re.fullmatch("[0-9]{1,19}", months) or not 1 <= int(months) <= 2**63 - 1:
        errors.append("Срок сотрудничества должен быть целым положительным числом месяцев.")
    for key, label in TERMS:
        if key in ("ip_terms", "marketing_commitments") and not values[key]:
            errors.append(f"Заполните поле «{label}».")
        if key in values and ("\x00" in values[key] or len(values[key]) > 5000):
            errors.append(f"Проверьте текст поля «{label}». Допустимо до 5000 символов.")
    if values["additional_terms"].startswith(DEMO_OFFER_PREFIX.strip()):
        errors.append("Уберите служебную отметку демо из дополнительных условий.")
    return values, errors


def save(values, original):
    db = get_db()
    data = values.copy()
    if original and original["is_demo"]:
        data["additional_terms"] = DEMO_OFFER_PREFIX + data["additional_terms"]
    with db:
        if original is None:
            return db.execute("""
                INSERT INTO offers (project_id, publisher_id, funding_minor_units, currency,
                    developer_share_percent, ip_terms, marketing_commitments,
                    duration_months, additional_terms)
                VALUES (:project_id, :publisher_id, :funding_minor_units, :currency,
                    :developer_share_percent, :ip_terms, :marketing_commitments,
                    :duration_months, :additional_terms)
            """, data).lastrowid
        data["id"] = original["id"]
        changed = db.execute("""
            UPDATE offers SET project_id=:project_id, publisher_id=:publisher_id,
                funding_minor_units=:funding_minor_units, currency=:currency,
                developer_share_percent=:developer_share_percent, ip_terms=:ip_terms,
                marketing_commitments=:marketing_commitments, duration_months=:duration_months,
                additional_terms=:additional_terms WHERE id=:id
        """, data)
        if not changed.rowcount:
            abort(404)
        return data["id"]
