"""Modèles SQLAlchemy compatibles MySQL 8.4 LTS et SQLite (tests)."""
from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy import CheckConstraint, Index, UniqueConstraint

from .extensions import db

USER_STATUSES = ("active", "suspended", "pending_verification")
USER_LEVELS = ("beginner", "intermediate", "advanced")
MATCH_LEVELS = ("all",) + USER_LEVELS
SURFACES = ("indoor", "outdoor")
COURT_STATUSES = ("active", "maintenance")
CLUB_STATUSES = ("active", "inactive")
RESERVATION_STATUSES = ("confirmed", "cancelled")
MATCH_STATUSES = ("open", "full", "cancelled")
PARTICIPANT_STATUSES = ("pending", "accepted", "rejected")
RATING_IMPRESSIONS = ("fair_play", "great_partner", "competitive", "punctual", "learning")
PAYMENT_METHODS = ("online",)
PAYMENT_STATUSES = ("pending", "paid", "cancelled", "refunded")


def utcnow():
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _in(column, values):
    return column + " IN (" + ", ".join(f"'{v}'" for v in values) + ")"


class Role(db.Model):
    __tablename__ = "roles"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(20), nullable=False, unique=True)  # player | admin


class User(db.Model):
    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint(_in("status", USER_STATUSES), name="ck_users_status"),
        CheckConstraint(_in("skill_level", USER_LEVELS), name="ck_users_skill_level"),
        Index("ix_users_status", "status"),
    )
    id = db.Column(db.Integer, primary_key=True)
    role_id = db.Column(db.Integer, db.ForeignKey("roles.id"), nullable=False, index=True)
    first_name = db.Column(db.String(80), nullable=False)
    last_name = db.Column(db.String(80), nullable=False)
    email = db.Column(db.String(254), nullable=False, unique=True)
    phone = db.Column(db.String(30))
    city = db.Column(db.String(80))
    bio = db.Column(db.String(500))
    skill_level = db.Column(db.String(20), nullable=False, default="intermediate")
    skill_rating = db.Column(db.Numeric(3, 1), nullable=False, default=Decimal("3.0"))
    rating_count = db.Column(db.Integer, nullable=False, default=0)
    rating_sum = db.Column(db.Integer, nullable=False, default=0)
    password_hash = db.Column(db.String(255), nullable=False)
    status = db.Column(db.String(25), nullable=False, default="active")
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    role = db.relationship("Role")

    @property
    def role_name(self):
        return self.role.name

    @property
    def full_name(self):
        return f"{self.first_name} {self.last_name}"


class Club(db.Model):
    __tablename__ = "clubs"
    __table_args__ = (
        CheckConstraint(_in("status", CLUB_STATUSES), name="ck_clubs_status"),
        Index("ix_clubs_location_status", "location", "status"),
    )
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False, unique=True)
    location = db.Column(db.String(80), nullable=False)
    address = db.Column(db.String(200))
    description = db.Column(db.String(500))
    opens_at = db.Column(db.String(5), nullable=False, default="08:00")
    closes_at = db.Column(db.String(5), nullable=False, default="23:00")
    price_per_hour = db.Column(db.Numeric(8, 2), nullable=False)
    amenities = db.Column(db.String(300))
    status = db.Column(db.String(10), nullable=False, default="active")
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    courts = db.relationship(
        "Court", back_populates="club", order_by="Court.name", cascade="all, delete-orphan"
    )
    reviews = db.relationship(
        "ClubReview", back_populates="club", order_by="ClubReview.created_at.desc()", cascade="all, delete-orphan"
    )


