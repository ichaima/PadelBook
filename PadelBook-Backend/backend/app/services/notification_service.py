from sqlalchemy import func, select, update

from ..errors import AppError
from ..extensions import db
from ..models import Notification


def notify(user_id, title, message, kind="info", commit=False, link=None, related_match_id=None, related_user_id=None):
    n = Notification(
        user_id=user_id,
        title=title[:120],
        message=message[:300],
        kind=kind,
        link=link[:200] if link else None,
        related_match_id=related_match_id,
        related_user_id=related_user_id,
    )
    db.session.add(n)
    if commit:
        db.session.commit()
    return n


def list_for_user(user, limit=25):
    items = list(
        db.session.execute(
            select(Notification)
            .where(Notification.user_id == user.id)
            .order_by(Notification.created_at.desc(), Notification.id.desc())
            .limit(limit)
        ).scalars()
    )
    unread = db.session.execute(
        select(func.count())
        .select_from(Notification)
        .where(Notification.user_id == user.id, Notification.is_read.is_(False))
    ).scalar_one()
    return items, unread


def mark_read(user, notification_id):
    n = db.session.execute(
        select(Notification).where(Notification.id == notification_id, Notification.user_id == user.id)
    ).scalar_one_or_none()
    if n is None:
        raise AppError("not_found", "Notification introuvable.", 404)
    n.is_read = True
    db.session.commit()
    return n


def mark_all_read(user):
    db.session.execute(
        update(Notification)
        .where(Notification.user_id == user.id, Notification.is_read.is_(False))
        .values(is_read=True)
    )
    db.session.commit()
