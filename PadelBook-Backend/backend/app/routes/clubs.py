from flask import Blueprint, g, jsonify, request

from ..serializers import club_dict
from ..services import club_service
from ..utils import authenticated, player_required
from ..validators import json_body

bp = Blueprint("clubs", __name__)


@bp.get("/clubs")
@authenticated
def list_clubs():
    return jsonify([club_dict(c) for c in club_service.list_clubs(request.args)])


@bp.get("/clubs/<int:club_id>")
@authenticated
def get_club(club_id):
    return jsonify(club_dict(club_service.get_club(club_id), with_reviews=True))


@bp.post("/clubs/<int:club_id>/reviews")
@player_required
def add_club_review(club_id):
    return jsonify(club_dict(club_service.add_review(g.current_user, club_id, json_body()), with_reviews=True)), 201
