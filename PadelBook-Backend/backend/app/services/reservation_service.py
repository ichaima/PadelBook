from datetime import datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal

from flask import current_app
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from ..errors import AppError
from ..extensions import db
from ..models import Court, Match, Payment, Reservation, utcnow
from ..utils import now_local, paginate_args
from ..validators import Validator


def _to_minutes(hhmm):
    h, m = hhmm.split(":")
    return int(h) * 60 + int(m)


def day_bounds_minutes(club):
    """(ouverture, fermeture) en minutes depuis minuit ; une fermeture <= ouverture
    (ex. 00:00) signifie « le lendemain »."""
    open_min = _to_minutes(club.opens_at)
    close_min = _to_minutes(club.closes_at)
    if close_min <= open_min:
        close_min += 1440
    return open_min, close_min


def parse_duration(v):
    """Accepte `duration_minutes` (60/90/120) ou `duration` en heures (1 / 1.5 / 2)."""
    if v.data.get("duration_minutes") not in (None, ""):
        minutes = v.integer("duration_minutes")
    else:
        hours = v.decimal("duration", min_value=0)
        minutes = round(hours * 60) if hours is not None else None
    allowed = current_app.config["ALLOWED_DURATIONS"]
    if minutes is not None and minutes not in allowed:
        v._fail("duration_minutes", f"Durées autorisées (minutes) : {list(allowed)}.")
        return None
    return minutes


def parse_slot(v, date_key="date", time_key="start_time"):
    day = v.date(date_key)
    start = v.time(time_key)
    minutes = parse_duration(v)
    return day, start, minutes


def book(user, court_id, day, start_time, minutes, payment_data=None):
    """Vérifie la disponibilité du terrain (FOR UPDATE), valide le paiement en ligne
    et crée la réservation + paiement payé dans la même transaction.

    Personne ne peut réserver un terrain sans paiement en ligne valide.
    """
    from . import payment_service

    cfg = current_app.config
    court = db.session.execute(
        select(Court).where(Court.id == court_id).with_for_update()).scalar_one_or_none()
    if court is None:
        raise AppError("not_found", "Terrain introuvable.", 404)
    if court.status != "active" or court.club.status != "active":
        raise AppError("court_unavailable", "Ce terrain n'est pas disponible à la réservation.", 409)

    start_at = datetime.combine(day, start_time)
    end_at = start_at + timedelta(minutes=minutes)
    if start_at.minute % cfg["SLOT_STEP_MINUTES"] != 0:
        raise AppError("validation_error", "Données invalides.", 422,
                       {"start_time": f"L'heure doit être un multiple de {cfg['SLOT_STEP_MINUTES']} minutes."})
    if start_at <= now_local():
        raise AppError("slot_in_past", "Ce créneau est déjà passé.", 409)

    open_min, close_min = day_bounds_minutes(court.club)
    start_min = start_time.hour * 60 + start_time.minute
    if start_min < open_min or start_min + minutes > close_min:
        raise AppError("outside_opening_hours",
                       f"Le club est ouvert de {court.club.opens_at} à {court.club.closes_at}.", 409)

    clash = db.session.execute(
        select(Reservation.id).where(
            Reservation.court_id == court.id, Reservation.status == "confirmed",
            Reservation.start_at < end_at, Reservation.end_at > start_at)
        .with_for_update()).first()
    if clash:
        raise AppError("slot_taken", "Ce créneau est déjà réservé.", 409)

    card = payment_service.validate_online_payment(payment_data)

    base_total = (Decimal(court.effective_price) * Decimal(minutes) / Decimal(60)).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP)
    promo_clean, discount, final_total, _ = payment_service.compute_promo(card.get("promo_code"), base_total)

    reservation = Reservation(user_id=user.id, court_id=court.id, start_at=start_at, end_at=end_at,
                              total_price=final_total, status="confirmed")
    db.session.add(reservation)
    db.session.flush()

    payment_service.record_paid_payment(user, reservation, card, promo_clean, discount, final_total)
    db.session.flush()
    return reservation


def create_reservation(user, data):
    v = Validator(data)
    court_id = v.integer("court_id", min_value=1)
    day, start_time, minutes = parse_slot(v)
    v.raise_if_errors()
    reservation = book(user, court_id, day, start_time, minutes, data.get("payment"))
    from .notification_service import notify
    notify(
        user.id,
        "Réservation payée et confirmée",
        f"{reservation.court.club.name} · {reservation.court.name} le {reservation.start_at.strftime('%d/%m/%Y à %H:%M')} ({reservation.total_price} TND réglés en ligne).",
        kind="reservation",
        link="reservations.html",
    )
    db.session.commit()
    return reservation


