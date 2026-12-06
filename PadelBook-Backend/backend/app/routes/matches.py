from flask import Blueprint, g, jsonify, request

from ..serializers import match_comment_dict, match_dict
from ..services import match_service
from ..utils import player_required
from ..validators import json_body

bp = Blueprint("matches", __name__)


def _out(m):
    return match_dict(m, g.current_user.id)


@bp.get("/matches")
@player_required
def list_matches():
    return jsonify([_out(m) for m in match_service.list_open(request.args)])


@bp.get("/matches/mine")
@player_required
def my_matches():
    return jsonify([_out(m) for m in match_service.list_mine(g.current_user)])


@bp.post("/matches")
@player_required
def create_match():
    return jsonify(_out(match_service.create_match(g.current_user, json_body()))), 201


@bp.post("/matches/<int:match_id>/join")
@player_required
def join_match(match_id):
    data = request.get_json(silent=True) or {}
    return jsonify(_out(match_service.join_match(g.current_user, match_id, data)))


@bp.delete("/matches/<int:match_id>/join")
@player_required
def leave_match(match_id):
    return jsonify(_out(match_service.leave_match(g.current_user, match_id)))


@bp.post("/matches/<int:match_id>/requests/<int:user_id>/accept")
@player_required
def accept_request(match_id, user_id):
    return jsonify(_out(match_service.accept_request(g.current_user, match_id, user_id)))


@bp.post("/matches/<int:match_id>/requests/<int:user_id>/reject")
@player_required
def reject_request(match_id, user_id):
    return jsonify(_out(match_service.reject_request(g.current_user, match_id, user_id)))


@bp.post("/matches/<int:match_id>/rate")
@player_required
def rate_participant(match_id):
    return jsonify(_out(match_service.rate_participant(g.current_user, match_id, json_body())))


@bp.get("/matches/<int:match_id>/comments")
@player_required
def list_comments(match_id):
    return jsonify([match_comment_dict(c) for c in match_service.list_comments(g.current_user, match_id)])


@bp.post("/matches/<int:match_id>/comments")
@player_required
def add_comment(match_id):
    return jsonify(match_comment_dict(match_service.add_comment(g.current_user, match_id, json_body()))), 201
