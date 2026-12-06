from flask import Blueprint, g, jsonify, request

from ..serializers import public_profile_dict, user_dict
from ..services import auth_service, user_service
from ..utils import authenticated
from ..validators import json_body

bp = Blueprint("users", __name__)


@bp.get("/users/me")
@authenticated
def get_me():
    extra = user_service.profile_stats(g.current_user) if g.current_user.role_name == "player" else None
    return jsonify(user_dict(g.current_user, extra))


@bp.get("/users/leaderboard")
@authenticated
def leaderboard():
    return jsonify(user_service.leaderboard(request.args))


@bp.get("/users/<int:user_id>")
@authenticated
def get_player_profile(user_id):
    user, stats, reviews = user_service.get_public_profile(user_id)
    return jsonify(public_profile_dict(user, stats, reviews))


@bp.put("/users/me")
@authenticated
def update_me():
    user = user_service.update_me(g.current_user, json_body())
    extra = user_service.profile_stats(user) if user.role_name == "player" else None
    return jsonify(user_dict(user, extra))


@bp.put("/users/me/password")
@authenticated
def update_my_password():
    auth_service.change_password(g.current_user, json_body())
    return jsonify({"status": "ok", "message": "Mot de passe mis à jour."})
