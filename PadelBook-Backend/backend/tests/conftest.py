import os
import sys
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from app import create_app  # noqa: E402
from app.cli import DEMO_CLUBS, ensure_roles  # noqa: E402
from app.extensions import db  # noqa: E402
from app.models import Club, Court, Role, User  # noqa: E402
from config import TestConfig  # noqa: E402
from werkzeug.security import generate_password_hash  # noqa: E402


@pytest.fixture()
def app(tmp_path):
    class Cfg(TestConfig):
        SQLALCHEMY_DATABASE_URI = f"sqlite:///{tmp_path / 'test.db'}"

    app = create_app(Cfg)
    with app.app_context():
        db.create_all()
        ensure_roles()
        roles = {r.name: r for r in db.session.query(Role)}
        db.session.add(User(first_name="Admin", last_name="Test", email="admin@test.tn",
                            role=roles["admin"], password_hash=generate_password_hash("AdminPass123")))
        for name, zone, price, opens, closes, amenities, courts in DEMO_CLUBS:
            club = Club(name=name, location=zone, price_per_hour=price, opens_at=opens,
                        closes_at=closes, amenities=amenities)
            club.courts = [Court(name=n, surface=s) for n, s in courts]
            db.session.add(club)
        db.session.commit()
    yield app


@pytest.fixture()
def client(app):
    return app.test_client()


def future_day(days=3):
    return (datetime.now(ZoneInfo('Africa/Tunis')) + timedelta(days=days)).date().isoformat()


@pytest.fixture()
def day():
    return future_day()


def auth(client, email, password):
    r = client.post("/api/auth/login", json={"email": email, "password": password})
    assert r.status_code == 200, r.get_json()
    return {"Authorization": "Bearer " + r.get_json()["access_token"]}


def make_player(client, n=1, password="Password123"):
    email = f"player{n}@test.tn"
    r = client.post("/api/auth/register", json={
        "first_name": f"Joueur{n}", "last_name": "Test", "email": email, "phone": "+216 20 123 456",
        "password": password})
    assert r.status_code == 201, r.get_json()
    return {"Authorization": "Bearer " + r.get_json()["access_token"]}, r.get_json()["user"]


@pytest.fixture()
def player(client):
    return make_player(client, 1)


@pytest.fixture()
def admin(client):
    return auth(client, "admin@test.tn", "AdminPass123")
