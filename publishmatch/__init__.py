from pathlib import Path

from flask import Flask

from . import db, views


def create_app(test_config=None):
    app = Flask(__name__, instance_relative_config=True)
    app.config.from_mapping(DATABASE=Path(app.instance_path) / "publishmatch.sqlite3")
    if test_config:
        app.config.update(test_config)

    Path(app.config["DATABASE"]).parent.mkdir(parents=True, exist_ok=True)
    app.teardown_appcontext(db.close_db)
    app.cli.add_command(db.init_db_command)
    app.add_url_rule("/", view_func=views.index)
    return app
