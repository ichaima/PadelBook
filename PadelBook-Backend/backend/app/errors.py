from flask import jsonify
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from werkzeug.exceptions import HTTPException

from .extensions import db


class AppError(Exception):
    def __init__(self, code, message, status=400, details=None):
        super().__init__(message)
        self.code = code
        self.message = message
        self.status = status
        self.details = details


def _payload(code, message, details=None):
    body = {"error": code, "message": message}
    if details:
        body["details"] = details
    return jsonify(body)


def register_error_handlers(app):
    @app.errorhandler(AppError)
    def _app_error(err):
        db.session.rollback()
        return _payload(err.code, err.message, err.details), err.status

    @app.errorhandler(HTTPException)
    def _http_error(err):
        return _payload(err.name.lower().replace(" ", "_"), err.description), err.code

    @app.errorhandler(SQLAlchemyError)
    def _db_error(err):
        db.session.rollback()
        app.logger.exception("Erreur base de données")
        return _payload("database_error", "Erreur de base de données."), 500

    @app.errorhandler(Exception)
    def _unexpected(err):
        db.session.rollback()
        app.logger.exception("Erreur non gérée")
        return _payload("internal_error", "Erreur interne du serveur."), 500


def register_jwt_handlers(jwt):
    @jwt.token_in_blocklist_loader
    def _is_revoked(_jwt_header, jwt_payload):
        from .models import TokenBlocklist

        jti = jwt_payload.get("jti")
        if not jti:
            return True
        return db.session.execute(
            select(TokenBlocklist.id).where(TokenBlocklist.jti == jti)
        ).first() is not None

    @jwt.revoked_token_loader
    def _revoked(_header, _data):
        return _payload("token_revoked", "Session révoquée, veuillez vous reconnecter."), 401

    @jwt.unauthorized_loader
    def _missing(reason):
        return _payload("unauthorized", "Authentification requise."), 401

    @jwt.invalid_token_loader
    def _invalid(reason):
        return _payload("invalid_token", "Jeton invalide."), 401

    @jwt.expired_token_loader
    def _expired(_header, _data):
        return _payload("token_expired", "Session expirée, veuillez vous reconnecter."), 401
