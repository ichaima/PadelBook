from flask import Flask

from config import Config

from .errors import register_error_handlers, register_jwt_handlers
from .extensions import configure_sqlite_locking, cors, db, jwt, migrate


def create_app(config_object=Config):
    app = Flask(__name__)
    app.config.from_object(config_object)

    db.init_app(app)
    migrate.init_app(app, db)
    jwt.init_app(app)
    cors.init_app(app, resources={r"/api/*": {"origins": app.config["CORS_ORIGINS"]}})

    if app.config["SQLALCHEMY_DATABASE_URI"].startswith("sqlite"):
        with app.app_context():
            configure_sqlite_locking(db.engine)

    register_error_handlers(app)
    register_jwt_handlers(jwt)

    from . import models  # noqa: F401  (enregistre les tables)
    from .routes import register_blueprints
    register_blueprints(app)

    from .cli import register_cli
    register_cli(app)
    return app
