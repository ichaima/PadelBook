from flask_cors import CORS
from flask_jwt_extended import JWTManager
from flask_migrate import Migrate
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import event

db = SQLAlchemy()
migrate = Migrate()
jwt = JWTManager()
cors = CORS()


def configure_sqlite_locking(engine):
    """SQLite : chaque transaction démarre en BEGIN IMMEDIATE.

    Les écritures sont ainsi sérialisées (équivalent fonctionnel du verrou de ligne
    SELECT ... FOR UPDATE utilisé sur MySQL), ce qui protège les réservations, la
    capacité des matchs et les paiements contre les accès concurrents.
    """
    if engine.dialect.name != "sqlite":
        return

    @event.listens_for(engine, "connect")
    def _on_connect(dbapi_connection, _record):
        dbapi_connection.isolation_level = None  # on gère BEGIN nous-mêmes

    @event.listens_for(engine, "begin")
    def _on_begin(conn):
        conn.exec_driver_sql("BEGIN IMMEDIATE")
