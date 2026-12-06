import re
import secrets
from datetime import datetime
from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import selectinload

from ..errors import AppError
from ..extensions import db
from ..models import PAYMENT_METHODS, PAYMENT_STATUSES, Payment, Reservation, User, utcnow
from ..utils import money, now_local, paginate_args
from ..validators import Validator
from .notification_service import notify

PROMO_CODES = {
    "PADEL10": {"type": "percent", "value": Decimal("10"), "label": "-10% Réduction"},
    "PADEL20": {"type": "percent", "value": Decimal("20"), "label": "-20% Offre Club"},
    "BIENVENUE": {"type": "fixed", "value": Decimal("5.00"), "label": "-5 TND Bienvenue"},
}


def _luhn_ok(digits):
    total = 0
    for idx, ch in enumerate(reversed(digits)):
        n = int(ch)
        if idx % 2 == 1:
            n *= 2
            if n > 9:
                n -= 9
        total += n
    return total % 10 == 0


def _detect_brand(digits):
    if digits.startswith("4"):
        return "Visa"
    if re.match(r"^(5[1-5]|222[1-9]|22[3-9]|2[3-6]|27[01]|2720)", digits):
        return "Mastercard"
    if digits.startswith(("34", "37")):
        return "Amex"
    return "Carte Bancaire"


