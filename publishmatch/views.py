from flask import render_template

from .db import get_db


def index():
    counts = get_db().execute("""
        SELECT (SELECT COUNT(*) FROM projects) AS projects,
               (SELECT COUNT(*) FROM publishers) AS publishers,
               (SELECT COUNT(*) FROM offers) AS offers
    """).fetchone()
    return render_template("index.html", counts=counts)
