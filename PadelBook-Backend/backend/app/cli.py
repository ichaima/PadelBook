import os
from datetime import datetime, timedelta
from decimal import Decimal
from pathlib import Path

import click
from sqlalchemy import func, select
from werkzeug.security import generate_password_hash

from .extensions import db
from .models import (
    Club,
    ClubReview,
    Court,
    Match,
    MatchComment,
    MatchParticipant,
    MatchRating,
    Notification,
    Payment,
    Reservation,
    Role,
    User,
    utcnow,
)
from .utils import now_local

DEMO_CLUBS = [
    ("Padel Arena Tunis", "Tunis", 40, "08:00", "23:00", "Parking, Vestiaires",
     [("Court 01", "indoor"), ("Court 02", "indoor"), ("Court 03", "outdoor"), ("Court 04", "outdoor")]),
    ("Green Point Padel", "Tunis", 35, "09:00", "00:00", "Parking, Vestiaires",
     [("Court 01", "outdoor"), ("Court 02", "outdoor"), ("Court 03", "indoor")]),
    ("Marsa Padel", "La Marsa", 45, "08:00", "23:00", "Parking, Vestiaires",
     [("Court 01", "indoor"), ("Court 02", "indoor")]),
    ("Padel Club Lac", "Les Berges du Lac", 30, "08:00", "22:00", "Parking",
     [("Court 01", "outdoor"), ("Court 02", "outdoor")]),
]


def ensure_roles():
    for name in ("player", "admin"):
        if db.session.execute(select(Role).where(Role.name == name)).scalar_one_or_none() is None:
            db.session.add(Role(name=name))
    db.session.commit()