def compute_promo(code, base_amount):
    base = Decimal(str(base_amount)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    clean = (code or "").strip().upper()
    if not clean:
        return None, Decimal("0.00"), base, None
    rule = PROMO_CODES.get(clean)
    if not rule:
        raise AppError("invalid_promo", f"Code promo « {clean} » invalide ou expiré.", 422)
    if rule["type"] == "percent":
        discount = (base * rule["value"] / Decimal("100")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    else:
        discount = min(rule["value"], max(base - Decimal("1.00"), Decimal("0.00")))
    final = max(base - discount, Decimal("1.00")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return clean, discount, final, rule["label"]


def validate_promo_request(data):
    v = Validator(data)
    code = v.string("code", max_len=30)
    amount = v.decimal("amount", min_value=1)
    v.raise_if_errors()
    clean, discount, final, label = compute_promo(code, amount)
    return {
        "valid": True,
        "code": clean,
        "label": label,
        "discount_amount": money(discount),
        "final_amount": money(final),
    }


def validate_online_payment(payment_data):
    """Valide une carte bancaire en ligne (espèces/sur place refusés)."""
    if not isinstance(payment_data, dict):
        raise AppError(
            "payment_required",
            "Paiement en ligne obligatoire : veuillez renseigner vos coordonnées bancaires pour confirmer.",
            402,
        )
    method = str(payment_data.get("method", "online")).strip().lower()
    if method == "on_site":
        raise AppError(
            "cash_disabled",
            "Le paiement en espèces sur place n'est pas accepté. Seul le paiement en ligne est autorisé.",
            422,
        )
    if method != "online":
        raise AppError("validation_error", "Méthode de paiement invalide (seul 'online' est accepté).", 422)

    v = Validator(payment_data)
    holder = v.string("card_holder", min_len=2, max_len=100)
    raw_num = v.string("card_number", min_len=13, max_len=25)
    expiry = v.string("expiry", min_len=4, max_len=7)
    cvc = v.string("cvc", min_len=3, max_len=4)
    promo_code = v.string("promo_code", required=False, max_len=30)
    v.raise_if_errors()

    digits = re.sub(r"[\s-]+", "", raw_num)
    if not digits.isdigit() or not (13 <= len(digits) <= 19) or not _luhn_ok(digits):
        raise AppError("invalid_card", "Numéro de carte bancaire invalide.", 422, {"card_number": "Numéro de carte invalide."})

    m = re.match(r"^(0[1-9]|1[0-2])[/\-]?(\d{2}|\d{4})$", expiry.strip())
    if not m:
        raise AppError("invalid_expiry", "Date d'expiration invalide (format MM/AA).", 422, {"expiry": "Format MM/AA attendu."})
    exp_month = int(m.group(1))
    exp_year = int(m.group(2))
    if exp_year < 100:
        exp_year += 2000
    now = now_local()
    if (exp_year, exp_month) < (now.year, now.month):
        raise AppError("card_expired", "Cette carte bancaire est expirée.", 422, {"expiry": "Carte expirée."})

    if not cvc.isdigit() or len(cvc) not in (3, 4):
        raise AppError("invalid_cvc", "Code CVC invalide (3 ou 4 chiffres).", 422, {"cvc": "3 ou 4 chiffres requis."})

    return {
        "card_holder": holder,
        "card_brand": _detect_brand(digits),
        "card_last4": digits[-4:],
        "promo_code": promo_code,
    }


def record_paid_payment(user, reservation, validated_card, promo_clean, discount, final_amount):
    """Crée un paiement en ligne déjà validé et encaissé (à appeler dans la transaction de réservation)."""
    payment = Payment(
        reservation_id=reservation.id,
        user_id=user.id,
        amount=final_amount,
        discount_amount=discount,
        promo_code=promo_clean,
        method="online",
        status="paid",
        card_brand=validated_card["card_brand"],
        card_last4=validated_card["card_last4"],
        provider_reference=f"PAY-{secrets.token_hex(5).upper()}",
        paid_at=utcnow(),
    )
    db.session.add(payment)
    return payment


def create_payment(user, data):
    """Endpoint direct POST /api/payments : paiement en ligne uniquement (pas d'espèces)."""
    v = Validator(data)
    reservation_id = v.integer("reservation_id", min_value=1)
    method = str(data.get("method", "online")).strip().lower()
    v.raise_if_errors()

    if method == "on_site":
        raise AppError(
            "cash_disabled",
            "Le paiement en espèces sur place est désactivé. Utilisez le paiement en ligne.",
            422,
        )

    card = validate_online_payment(data)

    reservation = db.session.execute(
        select(Reservation)
        .where(Reservation.id == reservation_id, Reservation.user_id == user.id)
        .with_for_update()
    ).scalar_one_or_none()
    if reservation is None:
        raise AppError("not_found", "Réservation introuvable.", 404)
    if reservation.status != "confirmed":
        raise AppError("reservation_not_payable", "Seule une réservation confirmée peut être payée.", 409)
    if db.session.execute(select(Payment.id).where(Payment.reservation_id == reservation.id)).first():
        raise AppError("payment_exists", "Cette réservation est déjà payée.", 409)

    promo_clean, discount, final_amount, _ = compute_promo(card.get("promo_code"), reservation.total_price)
    reservation.total_price = final_amount
    payment = record_paid_payment(user, reservation, card, promo_clean, discount, final_amount)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        raise AppError("payment_exists", "Cette réservation est déjà payée.", 409)
    return payment


def list_for_user(user):
    stmt = select(Payment).where(Payment.user_id == user.id).order_by(Payment.created_at.desc())
    return list(db.session.execute(stmt).scalars())


def get_for_user(user, payment_id):
    p = db.session.execute(
        select(Payment).where(Payment.id == payment_id, Payment.user_id == user.id)
    ).scalar_one_or_none()
    if p is None:
        raise AppError("not_found", "Paiement introuvable.", 404)
    return p


def _admin_stmt(args):
    filters = []
    if args.get("status") in PAYMENT_STATUSES:
        filters.append(Payment.status == args["status"])
    if args.get("method") in PAYMENT_METHODS:
        filters.append(Payment.method == args["method"])
    stmt = select(Payment).options(selectinload(Payment.user)).join(Payment.user)
    q = (args.get("q") or "").strip().lower()
    if q:
        like = f"%{q}%"
        filters.append(
            or_(
                func.lower(User.first_name).like(like),
                func.lower(User.last_name).like(like),
                func.lower(User.email).like(like),
            )
        )
    for f in filters:
        stmt = stmt.where(f)
    return stmt


def admin_list(args):
    page, per_page = paginate_args()
    stmt = _admin_stmt(args)
    total = db.session.execute(select(func.count()).select_from(stmt.order_by(None).subquery())).scalar_one()
    rows = db.session.execute(
        stmt.order_by(Payment.created_at.desc()).limit(per_page).offset((page - 1) * per_page)
    ).scalars().all()
    return rows, total, page, per_page


def admin_export_rows(args):
    return list(db.session.execute(_admin_stmt(args).order_by(Payment.created_at.desc())).scalars())


def summary():
    amt = func.coalesce(func.sum(Payment.amount), 0)
    total_paid, paid_count = db.session.execute(
        select(amt, func.count()).where(Payment.status == "paid")
    ).one()
    total_refunded, refunded_count = db.session.execute(
        select(amt, func.count()).where(Payment.status == "refunded")
    ).one()
    pending_amount, pending_count = db.session.execute(
        select(amt, func.count()).where(Payment.status == "pending")
    ).one()
    return {
        "total_paid": money(total_paid),
        "paid_count": paid_count,
        "total_refunded": money(total_refunded),
        "refunded_count": refunded_count,
        "net_revenue": money(Decimal(str(total_paid))),
        "paid_by_method": {"online": money(total_paid)},
        "pending_amount": money(pending_amount),
        "pending_count": pending_count,
    }


def mark_paid(payment_id):
    payment = db.session.execute(
        select(Payment).where(Payment.id == payment_id).with_for_update()
    ).scalar_one_or_none()
    if payment is None:
        raise AppError("not_found", "Paiement introuvable.", 404)
    if payment.status != "pending":
        raise AppError("invalid_state", f"Impossible de valider un paiement au statut « {payment.status} ».", 409)
    payment.status = "paid"
    payment.paid_at = utcnow()
    notify(
        payment.user_id,
        "Paiement encaissé",
        f"Votre paiement TX-{payment.id} ({payment.amount} TND) a été validé.",
        kind="payment",
    )
    db.session.commit()
    return payment


def refund(payment_id):
    payment = db.session.execute(
        select(Payment).where(Payment.id == payment_id).with_for_update()
    ).scalar_one_or_none()
    if payment is None:
        raise AppError("not_found", "Paiement introuvable.", 404)
    if payment.status != "paid":
        raise AppError("invalid_state", f"Impossible de rembourser un paiement au statut « {payment.status} ».", 409)
    payment.status = "refunded"
    payment.refunded_at = utcnow()
    notify(
        payment.user_id,
        "Paiement remboursé",
        f"Votre paiement TX-{payment.id} ({payment.amount} TND) a été remboursé sur votre carte.",
        kind="payment",
    )
    db.session.commit()
    return payment
