from flask import Blueprint, g, jsonify

from ..serializers import payment_dict
from ..services import payment_service
from ..utils import player_required
from ..validators import json_body

bp = Blueprint("payments", __name__)


@bp.get("/payments")
@player_required
def list_payments():
    return jsonify([payment_dict(p) for p in payment_service.list_for_user(g.current_user)])


@bp.get("/payments/<int:payment_id>")
@player_required
def get_payment(payment_id):
    return jsonify(payment_dict(payment_service.get_for_user(g.current_user, payment_id)))


@bp.post("/payments")
@player_required
def create_payment():
    return jsonify(payment_dict(payment_service.create_payment(g.current_user, json_body()))), 201


@bp.post("/payments/validate-promo")
@player_required
def validate_promo():
    return jsonify(payment_service.validate_promo_request(json_body()))
