from datetime import datetime, timedelta

from flask import current_app
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import selectinload

from ..errors import AppError
from ..extensions import db
from ..models import CLUB_STATUSES, COURT_STATUSES, SURFACES, Club, ClubReview, Court, Reservation
from ..utils import now_local
from ..validators import Validator
from .reservation_service import day_bounds_minutes


def list_clubs(args, include_inactive=False):
    stmt = select(Club).options(
        selectinload(Club.courts),
        selectinload(Club.reviews).selectinload(ClubReview.user),
    )
    if not include_inactive:
        stmt = stmt.where(Club.status == "active")
    q = (args.get("q") or "").strip().lower()
    location = (args.get("location") or "").strip().lower()
    surface = (args.get("surface") or "").strip().lower()
    clubs = list(db.session.execute(stmt.order_by(Club.name)).scalars())
    if location:
        clubs = [c for c in clubs if c.location.lower() == location]
    if surface:
        clubs = [
            c for c in clubs
            if any(k.surface == surface and (include_inactive or k.status == "active") for k in c.courts)
        ]
    if q:
        clubs = [
            c for c in clubs
            if q in c.name.lower() or q in c.location.lower()
            or q in (c.address or "").lower() or q in (c.amenities or "").lower()
        ]
    sort_by = args.get("sort")
    if sort_by == "price":
        clubs.sort(key=lambda c: min([k.effective_price for k in c.courts] or [c.price_per_hour]))
    elif sort_by == "price_desc":
        clubs.sort(key=lambda c: min([k.effective_price for k in c.courts] or [c.price_per_hour]), reverse=True)
    elif sort_by == "courts":
        clubs.sort(key=lambda c: sum(1 for k in c.courts if k.status == "active"), reverse=True)
    elif sort_by == "rating":
        clubs.sort(
            key=lambda c: (
                sum(r.score for r in c.reviews) / len(c.reviews) if c.reviews else 0,
                len(c.reviews),
            ),
            reverse=True,
        )
    return clubs


def get_club(club_id):
    stmt = select(Club).options(
        selectinload(Club.courts),
        selectinload(Club.reviews).selectinload(ClubReview.user),
    ).where(Club.id == club_id)
    club = db.session.execute(stmt).scalar_one_or_none()
    if club is None:
        raise AppError("not_found", "Club introuvable.", 404)
    return club


def add_review(user, club_id, data):
    club = get_club(club_id)
    v = Validator(data)
    score = v.integer("score", min_value=1)
    comment = v.string("comment", required=False, max_len=300)
    if score is not None and score > 5:
        v._fail("score", "La note doit être comprise entre 1 et 5.")
    v.raise_if_errors()

    played_here = db.session.execute(
        select(Reservation.id)
        .join(Court, Court.id == Reservation.court_id)
        .where(
            Reservation.user_id == user.id,
            Court.club_id == club.id,
            Reservation.status == "confirmed",
        )
    ).first()
    if not played_here:
        raise AppError(
            "verified_booking_required",
            "Seuls les joueurs ayant déjà réservé dans ce club peuvent laisser un avis.",
            403,
        )

    existing = db.session.execute(
        select(ClubReview.id).where(ClubReview.club_id == club.id, ClubReview.user_id == user.id)
    ).first()
    if existing:
        raise AppError("already_reviewed", "Vous avez déjà publié un avis pour ce club.", 409)

    review = ClubReview(club_id=club.id, user_id=user.id, score=score, comment=comment)
    db.session.add(review)
    db.session.commit()
    return get_club(club.id)


def get_court(court_id):
    court = db.session.get(Court, court_id)
    if court is None:
        raise AppError("not_found", "Terrain introuvable.", 404)
    return court


def list_courts(args, include_inactive=False):
    stmt = select(Court).options(selectinload(Court.club))
    if args.get("club_id"):
        try:
            stmt = stmt.where(Court.club_id == int(args["club_id"]))
        except ValueError:
            raise AppError("validation_error", "club_id invalide.", 422)
    courts = list(db.session.execute(stmt.order_by(Court.club_id, Court.name)).scalars())
    if not include_inactive:
        courts = [c for c in courts if c.status == "active" and c.club.status == "active"]
    return courts


