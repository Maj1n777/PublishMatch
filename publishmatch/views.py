import secrets
import sqlite3

from flask import (
    Blueprint, abort, current_app, flash, redirect, render_template, request,
    session, url_for,
)

from . import cards
from .db import get_db
from .forms import parse_weights, validate
from .matching import CRITERIA, match_publishers

web = Blueprint("web", __name__)


@web.before_request
def check_token():
    if request.method == "POST":
        expected = session.get("csrf")
        token = request.form.get("csrf", "")
        if not expected or not token.isascii() or not secrets.compare_digest(expected, token):
            abort(400)
    elif "csrf" not in session:
        session["csrf"] = secrets.token_hex(24)


@web.get("/")
def index():
    counts = get_db().execute("""
        SELECT (SELECT COUNT(*) FROM projects) AS projects,
               (SELECT COUNT(*) FROM publishers) AS publishers,
               (SELECT COUNT(*) FROM offers) AS offers
    """).fetchone()
    return render_template("index.html", counts=counts, projects=cards.projects(2),
                           publishers=cards.publishers(limit=3), section="overview")


@web.get("/projects")
def projects():
    return render_template("projects.html", projects=cards.projects(), section="projects")


@web.get("/publishers")
def publishers():
    refs = cards.references()
    query = request.args.get("q", "").strip()
    genre = request.args.get("genre", "")
    platform = request.args.get("platform", "")
    if (genre and genre not in refs["genres"]) or (platform and platform not in refs["platforms"]):
        abort(400)
    return render_template("publishers.html", section="publishers", refs=refs,
                           publishers=cards.publishers(query, genre, platform),
                           q=query, genre=genre, platform=platform)


@web.app_template_filter("percent")
def percent(value):
    """Округление точной дроби только при выводе в интерфейс."""
    return format(value, ".2f").replace(".", ",")


@web.get("/matching")
def matching():
    items = cards.projects()
    selected = request.args.get("project_id")
    if selected is None and items:
        selected = str(items[0]["id"])
    current = next((p for p in items if str(p["id"]) == selected), None)
    if selected is not None and current is None:
        abort(404)
    if current is None:
        return render_template("matching.html", section="matching", items=items)

    game = cards.read_card("project", current["id"])
    game["services"] = set(map(int, game["services"]))
    values = {key: game["weight_" + key] for key in CRITERIA}
    result = error = None
    if any(field.startswith("weight_") for field in request.args):
        values = {key: request.args.get("weight_" + key, "") for key in CRITERIA}
        try:
            values = parse_weights(values)
        except ValueError as exc:
            error = str(exc)
    if not error:
        result = match_publishers(game, cards.matching_publishers(), values)

    return render_template(
        "matching.html", section="matching", items=items, game=game,
        current=current, refs=cards.references(), labels=cards.WEIGHTS,
        values=values, result=result, error=error,
    ), 422 if error else 200


# Конвертер ограничивает раздел двумя фиксированными именами.
SECTION = "/<any(projects,publishers):section>"


@web.get(SECTION + "/<int:item_id>")
def detail(section, item_id):
    card = cards.read_card(section[:-1], item_id)
    return render_template("detail.html", section=section, card=card,
                           refs=cards.references(), weights=cards.WEIGHTS)


@web.route(SECTION + "/new", methods=["GET", "POST"])
@web.route(SECTION + "/<int:item_id>/edit", methods=["GET", "POST"])
def editor(section, item_id=None):
    kind = section[:-1]
    card = cards.read_card(kind, item_id) if item_id is not None else {}
    refs = cards.references()
    errors = []
    if request.method == "POST":
        values, errors = validate(request.form, kind, refs, item_id is not None)
        card.update(values)
        if not errors:
            try:
                saved = cards.save_card(kind, item_id, values)
            except sqlite3.IntegrityError as exc:
                if exc.sqlite_errorname == "SQLITE_CONSTRAINT_UNIQUE" and kind == "publisher":
                    errors.append("Издатель с таким названием уже есть в каталоге.")
                else:
                    errors.append("Не удалось сохранить связи. Проверьте значения из справочников.")
            else:
                noun = "Проект" if kind == "project" else "Издатель"
                flash(f"{noun} сохранён." if item_id else f"{noun} добавлен.")
                return redirect(url_for("web.detail", section=section, item_id=saved))
    return render_template("editor.html", section=section, card=card, refs=refs,
                           weights=cards.WEIGHTS, errors=errors), 422 if errors else 200


@web.route(SECTION + "/<int:item_id>/delete", methods=["GET", "POST"])
def delete(section, item_id):
    kind = section[:-1]
    card = cards.read_card(kind, item_id)
    db = get_db()
    count = db.execute(
        f"SELECT COUNT(*) FROM offers WHERE {kind}_id = ?", (item_id,)
    ).fetchone()[0]
    blocked = kind == "publisher" and count > 0
    if request.method == "POST":
        if request.form.get("confirm") != "1":
            abort(400)
        try:
            with db:
                result = db.execute(f"DELETE FROM {section} WHERE id = ?", (item_id,))
                if not result.rowcount:
                    abort(404)
        except sqlite3.IntegrityError:
            blocked = True
        else:
            flash("Проект удалён." if kind == "project" else "Издатель удалён.")
            return redirect(url_for("web." + section))
    return render_template("delete.html", section=section, card=card, count=count,
                           blocked=blocked), 409 if blocked and request.method == "POST" else 200


@web.app_errorhandler(400)
@web.app_errorhandler(404)
@web.app_errorhandler(413)
@web.app_errorhandler(sqlite3.Error)
def error_page(error):
    if isinstance(error, sqlite3.Error):
        current_app.logger.exception("Ошибка SQLite")
        code = 503
    else:
        code = error.code
    message = {
        400: "Проверьте параметры запроса или откройте форму заново.",
        404: "Страница не найдена. Возможно, карточка уже удалена.",
        413: "Слишком большой объём данных. Сократите текст.",
        503: "База данных недоступна. Повторите попытку позже.",
    }[code]
    return render_template("error.html", message=message, code=code), code
