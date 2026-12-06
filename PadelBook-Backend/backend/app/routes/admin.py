import csv
import io

from flask import Blueprint, Response, g, jsonify, request

from ..errors import AppError
from ..serializers import (club_dict, court_dict, payment_dict, reservation_dict, user_dict)
from ..services import club_service, payment_service, reservation_service, stats_service, user_service
from ..utils import admin_required
from ..validators import json_body

bp = Blueprint("admin", __name__)


def _page(items, total, page, per_page):
    return jsonify({"items": items, "total": total, "page": page, "per_page": per_page})


@bp.get("/stats")
@admin_required
def stats():
    days = request.args.get("days", "7")
    if days not in ("7", "30"):
        raise AppError("validation_error", "days doit valoir 7 ou 30.", 422)
    return jsonify(stats_service.overview(int(days)))


# ---- utilisateurs
@bp.get("/users")
@admin_required
def list_users():
    users, counts, total, page, per_page = user_service.admin_list(request.args)
    items = [user_dict(u, {"reservations_count": counts.get(u.id, 0)}) for u in users]
    return _page(items, total, page, per_page)


@bp.post("/users")
@admin_required
def create_user():
    user, temporary = user_service.admin_create(json_body())
    extra = {"temporary_password": temporary} if temporary else None
    return jsonify(user_dict(user, extra)), 201


@bp.patch("/users/<int:user_id>")
@admin_required
def update_user(user_id):
    return jsonify(user_dict(user_service.admin_update(g.current_user, user_id, json_body())))


# ---- clubs et terrains
@bp.get("/clubs")
@admin_required
def list_clubs():
    return jsonify([club_dict(c) for c in club_service.list_clubs(request.args, include_inactive=True)])


@bp.post("/clubs")
@admin_required
def create_club():
    return jsonify(club_dict(club_service.create_club(json_body()))), 201


@bp.put("/clubs/<int:club_id>")
@admin_required
def update_club(club_id):
    return jsonify(club_dict(club_service.update_club(club_id, json_body())))


@bp.get("/courts")
@admin_required
def list_courts():
    return jsonify([court_dict(c) for c in club_service.list_courts(request.args, include_inactive=True)])


@bp.post("/courts")
@admin_required
def create_court():
    return jsonify(court_dict(club_service.create_court(json_body()))), 201


@bp.put("/courts/<int:court_id>")
@admin_required
def update_court(court_id):
    return jsonify(court_dict(club_service.update_court(court_id, json_body())))


# ---- réservations
@bp.get("/reservations")
@admin_required
def list_reservations():
    rows, total, page, per_page = reservation_service.admin_list(request.args)
    return _page([reservation_dict(r, with_user=True) for r in rows], total, page, per_page)


@bp.delete("/reservations/<int:reservation_id>")
@admin_required
def cancel_reservation(reservation_id):
    return jsonify(reservation_dict(reservation_service.admin_cancel(reservation_id), with_user=True))


@bp.get("/reservations/export")
@admin_required
def export_reservations():
    rows = reservation_service.admin_export_rows(request.args)
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["Reference", "Client", "Email", "Club", "Terrain", "Date", "Debut", "Fin", "Duree_min", "Montant_TND", "Statut"])
    for r in rows:
        writer.writerow([
            f"PB-{r.id}", r.user.full_name, r.user.email, r.court.club.name, r.court.name,
            r.start_at.date().isoformat(), r.start_at.strftime("%H:%M"), r.end_at.strftime("%H:%M"),
            r.duration_minutes, float(r.total_price), r.status,
        ])
    return Response(
        buf.getvalue(),
        mimetype="text/csv; charset=utf-8",
        headers={"Content-Disposition": "attachment; filename=reservations.csv"},
    )


# ---- paiements
@bp.get("/payments")
@admin_required
def list_payments():
    rows, total, page, per_page = payment_service.admin_list(request.args)
    body = {"items": [payment_dict(p, with_context=True) for p in rows], "total": total,
            "page": page, "per_page": per_page, "summary": payment_service.summary()}
    return jsonify(body)


@bp.get("/payments/export")
@admin_required
def export_payments():
    rows = payment_service.admin_export_rows(request.args)
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["Transaction", "Reservation", "Client", "Email", "Methode", "Montant_TND", "Statut", "Cree_le", "Paye_le"])
    for p in rows:
        writer.writerow([
            f"TX-{p.id}", f"PB-{p.reservation_id}", p.user.full_name, p.user.email,
            p.method, float(p.amount), p.status,
            p.created_at.isoformat(timespec="minutes"),
            p.paid_at.isoformat(timespec="minutes") if p.paid_at else "",
        ])
    return Response(
        buf.getvalue(),
        mimetype="text/csv; charset=utf-8",
        headers={"Content-Disposition": "attachment; filename=payments.csv"},
    )


@bp.post("/payments/<int:payment_id>/mark-paid")
@admin_required
def mark_paid(payment_id):
    return jsonify(payment_dict(payment_service.mark_paid(payment_id), with_context=True))


@bp.post("/payments/<int:payment_id>/refund")
@admin_required
def refund_payment(payment_id):
    return jsonify(payment_dict(payment_service.refund(payment_id), with_context=True))