def availability(court_id, args):
    """Créneaux (pas de 30 min) libres pour une date et une durée données."""
    v = Validator(dict(args))
    day = v.date("date")
    minutes = v.integer("duration_minutes", required=False, default=60)
    v.raise_if_errors()
    cfg = current_app.config
    if minutes not in cfg["ALLOWED_DURATIONS"]:
        raise AppError("validation_error", "Données invalides.", 422,
                       {"duration_minutes": f"Valeurs autorisées : {list(cfg['ALLOWED_DURATIONS'])}."})
    court = get_court(court_id)
    open_min, close_min = day_bounds_minutes(court.club)
    day_start = datetime.combine(day, datetime.min.time())
    taken = list(db.session.execute(
        select(Reservation).where(
            Reservation.court_id == court.id, Reservation.status == "confirmed",
            Reservation.start_at < day_start + timedelta(days=2),
            Reservation.end_at > day_start)).scalars())
    now = now_local()
    bookable = court.status == "active" and court.club.status == "active"
    slots = []
    for start_min in range(open_min, close_min - minutes + 1, cfg["SLOT_STEP_MINUTES"]):
        start = day_start + timedelta(minutes=start_min)
        end = start + timedelta(minutes=minutes)
        free = bookable and start > now and not any(r.start_at < end and r.end_at > start for r in taken)
        slots.append({"start_time": start.strftime("%H:%M"), "end_time": end.strftime("%H:%M"),
                      "available": free})
    return {"court_id": court.id, "date": day.isoformat(), "duration_minutes": minutes, "slots": slots}


# ---------------------------------------------------------------- administration

def _commit_or_409(message):
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        raise AppError("conflict", message, 409)


def _club_fields(v, partial=False):
    req = not partial
    out = {
        "name": v.string("name", required=req, max_len=120),
        "location": v.string("location", required=req, max_len=80),
        "address": v.string("address", required=False, max_len=200),
        "description": v.string("description", required=False, max_len=500),
        "opens_at": v.hhmm("opens_at", required=False),
        "closes_at": v.hhmm("closes_at", required=False),
        "price_per_hour": v.decimal("price_per_hour", required=req, min_value=0),
        "status": v.choice("status", CLUB_STATUSES, required=False),
    }
    amenities = v.data.get("amenities")
    if isinstance(amenities, list):
        out["amenities"] = ", ".join(str(a).strip() for a in amenities if str(a).strip())[:300] or None
    elif isinstance(amenities, str):
        out["amenities"] = amenities.strip()[:300] or None
    return {k: val for k, val in out.items() if val is not None or k in v.data}


def create_club(data):
    v = Validator(data)
    fields = _club_fields(v)
    v.raise_if_errors()
    club = Club(**{k: val for k, val in fields.items() if val is not None})
    db.session.add(club)
    _commit_or_409("Un club portant ce nom existe déjà.")
    return club


def update_club(club_id, data):
    club = get_club(club_id)
    v = Validator(data)
    fields = _club_fields(v, partial=True)
    v.raise_if_errors()
    for key, value in fields.items():
        if value is None and key in ("name", "location", "price_per_hour", "opens_at", "closes_at", "status"):
            continue
        setattr(club, key, value)
    _commit_or_409("Un club portant ce nom existe déjà.")
    return club


def create_court(data):
    """`club_id` existant, ou `club_name` + `location` + `price_per_hour` (club créé à la volée,
    pour le formulaire « Ajouter un terrain »)."""
    v = Validator(data)
    club_id = v.integer("club_id", required=False)
    surface = v.choice("surface", SURFACES, required=False, default="indoor")
    status = v.choice("status", COURT_STATUSES, required=False, default="active")
    name = v.string("name", required=False, max_len=60)
    price = v.decimal("price_per_hour", required=False, min_value=0)
    club_name = v.string("club_name", required=False, max_len=120)
    location = v.string("location", required=False, max_len=80)
    if club_id is None:
        if not club_name:
            v._fail("club_id", "club_id ou club_name obligatoire.")
        if not location:
            v._fail("location", "Champ obligatoire si le club est créé.")
        if price is None:
            v._fail("price_per_hour", "Champ obligatoire si le club est créé.")
    v.raise_if_errors()

    if club_id is not None:
        club = get_club(club_id)
        court_price = price
    else:
        club = db.session.execute(select(Club).where(Club.name == club_name)).scalar_one_or_none()
        if club is None:
            club = Club(name=club_name, location=location, price_per_hour=price)
            db.session.add(club)
            db.session.flush()
        court_price = None if price == float(club.price_per_hour) else price
    if not name:
        name = f"Court {len(club.courts) + 1:02d}"
    court = Court(club_id=club.id, name=name, surface=surface, status=status, price_per_hour=court_price)
    db.session.add(court)
    _commit_or_409("Un terrain portant ce nom existe déjà dans ce club.")
    return court


def update_court(court_id, data):
    court = get_court(court_id)
    v = Validator(data)
    name = v.string("name", required=False, max_len=60)
    surface = v.choice("surface", SURFACES, required=False)
    status = v.choice("status", COURT_STATUSES, required=False)
    price = v.decimal("price_per_hour", required=False, min_value=0)
    v.raise_if_errors()
    if name:
        court.name = name
    if surface:
        court.surface = surface
    if status:
        court.status = status
    if "price_per_hour" in data:
        court.price_per_hour = price
    _commit_or_409("Un terrain portant ce nom existe déjà dans ce club.")
    return court
