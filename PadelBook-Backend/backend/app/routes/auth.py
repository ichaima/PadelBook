from flask import Blueprint, g, jsonify
from flask_jwt_extended import get_jwt, get_jwt_identity, jwt_required

from ..serializers import user_dict
from ..services import auth_service
from ..utils import authenticated
from ..validators import json_body

bp = Blueprint("auth", __name__)


@bp.post("/auth/register")
def register():
    return jsonify(auth_service.register(json_body())), 201


@bp.post("/auth/login")
def login():
    return jsonify(auth_service.login(json_body()))


@bp.post("/auth/refresh")
@jwt_required(refresh=True)
def refresh():
    return jsonify(auth_service.refresh_access_token(get_jwt_identity()))


@bp.post("/auth/logout")
@authenticated
def logout():
    claims = get_jwt()
    auth_service.revoke_token(claims.get("jti"), claims.get("type"), get_jwt_identity())
    return jsonify({"status": "ok"})


@bp.post("/auth/change-password")
@authenticated
def change_password():
    auth_service.change_password(g.current_user, json_body())
    return jsonify({"status": "ok", "message": "Mot de passe mis à jour."})


@bp.get("/auth/me")
@authenticated
def me():
    return jsonify(user_dict(g.current_user))
