import secrets

from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import selectinload
from werkzeug.security import generate_password_hash

from ..errors import AppError
from ..extensions import db
from ..models import (USER_LEVELS, USER_STATUSES, Match, MatchParticipant, MatchRating, Reservation, Role, User)
from ..serializers import rating_review_dict
from ..utils import now_local, paginate_args
from ..validators import Validator
from .auth_service import get_role


def recent_reviews_for(user_id, limit=10):
    stmt = (
        select(MatchRating)
        .options(
            selectinload(MatchRating.rater),
            selectinload(MatchRating.match).selectinload(Match.reservation),
        )
        .where(MatchRating.ratee_id == user_id)
        .order_by(MatchRating.created_at.desc(), MatchRating.id.desc())
        .limit(limit)
    )
    return list(db.session.execute(stmt).scalars())


def profile_stats(user):
    now = now_local()
    upcoming = db.session.execute(
        select(func.count()).select_from(Reservation).where(
            Reservation.user_id == user.id, Reservation.status == "confirmed",
            Reservation.end_at > now)).scalar_one()
    played = db.session.execute(
        select(Reservation.start_at, Reservation.end_at).where(
            Reservation.user_id == user.id, Reservation.status == "confirmed",
            Reservation.end_at <= now)).all()
    hours = sum((e - s).total_seconds() for s, e in played) / 3600
    matches_played = db.session.execute(
        select(func.count()).select_from(MatchParticipant)
        .join(Match, Match.id == MatchParticipant.match_id)
        .join(Reservation, Reservation.id == Match.reservation_id)
        .where(MatchParticipant.user_id == user.id, MatchParticipant.status == "accepted",
               Match.status != "cancelled", Reservation.end_at <= now)).scalar_one()
    return {
        "stats": {
            "upcoming_reservations": upcoming,
            "hours_played": round(hours, 1),
            "matches_played": matches_played,
        },
        "recent_reviews": [rating_review_dict(r) for r in recent_reviews_for(user.id)],
    }


def get_public_profile(user_id):
    user = db.session.get(User, user_id)
    if user is None or user.status == "suspended":
        raise AppError("not_found", "Joueur introuvable.", 404)
    now = now_local()
    matches_played = db.session.execute(
        select(func.count()).select_from(MatchParticipant)
        .join(Match, Match.id == MatchParticipant.match_id)
        .join(Reservation, Reservation.id == Match.reservation_id)
        .where(MatchParticipant.user_id == user.id, MatchParticipant.status == "accepted",
               Match.status != "cancelled", Reservation.end_at <= now)).scalar_one()
    matches_organized = db.session.execute(
        select(func.count()).select_from(Match)
        .where(Match.organizer_id == user.id, Match.status != "cancelled")).scalar_one()
    played = db.session.execute(
        select(Reservation.start_at, Reservation.end_at)
        .join(Match, Match.reservation_id == Reservation.id)
        .join(MatchParticipant, MatchParticipant.match_id == Match.id)
        .where(MatchParticipant.user_id == user.id, MatchParticipant.status == "accepted",
               Match.status != "cancelled", Reservation.end_at <= now)).all()
    hours = sum((e - s).total_seconds() for s, e in played) / 3600
    stats = {
        "matches_played": matches_played,
        "matches_organized": matches_organized,
        "hours_played": round(hours, 1),
    }
    reviews = recent_reviews_for(user.id)
    return user, stats, reviews


def leaderboard(args):
    stmt = (
        select(User)
        .join(User.role)
        .where(Role.name == "player", User.status == "active")
    )
    if args.get("skill_level") in USER_LEVELS:
        stmt = stmt.where(User.skill_level == args["skill_level"])
    city = (args.get("city") or "").strip()
    if city:
        stmt = stmt.where(func.lower(User.city) == city.lower())
    players = list(
        db.session.execute(
            stmt.order_by(User.skill_rating.desc(), User.rating_count.desc(), User.id.asc()).limit(50)
        ).scalars()
    )
    if not players:
        return []
    now = now_local()
    rows = db.session.execute(
        select(MatchParticipant.user_id, func.count(MatchParticipant.id))
        .join(Match, Match.id == MatchParticipant.match_id)
        .join(Reservation, Reservation.id == Match.reservation_id)
        .where(
            MatchParticipant.user_id.in_([p.id for p in players]),
            MatchParticipant.status == "accepted",
            Match.status != "cancelled",
            Reservation.end_at <= now,
        )
        .group_by(MatchParticipant.user_id)
    ).all()
    played_map = dict(rows)
    return [
        {
            "rank": idx + 1,
            "id": u.id,
            "first_name": u.first_name,
            "last_name": u.last_name,
            "full_name": u.full_name,
            "initials": (u.first_name[:1] + u.last_name[:1]).upper(),
            "city": u.city,
            "skill_level": u.skill_level,
            "skill_rating": float(u.skill_rating),
            "rating_count": u.rating_count or 0,
            "matches_played": played_map.get(u.id, 0),
        }
        for idx, u in enumerate(players)
    ]


