from decimal import ROUND_HALF_UP, Decimal

from flask import current_app
from sqlalchemy import func, select
from sqlalchemy.orm import selectinload

from ..errors import AppError
from ..extensions import db
from ..models import (
    MATCH_LEVELS,
    RATING_IMPRESSIONS,
    Court,
    Match,
    MatchComment,
    MatchParticipant,
    MatchRating,
    Reservation,
    User,
    utcnow,
)
from ..utils import now_local
from ..validators import Validator
from . import notification_service, reservation_service


def _base_query():
    return select(Match).options(
        selectinload(Match.participants).selectinload(MatchParticipant.user),
        selectinload(Match.ratings),
        selectinload(Match.comments).selectinload(MatchComment.user),
        selectinload(Match.reservation).selectinload(Reservation.court).selectinload(Court.club),
    )


def list_open(args):
    stmt = _base_query().join(Match.reservation).where(
        Match.status.in_(("open", "full")), Reservation.start_at > now_local())
    if args.get("skill_level") in MATCH_LEVELS:
        stmt = stmt.where(Match.skill_level == args["skill_level"])
    if args.get("club_id", "").isdigit():
        stmt = stmt.where(Reservation.court.has(Court.club_id == int(args["club_id"])))
    matches = list(db.session.execute(stmt.order_by(Reservation.start_at)).scalars())
    q = (args.get("q") or "").strip().lower()
    if q:
        matches = [m for m in matches if q in m.name.lower()
                   or q in m.reservation.court.club.name.lower()
                   or q in m.reservation.court.club.location.lower()]
    return matches


def list_mine(user):
    stmt = _base_query().join(Match.participants).join(Match.reservation).where(
        MatchParticipant.user_id == user.id,
        MatchParticipant.status.in_(("accepted", "pending")),
    ).order_by(Reservation.start_at.desc())
    return list(db.session.execute(stmt).scalars().unique())


def get_match(match_id):
    match = db.session.execute(_base_query().where(Match.id == match_id)).scalar_one_or_none()
    if match is None:
        raise AppError("not_found", "Match introuvable.", 404)
    return match


def _accepted_count(match):
    return sum(1 for p in match.participants if p.status == "accepted")


def create_match(user, data):
    """Un match = un terrain réservé (CONFIRMED) par l'organisateur + places ouvertes."""
    v = Validator(data)
    name = v.string("name", max_len=120)
    description = v.string("description", required=False, max_len=300)
    level = v.choice("skill_level", MATCH_LEVELS, required=False, default="all")
    reservation_id = v.integer("reservation_id", required=False, min_value=1)
    if reservation_id is None:
        court_id = v.integer("court_id", min_value=1)
        day = v.date("date")
        start_time = v.time("start_time")
    else:
        court_id = day = start_time = None
    v.raise_if_errors()

    if reservation_id is not None:
        reservation = db.session.execute(
            select(Reservation)
            .where(Reservation.id == reservation_id, Reservation.user_id == user.id)
            .with_for_update()
        ).scalar_one_or_none()
        if reservation is None:
            raise AppError("not_found", "Réservation introuvable.", 404)
        if reservation.status != "confirmed":
            raise AppError("invalid_state", "Seule une réservation confirmée peut devenir un match.", 409)
        if reservation.payment is None or reservation.payment.status != "paid":
            raise AppError("payment_required", "La réservation doit être payée en ligne avant de créer un match.", 402)
        if reservation.start_at <= now_local():
            raise AppError("match_started", "Ce créneau est déjà passé.", 409)
        if db.session.execute(
            select(Match.id).where(Match.reservation_id == reservation.id).with_for_update()
        ).first():
            raise AppError("match_exists", "Un match est déjà associé à cette réservation.", 409)
    else:
        minutes = current_app.config["MATCH_DURATION_MINUTES"]
        reservation = reservation_service.book(user, court_id, day, start_time, minutes, data.get("payment"))

    match = Match(
        organizer_id=user.id,
        reservation_id=reservation.id,
        name=name,
        description=description,
        skill_level=level,
        max_players=current_app.config["MATCH_MAX_PLAYERS"],
        status="open",
    )
    match.participants.append(
        MatchParticipant(user_id=user.id, status="accepted", responded_at=utcnow())
    )
    db.session.add(match)
    db.session.flush()
    notification_service.notify(
        user.id,
        "Match publié",
        f"Votre match « {match.name} » est en ligne. Vous serez notifié dès qu'un joueur demande à rejoindre.",
        kind="match_created",
        link=f"matches.html?match_id={match.id}",
        related_match_id=match.id,
    )
    db.session.commit()
    return get_match(match.id)


