from flask import Blueprint, g, jsonify

from ..serializers import reservation_dict
from ..services import reservation_service
from ..utils import player_required
from ..validators import json_body

bp = Blueprint("reservations", __name__)


@bp.get("/reservations")
@player_required
def list_reservations():
    return jsonify([reservation_dict(r) for r in reservation_service.list_for_user(g.current_user)])


@bp.get("/reservations/<int:reservation_id>")
@player_required
def get_reservation(reservation_id):
    return jsonify(reservation_dict(reservation_service.get_for_user(g.current_user, reservation_id)))


@bp.post("/reservations")
@player_required
def create_reservation():
    r = reservation_service.create_reservation(g.current_user, json_body())
    return jsonify(reservation_dict(r)), 201


@bp.delete("/reservations/<int:reservation_id>")
@player_required
def cancel_reservation(reservation_id):
    r = reservation_service.cancel_own(g.current_user, reservation_id)
    return jsonify(reservation_dict(r))
