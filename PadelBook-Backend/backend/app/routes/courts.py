from flask import Blueprint, jsonify, request

from ..serializers import court_dict
from ..services import club_service
from ..utils import authenticated

bp = Blueprint("courts", __name__)


@bp.get("/courts")
@authenticated
def list_courts():
    return jsonify([court_dict(c) for c in club_service.list_courts(request.args)])


@bp.get("/courts/<int:court_id>")
@authenticated
def get_court(court_id):
    return jsonify(court_dict(club_service.get_court(court_id)))


@bp.get("/courts/<int:court_id>/availability")
@authenticated
def availability(court_id):
    return jsonify(club_service.availability(court_id, request.args))