def _base_query():
    return select(Reservation).options(
        selectinload(Reservation.court).selectinload(Court.club),
        selectinload(Reservation.payment),
        selectinload(Reservation.match),
        selectinload(Reservation.user))


def list_for_user(user):
    stmt = _base_query().where(Reservation.user_id == user.id).order_by(Reservation.start_at.desc())
    return list(db.session.execute(stmt).scalars())


def get_for_user(user, reservation_id):
    reservation = db.session.execute(
        _base_query().where(Reservation.id == reservation_id, Reservation.user_id == user.id)
    ).scalar_one_or_none()
    if reservation is None:
        raise AppError("not_found", "Réservation introuvable.", 404)
    return reservation


def _cancel(reservation):
    if reservation.status == "cancelled":
        raise AppError("already_cancelled", "Cette réservation est déjà annulée.", 409)
    if reservation.start_at <= now_local():
        raise AppError("cannot_cancel_started", "Impossible d'annuler une réservation déjà commencée ou passée.", 409)

    reservation.status = "cancelled"
    reservation.cancelled_at = utcnow()
    refunded_msg = ""
    if reservation.payment is not None:
        if reservation.payment.status == "paid":
            reservation.payment.status = "refunded"
            reservation.payment.refunded_at = utcnow()
            refunded_msg = f" Remboursement automatique de {reservation.payment.amount} TND effectué sur votre carte."
        elif reservation.payment.status == "pending":
            reservation.payment.status = "cancelled"

    from .notification_service import notify
    match = db.session.execute(
        select(Match).where(Match.reservation_id == reservation.id)).scalar_one_or_none()
    if match is not None:
        match.status = "cancelled"
        for p in match.participants:
            if p.user_id != reservation.user_id and p.status == "accepted":
                notify(
                    p.user_id,
                    "Match annulé",
                    f"Le match « {match.name} » prévu le {reservation.start_at.strftime('%d/%m/%Y à %H:%M')} a été annulé par l'organisateur.",
                    kind="cancellation",
                    link="matches.html",
                )

    notify(
        reservation.user_id,
        "Réservation annulée",
        f"La réservation PB-{reservation.id} ({reservation.start_at.strftime('%d/%m/%Y %H:%M')}) a été annulée.{refunded_msg}",
        kind="cancellation",
        link="reservations.html",
    )


def cancel_own(user, reservation_id):
    reservation = db.session.execute(
        _base_query().where(Reservation.id == reservation_id, Reservation.user_id == user.id)
        .with_for_update()).scalar_one_or_none()
    if reservation is None:
        raise AppError("not_found", "Réservation introuvable.", 404)
    _cancel(reservation)
    db.session.commit()
    return reservation


def _admin_stmt(args):
    stmt = _base_query().join(Reservation.user)
    if args.get("status") in ("confirmed", "cancelled"):
        stmt = stmt.where(Reservation.status == args["status"])
    if args.get("court_id", "").isdigit():
        stmt = stmt.where(Reservation.court_id == int(args["court_id"]))
    if args.get("date"):
        v = Validator({"date": args["date"]})
        day = v.date("date")
        v.raise_if_errors()
        stmt = stmt.where(
            Reservation.start_at >= datetime.combine(day, datetime.min.time()),
            Reservation.start_at < datetime.combine(day, datetime.min.time()) + timedelta(days=1),
        )
    q = (args.get("q") or "").strip()
    if q:
        from sqlalchemy import func, or_
        from ..models import User
        like = f"%{q.lower()}%"
        stmt = stmt.where(
            or_(
                func.lower(User.first_name).like(like),
                func.lower(User.last_name).like(like),
                func.lower(User.email).like(like),
            )
        )
    return stmt


def admin_list(args):
    from sqlalchemy import func
    page, per_page = paginate_args()
    stmt = _admin_stmt(args)
    total = db.session.execute(select(func.count()).select_from(stmt.order_by(None).subquery())).scalar_one()
    rows = db.session.execute(
        stmt.order_by(Reservation.start_at.desc()).limit(per_page).offset((page - 1) * per_page)
    ).scalars().all()
    return rows, total, page, per_page


def admin_export_rows(args):
    stmt = _admin_stmt(args).order_by(Reservation.start_at.desc())
    return list(db.session.execute(stmt).scalars())


def admin_cancel(reservation_id):
    reservation = db.session.execute(
        _base_query().where(Reservation.id == reservation_id).with_for_update()
    ).scalar_one_or_none()
    if reservation is None:
        raise AppError("not_found", "Réservation introuvable.", 404)
    _cancel(reservation)
    db.session.commit()
    return reservation
