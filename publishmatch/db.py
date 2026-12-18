import sqlite3

import click
from flask import current_app, g
from flask.cli import with_appcontext

from .seed import seed_demo, seed_offers


def get_db():
    if "db" not in g:
        db = sqlite3.connect(current_app.config["DATABASE"])
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys = ON")
        db.create_function("casefold", 1, str.casefold, deterministic=True)
        g.db = db
    return g.db


def close_db(error=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    with current_app.open_resource("schema.sql", mode="r", encoding="utf-8") as file:
        schema = file.read()

    db = get_db()
    with db:
        # executescript начинает транзакцию только при явном BEGIN внутри скрипта.
        db.executescript("BEGIN IMMEDIATE;\n" + schema)
        seed_demo(db)
        seed_offers(db)


@click.command("init-db")
@with_appcontext
def init_db_command():
    """Создать таблицы и однократно загрузить вымышленные данные."""
    init_db()
    click.echo("База данных PublishMatch готова.")
