from flask import current_app
from flask_jwt_extended import create_access_token, create_refresh_token
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from werkzeug.security import check_password_hash, generate_password_hash

from ..errors import AppError
from ..extensions import db
from ..models import Role, TokenBlocklist, User
from ..serializers import user_dict
from ..validators import Validator


def get_role(name):
    role = db.session.execute(select(Role).where(Role.name == name)).scalar_one_or_none()
    if role is None:
        raise AppError("setup_required", "Rôles absents : exécuter `flask seed`.", 500)
    return role


def token_response(user):
    claims = {"role": user.role_name}
    access = create_access_token(identity=str(user.id), additional_claims=claims)
    refresh = create_refresh_token(identity=str(user.id), additional_claims=claims)
    return {"access_token": access, "refresh_token": refresh, "user": user_dict(user)}


def register(data):
    """Inscription publique : toujours le rôle PLAYER (le champ `role` éventuel est ignoré)."""
    v = Validator(data)
    first = v.string("first_name", max_len=80)
    last = v.string("last_name", max_len=80)
    email = v.email("email")
    phone = v.phone("phone")
    password = v.password("password", current_app.config["PASSWORD_MIN_LENGTH"])
    v.raise_if_errors()

    if db.session.execute(select(User.id).where(User.email == email)).first():
        raise AppError("email_taken", "Cette adresse e-mail est déjà utilisée.", 409)
    user = User(
        first_name=first,
        last_name=last,
        email=email,
        phone=phone,
        password_hash=generate_password_hash(password),
        role=get_role("player"),
    )
    db.session.add(user)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        raise AppError("email_taken", "Cette adresse e-mail est déjà utilisée.", 409)
    return token_response(user)


def login(data):
    v = Validator(data)
    email = v.email("email")
    password = v._raw("password", True)
    v.raise_if_errors()

    user = db.session.execute(select(User).where(User.email == email)).scalar_one_or_none()
    if user is None or not isinstance(password, str) or not check_password_hash(user.password_hash, password):
        raise AppError("invalid_credentials", "E-mail ou mot de passe incorrect.", 401)
    if user.status == "suspended":
        raise AppError("account_suspended", "Ce compte est suspendu.", 403)
    return token_response(user)


def refresh_access_token(user_id):
    user = db.session.get(User, int(user_id))
    if user is None:
        raise AppError("unauthorized", "Compte introuvable.", 401)
    if user.status == "suspended":
        raise AppError("account_suspended", "Ce compte est suspendu.", 403)
    access = create_access_token(identity=str(user.id), additional_claims={"role": user.role_name})
    return {"access_token": access, "user": user_dict(user)}


def revoke_token(jti, token_type, user_id):
    if not jti:
        return
    if db.session.execute(select(TokenBlocklist.id).where(TokenBlocklist.jti == jti)).first() is None:
        db.session.add(TokenBlocklist(jti=jti, token_type=token_type or "access", user_id=int(user_id)))
        db.session.commit()


def change_password(user, data):
    v = Validator(data)
    current = v._raw("current_password", True)
    new_pwd = v.password("new_password", current_app.config["PASSWORD_MIN_LENGTH"])
    v.raise_if_errors()

    if not isinstance(current, str) or not check_password_hash(user.password_hash, current):
        raise AppError("invalid_password", "Mot de passe actuel incorrect.", 401)
    if current == new_pwd:
        raise AppError("validation_error", "Données invalides.", 422,
                       {"new_password": "Le nouveau mot de passe doit être différent de l'ancien."})
    user.password_hash = generate_password_hash(new_pwd)
    db.session.commit()