def update_me(user, data):
    v = Validator(data)
    first = v.string("first_name", required=False, max_len=80)
    last = v.string("last_name", required=False, max_len=80)
    email = v.email("email", required=False)
    phone = v.phone("phone")
    city = v.string("city", required=False, max_len=80)
    bio = v.string("bio", required=False, max_len=500)
    level = v.choice("skill_level", USER_LEVELS, required=False)
    v.raise_if_errors()

    if email and email != user.email:
        if db.session.execute(select(User.id).where(User.email == email, User.id != user.id)).first():
            raise AppError("email_taken", "Cette adresse e-mail est déjà utilisée.", 409)
        user.email = email
    if first:
        user.first_name = first
    if last:
        user.last_name = last
    for key, value in (("phone", phone), ("city", city), ("bio", bio)):
        if key in data:  # permet d'effacer un champ (chaîne vide -> NULL)
            setattr(user, key, value or None)
    if level:
        user.skill_level = level
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        raise AppError("email_taken", "Cette adresse e-mail est déjà utilisée.", 409)
    return user


# ---------------------------------------------------------------- administration

def admin_list(args):
    page, per_page = paginate_args()
    stmt = select(User).join(User.role)
    if args.get("role") in ("player", "admin"):
        stmt = stmt.where(Role.name == args["role"])
    if args.get("status") in USER_STATUSES:
        stmt = stmt.where(User.status == args["status"])
    q = (args.get("q") or "").strip().lower()
    if q:
        like = f"%{q}%"
        stmt = stmt.where(or_(func.lower(User.first_name).like(like), func.lower(User.last_name).like(like),
                              func.lower(User.email).like(like)))
    total = db.session.execute(select(func.count()).select_from(stmt.order_by(None).subquery())).scalar_one()
    users = db.session.execute(stmt.order_by(User.created_at.desc(), User.id.desc())
                               .limit(per_page).offset((page - 1) * per_page)).scalars().all()
    counts = {}
    if users:
        rows = db.session.execute(
            select(Reservation.user_id, func.count()).where(
                Reservation.user_id.in_([u.id for u in users]), Reservation.status == "confirmed")
            .group_by(Reservation.user_id)).all()
        counts = dict(rows)
    return users, counts, total, page, per_page


def admin_create(data):
    v = Validator(data)
    first, last = v.string("first_name", required=False, max_len=80), v.string("last_name", required=False, max_len=80)
    if not first and not last and data.get("full_name"):
        parts = str(data["full_name"]).strip().split(None, 1)
        first, last = parts[0], (parts[1] if len(parts) > 1 else "")
    if not first:
        v._fail("first_name", "Champ obligatoire.")
    if not last:
        v._fail("last_name", "Champ obligatoire.")
    email = v.email("email")
    phone = v.phone("phone")
    role = v.choice("role", ("player", "admin"), required=False, default="player")
    password = None
    if data.get("password"):
        from flask import current_app
        password = v.password("password", current_app.config["PASSWORD_MIN_LENGTH"])
    v.raise_if_errors()

    temporary = None
    if password is None:
        temporary = password = secrets.token_urlsafe(9)
    if db.session.execute(select(User.id).where(User.email == email)).first():
        raise AppError("email_taken", "Cette adresse e-mail est déjà utilisée.", 409)
    user = User(first_name=first, last_name=last, email=email, phone=phone,
                password_hash=generate_password_hash(password), role=get_role(role), status="active")
    db.session.add(user)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        raise AppError("email_taken", "Cette adresse e-mail est déjà utilisée.", 409)
    return user, temporary


def admin_update(actor, user_id, data):
    user = db.session.get(User, user_id)
    if user is None:
        raise AppError("not_found", "Utilisateur introuvable.", 404)
    v = Validator(data)
    status = v.choice("status", USER_STATUSES, required=False)
    role = v.choice("role", ("player", "admin"), required=False)
    v.raise_if_errors()
    if role and role != user.role_name:
        raise AppError(
            "forbidden",
            "La modification du rôle d'un compte existant est désactivée pour des raisons de sécurité.",
            403,
        )
    if user.id == actor.id and status and status != "active":
        raise AppError("forbidden", "Vous ne pouvez pas suspendre votre propre compte.", 409)
    if status:
        user.status = status
    db.session.commit()
    return user
