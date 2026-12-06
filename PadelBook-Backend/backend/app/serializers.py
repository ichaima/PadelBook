from .utils import iso, money, now_local


def user_dict(u, extra=None):
    d = {
        "id": u.id, "first_name": u.first_name, "last_name": u.last_name, "email": u.email,
        "phone": u.phone, "city": u.city, "bio": u.bio, "role": u.role_name,
        "status": u.status, "skill_level": u.skill_level, "skill_rating": money(u.skill_rating),
        "rating_count": u.rating_count or 0,
        "created_at": iso(u.created_at),
    }
    if extra:
        d.update(extra)
    return d


def rating_review_dict(r):
    return {
        "id": r.id,
        "match_id": r.match_id,
        "match_name": r.match.name if r.match else None,
        "match_date": r.match.reservation.start_at.date().isoformat() if r.match and r.match.reservation else None,
        "score": r.score,
        "impression": r.impression,
        "comment": r.comment,
        "rater": {
            "id": r.rater.id,
            "first_name": r.rater.first_name,
            "initials": (r.rater.first_name[:1] + r.rater.last_name[:1]).upper(),
        } if r.rater else None,
        "created_at": iso(r.created_at),
    }


def public_profile_dict(u, stats, reviews):
    return {
        "id": u.id,
        "first_name": u.first_name,
        "last_name": u.last_name,
        "full_name": u.full_name,
        "initials": (u.first_name[:1] + u.last_name[:1]).upper(),
        "city": u.city,
        "bio": u.bio,
        "skill_level": u.skill_level,
        "skill_rating": money(u.skill_rating),
        "rating_count": u.rating_count or 0,
        "created_at": iso(u.created_at),
        "stats": stats,
        "recent_reviews": [rating_review_dict(r) for r in reviews],
    }


def court_dict(c, with_club=True):
    d = {
        "id": c.id, "club_id": c.club_id, "name": c.name, "surface": c.surface,
        "status": c.status, "price_per_hour": money(c.effective_price),
    }
    if with_club:
        d.update({"club_name": c.club.name, "location": c.club.location})
    return d


def club_review_dict(r):
    return {
        "id": r.id,
        "club_id": r.club_id,
        "score": r.score,
        "comment": r.comment,
        "user": {
            "id": r.user.id,
            "first_name": r.user.first_name,
            "full_name": r.user.full_name,
            "initials": (r.user.first_name[:1] + r.user.last_name[:1]).upper(),
        } if r.user else None,
        "created_at": iso(r.created_at),
    }


def club_dict(club, with_courts=True, with_reviews=False):
    prices = [c.effective_price for c in club.courts if c.status == "active"] or [club.price_per_hour]
    reviews = list(getattr(club, "reviews", []) or [])
    avg_rating = round(sum(r.score for r in reviews) / len(reviews), 1) if reviews else None
    d = {
        "id": club.id, "name": club.name, "location": club.location, "address": club.address,
        "description": club.description, "opens_at": club.opens_at, "closes_at": club.closes_at,
        "price_per_hour": money(club.price_per_hour), "price_from": money(min(prices)),
        "amenities": [a.strip() for a in (club.amenities or "").split(",") if a.strip()],
        "status": club.status, "courts_count": len(club.courts),
        "active_courts_count": sum(1 for c in club.courts if c.status == "active"),
        "average_rating": avg_rating,
        "reviews_count": len(reviews),
    }
    if with_courts:
        d["courts"] = [court_dict(c, with_club=False) for c in club.courts]
    if with_reviews:
        d["reviews"] = [club_review_dict(r) for r in reviews]
    return d


def payment_dict(p, with_context=False):
    d = {
        "id": p.id, "reference": f"TX-{p.id}", "reservation_id": p.reservation_id,
        "amount": money(p.amount), "discount_amount": money(p.discount_amount or 0),
        "promo_code": p.promo_code,
        "method": p.method, "status": p.status,
        "card_brand": p.card_brand, "card_last4": p.card_last4,
        "provider_reference": p.provider_reference,
        "created_at": iso(p.created_at), "paid_at": iso(p.paid_at),
        "refunded_at": iso(p.refunded_at),
    }
    if with_context:
        d["reservation_reference"] = f"PB-{p.reservation_id}"
        d["user"] = {"id": p.user.id, "name": p.user.full_name, "email": p.user.email}
    return d


def notification_dict(n):
    return {
        "id": n.id,
        "title": n.title,
        "message": n.message,
        "kind": n.kind,
        "link": n.link,
        "related_match_id": n.related_match_id,
        "related_user_id": n.related_user_id,
        "is_read": bool(n.is_read),
        "created_at": iso(n.created_at),
    }