def register_cli(app):
    @app.cli.command("init-db")
    def init_db():
        """Crée les tables (si absentes) et les rôles. Ne supprime rien."""
        db.create_all()
        ensure_roles()
        click.echo("Tables et rôles prêts.")

    @app.cli.command("seed")
    def seed():
        """Données de démonstration : compte admin, joueur démo, 4 clubs. Idempotent."""
        db.create_all()
        ensure_roles()
        roles = {r.name: r for r in db.session.execute(select(Role)).scalars()}
        admin_email = os.environ.get("SEED_ADMIN_EMAIL", "admin@padelbook.tn").lower()
        admin_pwd = os.environ.get("SEED_ADMIN_PASSWORD", "ChangeMe123!")
        for email, first, last, role, pwd, level, city, bio in (
            (admin_email, "Admin", "PadelBook", "admin", admin_pwd, "advanced", "Tunis", "Gestionnaire de la plateforme PadelBook."),
            ("joueur@padelbook.tn", "Joueur", "Démo", "player", "Joueur1234", "intermediate", "Tunis", "Joueur régulier à Tunis, toujours partant pour un double équilibré."),
            ("yassine@padelbook.tn", "Yassine", "Ben Salem", "player", "Joueur1234", "advanced", "La Marsa", "Joue à gauche, bon smash et esprit fair-play."),
            ("sara@padelbook.tn", "Sara", "Trabelsi", "player", "Joueur1234", "intermediate", "Les Berges du Lac", "Ambiance conviviale mais compétitive sur le court !"),
            ("mehdi@padelbook.tn", "Mehdi", "Khelifi", "player", "Joueur1234", "beginner", "Tunis", "Débutant motivé, je joue 2 fois par semaine."),
        ):
            if db.session.execute(select(User).where(User.email == email)).scalar_one_or_none() is None:
                db.session.add(User(
                    first_name=first, last_name=last, email=email,
                    role=roles[role], password_hash=generate_password_hash(pwd),
                    skill_level=level, city=city, bio=bio,
                ))
        for name, zone, price, opens, closes, amenities, courts in DEMO_CLUBS:
            if db.session.execute(select(Club).where(Club.name == name)).scalar_one_or_none():
                continue
            club = Club(
                name=name, location=zone, price_per_hour=price,
                opens_at=opens, closes_at=closes, amenities=amenities,
            )
            club.courts = [Court(name=n, surface=s) for n, s in courts]
            db.session.add(club)
        db.session.flush()

        if db.session.execute(select(func.count()).select_from(Match)).scalar_one() == 0:
            users_by_email = {
                u.email: u for u in db.session.execute(select(User)).scalars()
            }
            demo = users_by_email.get("joueur@padelbook.tn")
            yassine = users_by_email.get("yassine@padelbook.tn")
            sara = users_by_email.get("sara@padelbook.tn")
            mehdi = users_by_email.get("mehdi@padelbook.tn")
            all_courts = list(db.session.execute(select(Court).order_by(Court.id)).scalars())

            if demo and yassine and sara and mehdi and len(all_courts) >= 5:
                now = now_local()
                past_day = (now - timedelta(days=2)).date()
                past_start = datetime.combine(past_day, datetime.strptime("18:00", "%H:%M").time())
                past_end = past_start + timedelta(minutes=90)
                past_res = Reservation(
                    user_id=demo.id, court_id=all_courts[0].id,
                    start_at=past_start, end_at=past_end, total_price=Decimal("60.00"), status="confirmed",
                )
                db.session.add(past_res)
                db.session.flush()
                db.session.add(Payment(
                    reservation_id=past_res.id, user_id=demo.id, amount=Decimal("60.00"),
                    method="online", status="paid", card_brand="Visa", card_last4="4242",
                    provider_reference="PAY-SEED0001", paid_at=past_start - timedelta(days=1),
                ))
                past_match = Match(
                    organizer_id=demo.id, reservation_id=past_res.id,
                    name="Session Élite du Lac",
                    description="Match amical très rythmé — pensez à noter vos partenaires !",
                    skill_level="intermediate", max_players=4, status="full",
                )
                for p_user in (demo, yassine, sara, mehdi):
                    past_match.participants.append(MatchParticipant(user_id=p_user.id, status="accepted"))
                db.session.add(past_match)
                db.session.flush()

                # Initial ratings from the past match (leaving Sara unrated by demo so user can test rating!)
                seed_ratings = [
                    (yassine.id, demo.id, 5, "great_partner", "Super communication au filet !"),
                    (sara.id, demo.id, 4, "fair_play", "Très bon esprit d'équipe."),
                    (demo.id, yassine.id, 5, "competitive", "Excellent niveau et fair-play."),
                    (sara.id, yassine.id, 5, "punctual", "Toujours à l'heure, match top."),
                    (demo.id, mehdi.id, 4, "fair_play", "Belle progression sur le match."),
                    (yassine.id, sara.id, 4, "great_partner", "Très régulière en défense."),
                ]
                for rater_id, ratee_id, score, imp, comment in seed_ratings:
                    db.session.add(MatchRating(
                        match_id=past_match.id, rater_id=rater_id, ratee_id=ratee_id,
                        score=score, impression=imp, comment=comment,
                    ))
                db.session.flush()
                for u in (demo, yassine, sara, mehdi):
                    cnt, total = db.session.execute(
                        select(func.count(MatchRating.id), func.coalesce(func.sum(MatchRating.score), 0))
                        .where(MatchRating.ratee_id == u.id)
                    ).one()
                    u.rating_count = int(cnt)
                    u.rating_sum = int(total)
                    if cnt > 0:
                        u.skill_rating = Decimal(str(round((3.0 * 2 + float(total)) / (2 + int(cnt)), 1)))

                # Upcoming match organized by demo with 1 pending request from Sara
                f1_start = datetime.combine((now + timedelta(days=2)).date(), datetime.strptime("19:00", "%H:%M").time())
                f1_res = Reservation(
                    user_id=demo.id, court_id=all_courts[1].id,
                    start_at=f1_start, end_at=f1_start + timedelta(minutes=90),
                    total_price=Decimal("54.00"), status="confirmed",
                )
                db.session.add(f1_res)
                db.session.flush()
                db.session.add(Payment(
                    reservation_id=f1_res.id, user_id=demo.id, amount=Decimal("54.00"),
                    discount_amount=Decimal("6.00"), promo_code="PADEL10",
                    method="online", status="paid", card_brand="Visa", card_last4="4242",
                    provider_reference="PAY-SEED0002", paid_at=utcnow(),
                ))
                m1 = Match(
                    organizer_id=demo.id, reservation_id=f1_res.id,
                    name="Match Amical Soirée",
                    description="On cherche 2 joueurs niveau intermédiaire pour un 2v2 dynamique.",
                    skill_level="intermediate", max_players=4, status="open",
                )
                m1.participants.append(MatchParticipant(user_id=demo.id, status="accepted"))
                m1.participants.append(MatchParticipant(user_id=yassine.id, status="accepted"))
                m1.participants.append(MatchParticipant(
                    user_id=sara.id, status="pending",
                    message="Salut ! Dispo jeudi à 19h, je joue souvent côté droit.",
                ))
                db.session.add(m1)
                db.session.flush()
                db.session.add(MatchComment(
                    match_id=m1.id, user_id=demo.id,
                    content="Terrain réservé et payé en ligne ! J'apporte une boîte de balles neuves.",
                ))
                db.session.add(MatchComment(
                    match_id=m1.id, user_id=yassine.id,
                    content="Top ! J'arrive 10 minutes avant pour l'échauffement.",
                ))
                db.session.add(Notification(
                    user_id=demo.id,
                    title="Nouvelle demande de match",
                    message=f"Sara Trabelsi ({float(sara.skill_rating):.1f} ★) souhaite rejoindre « Match Amical Soirée ».",
                    kind="match_request",
                    link=f"matches.html?match_id={m1.id}",
                    related_match_id=m1.id,
                    related_user_id=sara.id,
                ))

                # Upcoming open match organized by Mehdi
                f2_start = datetime.combine((now + timedelta(days=3)).date(), datetime.strptime("18:30", "%H:%M").time())
                f2_res = Reservation(
                    user_id=mehdi.id, court_id=all_courts[4].id,
                    start_at=f2_start, end_at=f2_start + timedelta(minutes=90),
                    total_price=Decimal("67.50"), status="confirmed",
                )
                db.session.add(f2_res)
                db.session.flush()
                db.session.add(Payment(
                    reservation_id=f2_res.id, user_id=mehdi.id, amount=Decimal("67.50"),
                    method="online", status="paid", card_brand="Mastercard", card_last4="5555",
                    provider_reference="PAY-SEED0003", paid_at=utcnow(),
                ))
                m2 = Match(
                    organizer_id=mehdi.id, reservation_id=f2_res.id,
                    name="Afterwork Padel Marsa",
                    description="Partie détendue tous niveaux en fin de journée.",
                    skill_level="all", max_players=4, status="open",
                )
                m2.participants.append(MatchParticipant(user_id=mehdi.id, status="accepted"))
                m2.participants.append(MatchParticipant(user_id=yassine.id, status="accepted"))
                db.session.add(m2)

                # Club reviews from verified players
                db.session.add(ClubReview(
                    club_id=all_courts[0].club_id, user_id=demo.id, score=5,
                    comment="Excellents terrains panoramiques et vestiaires impeccables.",
                ))
                db.session.add(ClubReview(
                    club_id=all_courts[4].club_id, user_id=mehdi.id, score=5,
                    comment="Ambiance super sympa et très bon éclairage en soirée.",
                ))

        db.session.commit()
        click.echo(f"Seed terminé. Admin : {admin_email} (mot de passe : variable SEED_ADMIN_PASSWORD ou valeur par défaut).")

    @app.cli.command("export-sql")
    @click.option("--out", default="sql", help="Dossier de sortie")
    def export_sql(out):
        """Génère le DDL (MySQL 8.4 et SQLite) à partir des modèles — pour revue / exécution manuelle."""
        from sqlalchemy.dialects import mysql, sqlite
        from sqlalchemy.schema import CreateIndex, CreateTable

        Path(out).mkdir(parents=True, exist_ok=True)
        for dialect_name, dialect in (("mysql", mysql.dialect()), ("sqlite", sqlite.dialect())):
            chunks = []
            for table in db.metadata.sorted_tables:
                chunks.append(str(CreateTable(table).compile(dialect=dialect)).strip() + ";")
                for index in sorted(table.indexes, key=lambda i: i.name):
                    chunks.append(str(CreateIndex(index).compile(dialect=dialect)).strip() + ";")
            path = Path(out) / f"schema_{dialect_name}.sql"
            path.write_text(
                f"-- Généré par `flask export-sql` ({dialect_name})\n\n" + "\n\n".join(chunks) + "\n",
                encoding="utf-8",
            )
            click.echo(f"écrit : {path}")
