from datetime import datetime, timedelta

from sqlalchemy import func, select

from ..extensions import db
from ..models import Court, Payment, Reservation, User
from ..utils import money, now_local


def _month_bounds(ref):
    start = ref.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    nxt = (start + timedelta(days=32)).replace(day=1)
    prev = (start - timedelta(days=1)).replace(day=1)
    return prev, start, nxt


def _delta(current, previous):
    if not previous:
        return None
    return round((current - previous) * 100 / previous, 1)


def _count(model_col, lo, hi, *extra):
    stmt = select(func.count()).where(model_col >= lo, model_col < hi, *extra)
    return db.session.execute(stmt).scalar_one()


def overview(days=7):
    now = now_local()
    prev, start, nxt = _month_bounds(now)

    users_total = db.session.execute(select(func.count()).select_from(User)).scalar_one()
    users_month = _count(User.created_at, start, nxt)
    users_prev = _count(User.created_at, prev, start)

    res_month = _count(Reservation.created_at, start, nxt, Reservation.status == "confirmed")
    res_prev = _count(Reservation.created_at, prev, start, Reservation.status == "confirmed")
    res_cancelled_month = _count(Reservation.created_at, start, nxt, Reservation.status == "cancelled")
    pending_payments = db.session.execute(
        select(func.count()).select_from(Payment).where(Payment.status == "pending")
    ).scalar_one()

    def revenue(lo, hi):
        return db.session.execute(
            select(func.coalesce(func.sum(Payment.amount), 0)).where(
                Payment.status == "paid", Payment.paid_at >= lo, Payment.paid_at < hi)).scalar_one()

    rev_month, rev_prev = revenue(start, nxt), revenue(prev, start)
    rev_total = db.session.execute(
        select(func.coalesce(func.sum(Payment.amount), 0)).where(Payment.status == "paid")
    ).scalar_one()
    rev_refunded = db.session.execute(
        select(func.coalesce(func.sum(Payment.amount), 0)).where(Payment.status == "refunded")
    ).scalar_one()

    courts_total = db.session.execute(select(func.count()).select_from(Court)).scalar_one()
    courts_active = db.session.execute(
        select(func.count()).select_from(Court).where(Court.status == "active")).scalar_one()

    # Activité quotidienne : agrégation en Python (portable SQLite / MySQL)
    first_day = (now - timedelta(days=days - 1)).replace(hour=0, minute=0, second=0, microsecond=0)
    rows = db.session.execute(
        select(Reservation.start_at).where(
            Reservation.status == "confirmed", Reservation.start_at >= first_day,
            Reservation.start_at < first_day + timedelta(days=days))).scalars().all()
    per_day = {(first_day + timedelta(days=i)).date().isoformat(): 0 for i in range(days)}
    for start_at in rows:
        per_day[start_at.date().isoformat()] += 1

    paid_count = db.session.execute(
        select(func.count()).select_from(Payment).where(Payment.status == "paid")).scalar_one()
    refunded_count = db.session.execute(
        select(func.count()).select_from(Payment).where(Payment.status == "refunded")).scalar_one()
    tot = paid_count + refunded_count
    distribution = {
        "online": round(paid_count * 100 / tot, 1) if tot else 100,
        "refunded": round(refunded_count * 100 / tot, 1) if tot else 0,
        "on_site": 0,
    }

    return {
        "users": {"total": users_total, "new_this_month": users_month, "delta_pct": _delta(users_month, users_prev)},
        "reservations": {
            "this_month": res_month,
            "confirmed_this_month": res_month,
            "cancelled_this_month": res_cancelled_month,
            "total_this_month": res_month + res_cancelled_month,
            "pending_payments": pending_payments,
            "delta_pct": _delta(res_month, res_prev),
        },
        "revenue": {
            "this_month": money(rev_month),
            "total_paid": money(rev_total),
            "total_refunded": money(rev_refunded),
            "delta_pct": _delta(float(rev_month), float(rev_prev)),
        },
        "courts": {"total": courts_total, "active": courts_active},
        "activity": [{"date": d, "reservations": n} for d, n in per_day.items()],
        "payment_distribution": distribution,
    }