def reservation_dict(r, with_user=False):
    now = now_local()
    if r.status == "cancelled":
        phase = "cancelled"
    elif r.end_at > now:
        phase = "upcoming"
    else:
        phase = "past"
    court = r.court
    d = {
        "id": r.id, "reference": f"PB-{r.id}", "status": r.status, "phase": phase,
        "club": {"id": court.club.id, "name": court.club.name, "location": court.club.location},
        "court": {"id": court.id, "name": court.name, "surface": court.surface},
        "start_at": iso(r.start_at), "end_at": iso(r.end_at),
        "date": r.start_at.date().isoformat(),
        "start_time": r.start_at.strftime("%H:%M"), "end_time": r.end_at.strftime("%H:%M"),
        "duration_minutes": r.duration_minutes, "total_price": money(r.total_price),
        "payment": payment_dict(r.payment) if r.payment else None,
        "match_id": r.match.id if r.match else None,
        "match_status": r.match.status if r.match else None,
        "created_at": iso(r.created_at), "cancelled_at": iso(r.cancelled_at),
    }
    if with_user:
        d["user"] = {"id": r.user.id, "name": r.user.full_name, "email": r.user.email}
    return d


def match_dict(m, current_user_id=None):
    res = m.reservation
    court = res.court
    accepted = [p for p in m.participants if p.status == "accepted"]
    pending = [p for p in m.participants if p.status == "pending"]
    players = [
        {
            "id": p.user.id,
            "first_name": p.user.first_name,
            "last_name": p.user.last_name,
            "full_name": p.user.full_name,
            "initials": (p.user.first_name[:1] + p.user.last_name[:1]).upper(),
            "skill_level": p.user.skill_level,
            "skill_rating": money(p.user.skill_rating),
            "rating_count": p.user.rating_count or 0,
            "is_organizer": p.user.id == m.organizer_id,
        }
        for p in accepted
    ]
    mine = next((p for p in m.participants if p.user_id == current_user_id), None)
    my_status = mine.status if mine else None
    is_past = res.end_at <= now_local()
    rated_user_ids = [
        rt.ratee_id for rt in getattr(m, "ratings", []) if rt.rater_id == current_user_id
    ]
    d = {
        "id": m.id,
        "name": m.name,
        "description": m.description,
        "skill_level": m.skill_level,
        "status": m.status,
        "club": {"id": court.club.id, "name": court.club.name, "location": court.club.location},
        "court": {"id": court.id, "name": court.name, "surface": court.surface},
        "start_at": iso(res.start_at),
        "end_at": iso(res.end_at),
        "date": res.start_at.date().isoformat(),
        "start_time": res.start_at.strftime("%H:%M"),
        "end_time": res.end_at.strftime("%H:%M"),
        "duration_minutes": res.duration_minutes,
        "price_per_player": round(float(res.total_price) / max(m.max_players, 1), 2),
        "organizer_id": m.organizer_id,
        "max_players": m.max_players,
        "players": players,
        "spots_left": max(m.max_players - len(players), 0),
        "joined": my_status == "accepted",
        "my_status": my_status,
        "is_past": is_past,
        "can_rate": is_past and my_status == "accepted" and m.status != "cancelled",
        "rated_user_ids": rated_user_ids,
        "pending_count": len(pending),
        "comments_count": len(getattr(m, "comments", []) or []),
    }
    if current_user_id == m.organizer_id:
        d["pending_requests"] = [
            {
                "user_id": p.user.id,
                "first_name": p.user.first_name,
                "last_name": p.user.last_name,
                "full_name": p.user.full_name,
                "initials": (p.user.first_name[:1] + p.user.last_name[:1]).upper(),
                "skill_level": p.user.skill_level,
                "skill_rating": money(p.user.skill_rating),
                "rating_count": p.user.rating_count or 0,
                "city": p.user.city,
                "message": p.message,
                "requested_at": iso(p.joined_at),
            }
            for p in pending
        ]
    return d


def match_comment_dict(c):
    return {
        "id": c.id,
        "match_id": c.match_id,
        "content": c.content,
        "user": {
            "id": c.user.id,
            "first_name": c.user.first_name,
            "full_name": c.user.full_name,
            "initials": (c.user.first_name[:1] + c.user.last_name[:1]).upper(),
            "skill_rating": money(c.user.skill_rating),
        } if c.user else None,
        "created_at": iso(c.created_at),
    }
