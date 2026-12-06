from flask import Blueprint, g, jsonify

from ..serializers import notification_dict
from ..services import notification_service
from ..utils import authenticated

bp = Blueprint("notifications", __name__)


@bp.get("/notifications")
@authenticated
def list_notifications():
    items, unread = notification_service.list_for_user(g.current_user)
    return jsonify({"items": [notification_dict(n) for n in items], "unread_count": unread})


@bp.patch("/notifications/<int:notification_id>/read")
@authenticated
def mark_read(notification_id):
    return jsonify(notification_dict(notification_service.mark_read(g.current_user, notification_id)))


@bp.post("/notifications/read-all")
@authenticated
def mark_all_read():
    notification_service.mark_all_read(g.current_user)
    return jsonify({"status": "ok"})