def join_match(user, match_id, data=None):
    """Envoie une demande de participation (pending) et notifie l'organisateur."""
    v = Validator(data or {})
    message = v.string("message", required=False, max_len=200)
    v.raise_if_errors()

    match = db.session.execute(
        select(Match).where(Match.id == match_id).with_for_update()).scalar_one_or_none()
    if match is None:
        raise AppError("not_found", "Match introuvable.", 404)
    if match.status == "cancelled":
        raise AppError("match_cancelled", "Ce match a été annulé.", 409)
    if match.reservation.start_at <= now_local():
        raise AppError("match_started", "Ce match a déjà commencé.", 409)

    existing = next((p for p in match.participants if p.user_id == user.id), None)
    if existing is not None:
        if existing.status == "accepted":
            raise AppError("already_joined", "Vous participez déjà à ce match.", 409)
        if existing.status == "pending":
            raise AppError("request_pending", "Votre demande est déjà en attente de validation.", 409)
        raise AppError("request_rejected", "Votre demande précédente a été refusée par l'organisateur.", 409)

    if _accepted_count(match) >= match.max_players or match.status == "full":
        raise AppError("match_full", "Ce match est complet.", 409)

    match.participants.append(
        MatchParticipant(user_id=user.id, status="pending", message=message)
    )
    db.session.flush()
    notification_service.notify(
        match.organizer_id,
        "Nouvelle demande de match",
        f"{user.full_name} ({float(user.skill_rating):.1f} ★) souhaite rejoindre « {match.name} ».",
        kind="match_request",
        link=f"matches.html?match_id={match.id}",
        related_match_id=match.id,
        related_user_id=user.id,
    )
    db.session.commit()
    return get_match(match_id)


def _get_match_for_organizer(organizer, match_id):
    match = db.session.execute(
        select(Match).where(Match.id == match_id).with_for_update()
    ).scalar_one_or_none()
    if match is None:
        raise AppError("not_found", "Match introuvable.", 404)
    if match.organizer_id != organizer.id:
        raise AppError("forbidden", "Seul l'organisateur peut gérer les demandes de ce match.", 403)
    if match.status == "cancelled":
        raise AppError("match_cancelled", "Ce match a été annulé.", 409)
    if match.reservation.start_at <= now_local():
        raise AppError("match_started", "Ce match a déjà commencé.", 409)
    return match


def accept_request(organizer, match_id, target_user_id):
    match = _get_match_for_organizer(organizer, match_id)
    participant = next((p for p in match.participants if p.user_id == target_user_id), None)
    if participant is None:
        raise AppError("not_found", "Demande introuvable.", 404)
    if participant.status == "accepted":
        raise AppError("already_joined", "Ce joueur participe déjà au match.", 409)
    if participant.status != "pending":
        raise AppError("invalid_state", "Cette demande ne peut plus être acceptée.", 409)
    if _accepted_count(match) >= match.max_players:
        raise AppError("match_full", "Ce match est déjà complet.", 409)

    participant.status = "accepted"
    participant.responded_at = utcnow()
    db.session.flush()
    if _accepted_count(match) >= match.max_players:
        match.status = "full"

    notification_service.notify(
        target_user_id,
        "Demande acceptée !",
        f"{organizer.full_name} a accepté votre participation au match « {match.name} ».",
        kind="match_accepted",
        link=f"matches.html?match_id={match.id}",
        related_match_id=match.id,
        related_user_id=organizer.id,
    )
    db.session.commit()
    return get_match(match_id)


def reject_request(organizer, match_id, target_user_id):
    match = _get_match_for_organizer(organizer, match_id)
    participant = next((p for p in match.participants if p.user_id == target_user_id), None)
    if participant is None:
        raise AppError("not_found", "Demande introuvable.", 404)
    if participant.status != "pending":
        raise AppError("invalid_state", "Seule une demande en attente peut être refusée.", 409)

    participant.status = "rejected"
    participant.responded_at = utcnow()
    notification_service.notify(
        target_user_id,
        "Demande refusée",
        f"Votre demande pour le match « {match.name} » n'a pas été retenue.",
        kind="match_rejected",
        link=f"matches.html?match_id={match.id}",
        related_match_id=match.id,
        related_user_id=organizer.id,
    )
    db.session.commit()
    return get_match(match_id)


def leave_match(user, match_id):
    match = db.session.execute(
        select(Match).where(Match.id == match_id).with_for_update()).scalar_one_or_none()
    if match is None:
        raise AppError("not_found", "Match introuvable.", 404)
    if match.organizer_id == user.id:
        raise AppError("organizer_cannot_leave",
                       "L'organisateur ne peut pas quitter son match : annulez la réservation.", 409)
    participant = next((p for p in match.participants if p.user_id == user.id), None)
    if participant is None or participant.status == "rejected":
        raise AppError("not_joined", "Vous ne participez pas à ce match.", 409)
    if match.reservation.start_at <= now_local():
        raise AppError("match_started", "Ce match a déjà commencé.", 409)

    was_accepted = participant.status == "accepted"
    match.participants.remove(participant)
    db.session.flush()
    if was_accepted and match.status == "full" and _accepted_count(match) < match.max_players:
        match.status = "open"
    if was_accepted:
        notification_service.notify(
            match.organizer_id,
            "Un joueur a quitté le match",
            f"{user.full_name} s'est retiré du match « {match.name} ». Une place est de nouveau libre.",
            kind="match_leave",
            link=f"matches.html?match_id={match.id}",
            related_match_id=match.id,
            related_user_id=user.id,
        )
    db.session.commit()
    return get_match(match_id)


