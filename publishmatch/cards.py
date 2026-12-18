"""Чтение карточек и транзакционные изменения связанных записей."""

from flask import abort

from .db import get_db

# Идентификаторы SQL берутся только из этих констант.
LOOKUPS = {
    "genres": ("genres", "genre_id"),
    "platforms": ("platforms", "platform_id"),
    "stages": ("development_stages", "stage_id"),
    "formats": ("cooperation_formats", "format_id"),
    "services": ("services", "service_id"),
}

WEIGHTS = {
    "genre": "Жанровая специализация",
    "marketing": "Маркетинговая поддержка",
    "cooperation": "Формат сотрудничества",
    "funding": "Финансирование",
    "experience": "Опыт издания аналогичных игр",
}


def references():
    return {
        key: {str(row["id"]): row["name"] for row in get_db().execute(
            f"SELECT id, name FROM {table} ORDER BY id"
        )}
        for key, (table, _) in LOOKUPS.items()
    }


def projects(limit=-1):
    return get_db().execute("""
        SELECT p.*, g.name AS genre, s.name AS stage, t.name AS platform
        FROM projects p JOIN genres g ON g.id = p.genre_id
        JOIN platforms t ON t.id = p.platform_id
        JOIN development_stages s ON s.id = p.stage_id
        ORDER BY p.id DESC LIMIT ?
    """, (limit,)).fetchall()


def publishers(query="", genre="", platform="", limit=-1):
    return get_db().execute("""
        SELECT p.*,
            (SELECT group_concat(g.name, ', ') FROM publisher_genres pg
             JOIN genres g ON g.id = pg.genre_id WHERE pg.publisher_id = p.id) AS genres,
            (SELECT group_concat(t.name, ', ') FROM publisher_platforms pt
             JOIN platforms t ON t.id = pt.platform_id WHERE pt.publisher_id = p.id) AS platforms
        FROM publishers p
        WHERE instr(casefold(p.name), ?) > 0
          AND (? = '' OR EXISTS (SELECT 1 FROM publisher_genres
               WHERE publisher_id = p.id AND genre_id = ?))
          AND (? = '' OR EXISTS (SELECT 1 FROM publisher_platforms
               WHERE publisher_id = p.id AND platform_id = ?))
        ORDER BY p.id LIMIT ?
    """, (query.casefold(), genre, genre, platform, platform, limit)).fetchall()


def relations(kind):
    return ("services",) if kind == "project" else LOOKUPS.keys()


def read_card(kind, item_id):
    db = get_db()
    if item_id > 2**63 - 1:
        abort(404)
    sql = "SELECT * FROM projects WHERE id = ?" if kind == "project" else (
        "SELECT * FROM publishers WHERE id = ?"
    )
    row = db.execute(sql, (item_id,)).fetchone()
    if row is None:
        abort(404)
    card = dict(row)
    for key in relations(kind):
        column = LOOKUPS[key][1]
        rows = db.execute(
            f"SELECT * FROM {kind}_{key} WHERE {kind}_id = ? ORDER BY {column}",
            (item_id,),
        ).fetchall()
        card[key] = [str(link[column]) for link in rows]
        if key == "genres":
            for link in rows:
                card[f"games_{link['genre_id']}"] = link["games_published"]

    if kind == "project":
        weights = db.execute(
            "SELECT * FROM project_weights WHERE project_id = ?", (item_id,)
        ).fetchone()
        for key in WEIGHTS:
            card["weight_" + key] = weights[key] if weights else 20
    return card


def save_card(kind, item_id, values):
    db = get_db()
    with db:
        if kind == "project":
            if item_id is None:
                item_id = db.execute("""
                    INSERT INTO projects (title, description, genre_id, platform_id,
                        stage_id, preferred_format_id, needs_funding)
                    VALUES (:title, :description, :genre_id, :platform_id, :stage_id,
                            :preferred_format_id, :needs_funding)
                """, values).lastrowid
                db.execute("INSERT INTO project_weights (project_id) VALUES (?)", (item_id,))
            else:
                changed = db.execute("""
                    UPDATE projects SET title=:title, description=:description,
                        genre_id=:genre_id, platform_id=:platform_id, stage_id=:stage_id,
                        preferred_format_id=:preferred_format_id, needs_funding=:needs_funding
                    WHERE id=:id
                """, dict(values, id=item_id))
                if not changed.rowcount:
                    abort(404)
                if "weight_genre" in values:
                    db.execute("""
                        INSERT INTO project_weights
                            (project_id, genre, marketing, cooperation, funding, experience)
                        VALUES (:id, :weight_genre, :weight_marketing, :weight_cooperation,
                                :weight_funding, :weight_experience)
                        ON CONFLICT(project_id) DO UPDATE SET genre=excluded.genre,
                            marketing=excluded.marketing, cooperation=excluded.cooperation,
                            funding=excluded.funding, experience=excluded.experience
                    """, dict(values, id=item_id))
        elif item_id is None:
            item_id = db.execute("""
                INSERT INTO publishers (name, description, provides_funding)
                VALUES (:name, :description, :provides_funding)
            """, values).lastrowid
        else:
            changed = db.execute("""
                UPDATE publishers SET name=:name, description=:description,
                    provides_funding=:provides_funding WHERE id=:id
            """, dict(values, id=item_id))
            if not changed.rowcount:
                abort(404)

        for key in relations(kind):
            table = f"{kind}_{key}"
            db.execute(f"DELETE FROM {table} WHERE {kind}_id = ?", (item_id,))
            if key == "genres":
                db.executemany("""
                    INSERT INTO publisher_genres (publisher_id, genre_id, games_published)
                    VALUES (?, ?, ?)
                """, [(item_id, genre, values["games_" + genre]) for genre in values[key]])
            else:
                column = LOOKUPS[key][1]
                db.executemany(
                    f"INSERT INTO {table} ({kind}_id, {column}) VALUES (?, ?)",
                    [(item_id, ref_id) for ref_id in values[key]],
                )
    return item_id


def matching_publishers():
    """Пакетная загрузка характеристик без отдельных запросов для каждой компании."""
    db = get_db()
    catalog = {}
    for row in db.execute("SELECT id, name, is_demo, provides_funding FROM publishers ORDER BY id"):
        catalog[row["id"]] = dict(row, experience={})
    for key, (_, column) in LOOKUPS.items():
        # Пустая таблица связей не подтверждает, что поддержка отсутствует.
        for link in db.execute(f"SELECT * FROM publisher_{key}"):
            publisher = catalog[link["publisher_id"]]
            ref_id = link[column]
            publisher.setdefault(key, set()).add(ref_id)
            if key == "genres":
                publisher["experience"][ref_id] = link["games_published"]
    return list(catalog.values())
