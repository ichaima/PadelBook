from datetime import datetime
from functools import wraps
from zoneinfo import ZoneInfo

from flask import current_app, g
from flask_jwt_extended import get_jwt_identity, verify_jwt_in_request

from .errors import AppError
from .extensions import db
from .models import User


def now_local():
    """Heure locale du club (naïve), référence pour toutes les règles de créneaux."""
    return datetime.now(ZoneInfo(current_app.config["TIMEZONE"])).replace(tzinfo=None)


def iso(dt):
    return dt.isoformat(timespec="minutes") if dt else None


def money(value):
    return float(value) if value is not None else None


def roles_required(*roles):
    """Authentifie, recharge l'utilisateur en base (suspension effective immédiatement)
    et vérifie le rôle. Sans argument : tout utilisateur authentifié."""

    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            verify_jwt_in_request()
            user = db.session.get(User, int(get_jwt_identity()))
            if user is None:
                raise AppError("unauthorized", "Compte introuvable.", 401)
            if user.status == "suspended":
                raise AppError("account_suspended", "Ce compte est suspendu.", 403)
            if roles and user.role_name not in roles:
                raise AppError("forbidden", "Accès refusé pour votre rôle.", 403)
            g.current_user = user
            return fn(*args, **kwargs)

        return wrapper

    return decorator


authenticated = roles_required()
player_required = roles_required("player")
admin_required = roles_required("admin")


def paginate_args(default_per_page=20, max_per_page=100):
    from flask import request

    try:
        page = max(int(request.args.get("page", 1)), 1)
        per_page = min(max(int(request.args.get("per_page", default_per_page)), 1), max_per_page)
    except ValueError:
        raise AppError("validation_error", "page / per_page invalides.", 422)
    return page, per_page