class ClubReview(db.Model):
    __tablename__ = "club_reviews"
    __table_args__ = (
        UniqueConstraint("club_id", "user_id", name="uq_club_reviews_once"),
        CheckConstraint("score >= 1 AND score <= 5", name="ck_club_reviews_score"),
    )
    id = db.Column(db.Integer, primary_key=True)
    club_id = db.Column(db.Integer, db.ForeignKey("clubs.id"), nullable=False, index=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    score = db.Column(db.Integer, nullable=False)
    comment = db.Column(db.String(300))
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    club = db.relationship("Club", back_populates="reviews")
    user = db.relationship("User")


class Court(db.Model):
    __tablename__ = "courts"
    __table_args__ = (
        UniqueConstraint("club_id", "name", name="uq_courts_club_name"),
        CheckConstraint(_in("surface", SURFACES), name="ck_courts_surface"),
        CheckConstraint(_in("status", COURT_STATUSES), name="ck_courts_status"),
    )
    id = db.Column(db.Integer, primary_key=True)
    club_id = db.Column(db.Integer, db.ForeignKey("clubs.id"), nullable=False, index=True)
    name = db.Column(db.String(60), nullable=False)
    surface = db.Column(db.String(10), nullable=False, default="indoor")
    status = db.Column(db.String(15), nullable=False, default="active")
    price_per_hour = db.Column(db.Numeric(8, 2))
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    club = db.relationship("Club", back_populates="courts")

    @property
    def effective_price(self):
        return self.price_per_hour if self.price_per_hour is not None else self.club.price_per_hour


class Reservation(db.Model):
    __tablename__ = "reservations"
    __table_args__ = (
        CheckConstraint(_in("status", RESERVATION_STATUSES), name="ck_reservations_status"),
        CheckConstraint("end_at > start_at", name="ck_reservations_period"),
        Index("ix_reservations_court_start", "court_id", "start_at"),
        Index("ix_reservations_status_start", "status", "start_at"),
    )
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    court_id = db.Column(db.Integer, db.ForeignKey("courts.id"), nullable=False)
    start_at = db.Column(db.DateTime, nullable=False)
    end_at = db.Column(db.DateTime, nullable=False)
    total_price = db.Column(db.Numeric(10, 2), nullable=False)
    status = db.Column(db.String(15), nullable=False, default="confirmed")
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    cancelled_at = db.Column(db.DateTime)

    user = db.relationship("User")
    court = db.relationship("Court")
    payment = db.relationship("Payment", back_populates="reservation", uselist=False)
    match = db.relationship("Match", back_populates="reservation", uselist=False)

    @property
    def duration_minutes(self):
        return int((self.end_at - self.start_at).total_seconds() // 60)


class Match(db.Model):
    __tablename__ = "matches"
    __table_args__ = (
        CheckConstraint(_in("status", MATCH_STATUSES), name="ck_matches_status"),
        CheckConstraint(_in("skill_level", MATCH_LEVELS), name="ck_matches_skill_level"),
    )
    id = db.Column(db.Integer, primary_key=True)
    organizer_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    reservation_id = db.Column(db.Integer, db.ForeignKey("reservations.id"), nullable=False, unique=True)
    name = db.Column(db.String(120), nullable=False)
    description = db.Column(db.String(300))
    skill_level = db.Column(db.String(20), nullable=False, default="all")
    max_players = db.Column(db.Integer, nullable=False, default=4)
    status = db.Column(db.String(15), nullable=False, default="open")
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    organizer = db.relationship("User")
    reservation = db.relationship("Reservation", back_populates="match")
    participants = db.relationship(
        "MatchParticipant", back_populates="match", order_by="MatchParticipant.id", cascade="all, delete-orphan"
    )
    ratings = db.relationship(
        "MatchRating", back_populates="match", order_by="MatchRating.id", cascade="all, delete-orphan"
    )
    comments = db.relationship(
        "MatchComment", back_populates="match", order_by="MatchComment.created_at.asc()", cascade="all, delete-orphan"
    )


class MatchParticipant(db.Model):
    __tablename__ = "match_participants"
    __table_args__ = (
        UniqueConstraint("match_id", "user_id", name="uq_match_participants"),
        CheckConstraint(_in("status", PARTICIPANT_STATUSES), name="ck_match_participants_status"),
    )
    id = db.Column(db.Integer, primary_key=True)
    match_id = db.Column(db.Integer, db.ForeignKey("matches.id"), nullable=False, index=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    status = db.Column(db.String(15), nullable=False, default="accepted")
    message = db.Column(db.String(200))
    joined_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    responded_at = db.Column(db.DateTime)

    match = db.relationship("Match", back_populates="participants")
    user = db.relationship("User")


class MatchRating(db.Model):
    __tablename__ = "match_ratings"
    __table_args__ = (
        UniqueConstraint("match_id", "rater_id", "ratee_id", name="uq_match_ratings_once"),
        CheckConstraint("score >= 1 AND score <= 5", name="ck_match_ratings_score"),
        CheckConstraint(_in("impression", RATING_IMPRESSIONS), name="ck_match_ratings_impression"),
    )
    id = db.Column(db.Integer, primary_key=True)
    match_id = db.Column(db.Integer, db.ForeignKey("matches.id"), nullable=False, index=True)
    rater_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    ratee_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    score = db.Column(db.Integer, nullable=False)
    impression = db.Column(db.String(30), nullable=False, default="fair_play")
    comment = db.Column(db.String(280))
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    match = db.relationship("Match", back_populates="ratings")
    rater = db.relationship("User", foreign_keys=[rater_id])
    ratee = db.relationship("User", foreign_keys=[ratee_id])


class MatchComment(db.Model):
    __tablename__ = "match_comments"
    id = db.Column(db.Integer, primary_key=True)
    match_id = db.Column(db.Integer, db.ForeignKey("matches.id"), nullable=False, index=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    content = db.Column(db.String(300), nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    match = db.relationship("Match", back_populates="comments")
    user = db.relationship("User")


class Payment(db.Model):
    __tablename__ = "payments"
    __table_args__ = (
        CheckConstraint(_in("method", PAYMENT_METHODS), name="ck_payments_method"),
        CheckConstraint(_in("status", PAYMENT_STATUSES), name="ck_payments_status"),
        Index("ix_payments_status_created", "status", "created_at"),
    )
    id = db.Column(db.Integer, primary_key=True)
    reservation_id = db.Column(db.Integer, db.ForeignKey("reservations.id"), nullable=False, unique=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    amount = db.Column(db.Numeric(10, 2), nullable=False)
    discount_amount = db.Column(db.Numeric(10, 2), nullable=False, default=Decimal("0.00"))
    promo_code = db.Column(db.String(30))
    method = db.Column(db.String(10), nullable=False, default="online")
    status = db.Column(db.String(15), nullable=False, default="paid")
    card_brand = db.Column(db.String(20))
    card_last4 = db.Column(db.String(4))
    provider_reference = db.Column(db.String(120))
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    paid_at = db.Column(db.DateTime)
    refunded_at = db.Column(db.DateTime)

    reservation = db.relationship("Reservation", back_populates="payment")
    user = db.relationship("User")


class Notification(db.Model):
    __tablename__ = "notifications"
    __table_args__ = (Index("ix_notifications_user_read", "user_id", "is_read"),)
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    title = db.Column(db.String(120), nullable=False)
    message = db.Column(db.String(300), nullable=False)
    kind = db.Column(db.String(30), nullable=False, default="info")
    link = db.Column(db.String(200))
    related_match_id = db.Column(db.Integer, db.ForeignKey("matches.id", ondelete="SET NULL"), nullable=True)
    related_user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    is_read = db.Column(db.Boolean, nullable=False, default=False)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    user = db.relationship("User", foreign_keys=[user_id])


class TokenBlocklist(db.Model):
    __tablename__ = "token_blocklist"
    id = db.Column(db.Integer, primary_key=True)
    jti = db.Column(db.String(64), nullable=False, unique=True, index=True)
    token_type = db.Column(db.String(16), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True, index=True)
    revoked_at = db.Column(db.DateTime, nullable=False, default=utcnow)