def rate_participant(rater, match_id, data):
    """Évalue un partenaire/adversaire après un match terminé et recalcule sa note accumulée."""
    v = Validator(data)
    ratee_id = v.integer("ratee_id", min_value=1)
    score = v.integer("score", min_value=1)
    impression = v.choice("impression", RATING_IMPRESSIONS, required=False, default="fair_play")
    comment = v.string("comment", required=False, max_len=280)
    if score is not None and score > 5:
        v._fail("score", "La note doit être comprise entre 1 et 5.")
    v.raise_if_errors()

    if ratee_id == rater.id:
        raise AppError("validation_error", "Vous ne pouvez pas vous évaluer vous-même.", 422)

    match = db.session.execute(_base_query().where(Match.id == match_id)).scalar_one_or_none()
    if match is None:
        raise AppError("not_found", "Match introuvable.", 404)
    if match.status == "cancelled":
        raise AppError("match_cancelled", "Impossible d'évaluer un match annulé.", 409)
    if match.reservation.end_at > now_local():
        raise AppError("match_not_finished", "Vous pourrez évaluer les joueurs une fois le match terminé.", 409)

    accepted_ids = {p.user_id for p in match.participants if p.status == "accepted"}
    if rater.id not in accepted_ids:
        raise AppError("forbidden", "Seuls les participants du match peuvent évaluer.", 403)
    if ratee_id not in accepted_ids:
        raise AppError("not_participant", "Ce joueur n'a pas participé à ce match.", 404)

    already = db.session.execute(
        select(MatchRating.id).where(
            MatchRating.match_id == match_id,
            MatchRating.rater_id == rater.id,
            MatchRating.ratee_id == ratee_id,
        )
    ).first()
    if already:
        raise AppError("already_rated", "Vous avez déjà évalué ce joueur pour ce match.", 409)

    ratee = db.session.execute(select(User).where(User.id == ratee_id).with_for_update()).scalar_one()

    rating = MatchRating(
        match_id=match_id,
        rater_id=rater.id,
        ratee_id=ratee_id,
        score=score,
        impression=impression,
        comment=comment,
    )
    db.session.add(rating)
    db.session.flush()

    total_count, total_sum = db.session.execute(
        select(func.count(MatchRating.id), func.coalesce(func.sum(MatchRating.score), 0)).where(
            MatchRating.ratee_id == ratee_id
        )
    ).one()
    ratee.rating_count = int(total_count)
    ratee.rating_sum = int(total_sum)
    # Moyenne bayésienne pondérée (prieur 3.0 sur 2 avis) pour éviter les variations extrêmes au 1er match
    accumulated = Decimal(str((3.0 * 2 + float(total_sum)) / (2 + int(total_count)))).quantize(
        Decimal("0.1"), rounding=ROUND_HALF_UP
    )
    ratee.skill_rating = max(Decimal("1.0"), min(Decimal("5.0"), accumulated))

    notification_service.notify(
        ratee_id,
        "Nouvelle évaluation reçue",
        f"{rater.first_name} vous a attribué {score}/5 ★ suite au match « {match.name} ». Note actuelle : {ratee.skill_rating} ★.",
        kind="rating_received",
        link="profile.html",
        related_match_id=match.id,
        related_user_id=rater.id,
    )
    db.session.commit()
    return get_match(match_id)


def _ensure_accepted_member(user, match):
    accepted_ids = {p.user_id for p in match.participants if p.status == "accepted"}
    if user.id not in accepted_ids:
        raise AppError("forbidden", "Seuls les participants acceptés peuvent accéder au chat du match.", 403)


def list_comments(user, match_id):
    match = get_match(match_id)
    _ensure_accepted_member(user, match)
    return list(match.comments)


def add_comment(user, match_id, data):
    v = Validator(data)
    content = v.string("content", min_len=1, max_len=300)
    v.raise_if_errors()

    match = get_match(match_id)
    _ensure_accepted_member(user, match)
    if match.status == "cancelled":
        raise AppError("match_cancelled", "Impossible de commenter un match annulé.", 409)

    comment = MatchComment(match_id=match.id, user_id=user.id, content=content)
    db.session.add(comment)
    db.session.flush()

    for p in match.participants:
        if p.status == "accepted" and p.user_id != user.id:
            notification_service.notify(
                p.user_id,
                f"Message dans « {match.name} »",
                f"{user.first_name} : {content[:180]}",
                kind="match_chat",
                link=f"matches.html?match_id={match.id}",
                related_match_id=match.id,
                related_user_id=user.id,
            )
    db.session.commit()
    return db.session.execute(
        select(MatchComment).options(selectinload(MatchComment.user)).where(MatchComment.id == comment.id)
    ).scalar_one()
