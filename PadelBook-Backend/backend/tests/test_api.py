import threading

from conftest import auth, make_player

TEST_CARD = {
    "method": "online",
    "card_holder": "Joueur Test",
    "card_number": "4242 4242 4242 4242",
    "expiry": "12/30",
    "cvc": "123",
}


def book(client, headers, day, start="18:00", duration=90, court_id=1, payment=None):
    return client.post("/api/reservations", headers=headers, json={
        "court_id": court_id, "date": day, "start_time": start, "duration": duration / 60,
        "payment": TEST_CARD if payment is None else payment})


# ------------------------------------------------------------------ auth
def test_register_returns_token_and_forces_player_role(client):
    r = client.post("/api/auth/register", json={
        "first_name": "A", "last_name": "B", "email": "A@Test.tn", "password": "Password123", "role": "admin"})
    body = r.get_json()
    assert r.status_code == 201 and body["access_token"]
    assert body["user"]["role"] == "player" and body["user"]["email"] == "a@test.tn"
    assert "password_hash" not in body["user"]


def test_register_validation_and_duplicate(client):
    r = client.post("/api/auth/register", json={"first_name": "", "email": "nope", "password": "123"})
    assert r.status_code == 422
    assert {"first_name", "last_name", "email", "password"} <= set(r.get_json()["details"])
    make_player(client, 1)
    dup = client.post("/api/auth/register", json={
        "first_name": "X", "last_name": "Y", "email": "player1@test.tn", "password": "Password123"})
    assert dup.status_code == 409 and dup.get_json()["error"] == "email_taken"


def test_login_and_me(client, player):
    headers, user = player
    assert client.post("/api/auth/login", json={"email": user["email"], "password": "bad"}).status_code == 401
    assert client.get("/api/auth/me", headers=headers).get_json()["email"] == user["email"]
    assert client.get("/api/auth/me").status_code == 401
    assert client.get("/api/auth/me", headers={"Authorization": "Bearer xxx"}).status_code == 401


def test_invalid_json_body(client):
    r = client.post("/api/auth/login", data="pas du json", content_type="application/json")
    assert r.status_code == 400 and r.get_json()["error"] == "invalid_json"


# ------------------------------------------------------------------ clubs / courts
def test_clubs_courts_and_availability(client, player, day):
    headers, _ = player
    assert client.get("/api/clubs").status_code == 401
    clubs = client.get("/api/clubs", headers=headers).get_json()
    assert len(clubs) == 4 and clubs[0]["courts"]
    assert client.get("/api/clubs?q=marsa", headers=headers).get_json()[0]["name"] == "Marsa Padel"
    assert len(client.get("/api/courts", headers=headers).get_json()) == 11
    assert client.get("/api/courts/9999", headers=headers).status_code == 404
    slots = client.get(f"/api/courts/1/availability?date={day}&duration_minutes=90", headers=headers).get_json()["slots"]
    assert slots[0]["start_time"] == "08:00" and slots[-1]["end_time"] == "23:00"
    assert all(s["available"] for s in slots)
    book(client, headers, day, "18:00", 90)
    slots = client.get(f"/api/courts/1/availability?date={day}&duration_minutes=60", headers=headers).get_json()["slots"]
    busy = {s["start_time"] for s in slots if not s["available"]}
    assert busy == {"17:30", "18:00", "18:30", "19:00"}  # 19:00-20:00 chevauche 18:00-19:30
    bad = client.get(f"/api/courts/1/availability?date={day}&duration_minutes=45", headers=headers)
    assert bad.status_code == 422


def test_closing_after_midnight_club(client, player, day):
    headers, _ = player
    court = next(c for c in client.get("/api/courts", headers=headers).get_json() if c["club_name"] == "Green Point Padel")
    assert book(client, headers, day, "22:30", 90, court["id"]).status_code == 201  # finit à 00:00
    assert book(client, headers, day, "23:00", 90, court["id"]).status_code == 409  # dépasserait minuit


# ------------------------------------------------------------------ reservations
def test_reservation_flow(client, player, admin, day):
    headers, _ = player
    r = book(client, headers, day, "18:00", 90)
    body = r.get_json()
    assert r.status_code == 201 and body["status"] == "confirmed" and body["total_price"] == 60.0
    assert body["end_time"] == "19:30" and body["phase"] == "upcoming" and body["reference"].startswith("PB-")

    clash = book(client, headers, day, "19:00", 60)
    assert clash.status_code == 409 and clash.get_json()["error"] == "slot_taken"
    assert book(client, headers, day, "19:30", 60).status_code == 201  # collé, sans chevauchement
    assert book(client, headers, day, "07:00", 60).get_json()["error"] == "outside_opening_hours"
    assert book(client, headers, day, "18:15", 60, 2).status_code == 422
    assert book(client, headers, "2020-01-01", "18:00", 60).get_json()["error"] == "slot_in_past"
    assert client.post("/api/reservations", headers=headers, json={
        "court_id": 1, "date": day, "start_time": "10:00", "duration": 3, "payment": TEST_CARD}).status_code == 422
    assert book(client, headers, day, "10:00", 60, 9999).status_code == 404

    # Sans paiement en ligne -> 402 payment_required ; espèces -> 422 cash_disabled
    no_pay = client.post("/api/reservations", headers=headers, json={
        "court_id": 1, "date": day, "start_time": "12:00", "duration": 1})
    assert no_pay.status_code == 402 and no_pay.get_json()["error"] == "payment_required"
    cash_pay = book(client, headers, day, "12:00", 60, 1, payment={"method": "on_site"})
    assert cash_pay.status_code == 422 and cash_pay.get_json()["error"] == "cash_disabled"

    assert client.get("/api/reservations", headers=headers).get_json()[0]["court"]["name"]
    assert book(client, admin, day, "12:00").status_code == 403  # l'ADMIN n'a pas les droits PLAYER
    assert client.get("/api/reservations", headers=admin).status_code == 403

    other, _ = make_player(client, 2)
    assert client.delete(f"/api/reservations/{body['id']}", headers=other).status_code == 404
    cancelled = client.delete(f"/api/reservations/{body['id']}", headers=headers).get_json()
    assert cancelled["status"] == "cancelled" and cancelled["payment"]["status"] == "refunded"
    assert client.delete(f"/api/reservations/{body['id']}", headers=headers).status_code == 409
    assert book(client, other, day, "18:00", 90).status_code == 201  # créneau libéré


def test_concurrent_booking_same_slot_only_one_wins(app, day):
    results = []

    def worker(n):
        c = app.test_client()
        headers, _ = make_player(c, n)
        results.append(book(c, headers, day, "20:00", 60).status_code)

    threads = [threading.Thread(target=worker, args=(n,)) for n in range(1, 7)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert sorted(results).count(201) == 1 and sorted(results).count(409) == 5, results


# ------------------------------------------------------------------ matchs
def test_match_flow_with_organizer_approval_and_notifications(client, player, day):
    headers, org_user = player
    m = client.post("/api/matches", headers=headers, json={
        "name": "Match du soir", "description": "2v2 convivial", "court_id": 2,
        "date": day, "start_time": "19:00", "skill_level": "intermediate", "payment": TEST_CARD})
    body = m.get_json()
    assert m.status_code == 201 and body["spots_left"] == 3 and body["joined"] is True
    assert body["my_status"] == "accepted" and body["description"] == "2v2 convivial"
    assert book(client, headers, day, "19:30", 60, 2).get_json()["error"] == "slot_taken"  # terrain réservé par le match

    others = [make_player(client, n) for n in (2, 3, 4, 5)]
    assert client.post(f"/api/matches/{body['id']}/join", headers=headers).get_json()["error"] == "already_joined"

    # Joueur 2 demande à rejoindre -> en attente + notif à l'organisateur
    req2 = client.post(f"/api/matches/{body['id']}/join", headers=others[0][0], json={"message": "Dispo à 19h !"})
    assert req2.status_code == 200 and req2.get_json()["my_status"] == "pending" and req2.get_json()["spots_left"] == 3
    assert client.post(f"/api/matches/{body['id']}/join", headers=others[0][0]).get_json()["error"] == "request_pending"

    org_notifs = client.get("/api/notifications", headers=headers).get_json()
    assert any(n["kind"] == "match_request" and n["related_user_id"] == others[0][1]["id"] for n in org_notifs["items"])

    # Un non-organisateur ne peut pas accepter/refuser
    assert client.post(
        f"/api/matches/{body['id']}/requests/{others[0][1]['id']}/accept", headers=others[1][0]
    ).status_code == 403

    # Joueur 3 demande et est refusé
    client.post(f"/api/matches/{body['id']}/join", headers=others[1][0])
    rej = client.post(f"/api/matches/{body['id']}/requests/{others[1][1]['id']}/reject", headers=headers)
    assert rej.status_code == 200 and rej.get_json()["spots_left"] == 3
    assert client.post(f"/api/matches/{body['id']}/join", headers=others[1][0]).get_json()["error"] == "request_rejected"
    p3_notifs = client.get("/api/notifications", headers=others[1][0]).get_json()
    assert any(n["kind"] == "match_rejected" for n in p3_notifs["items"])

    # Joueur 2, 4 et 5 demandent et sont acceptés -> match complet
    for h, u in (others[0], others[2], others[3]):
        client.post(f"/api/matches/{body['id']}/join", headers=h)
        res = client.post(f"/api/matches/{body['id']}/requests/{u['id']}/accept", headers=headers)
        assert res.status_code == 200

    p2_notifs = client.get("/api/notifications", headers=others[0][0]).get_json()
    assert any(n["kind"] == "match_accepted" for n in p2_notifs["items"])

    full = client.get("/api/matches", headers=others[0][0]).get_json()[0]
    assert full["status"] == "full" and full["spots_left"] == 0 and len(full["players"]) == 4

    # Joueur 6 ne peut plus demander sur un match complet
    p6_headers, _ = make_player(client, 6)
    assert client.post(f"/api/matches/{body['id']}/join", headers=p6_headers).get_json()["error"] == "match_full"

    assert client.delete(f"/api/matches/{body['id']}/join", headers=others[0][0]).get_json()["status"] == "open"
    assert client.delete(f"/api/matches/{body['id']}/join", headers=headers).status_code == 409  # organisateur
    assert len(client.get("/api/matches/mine", headers=others[2][0]).get_json()) == 1
    assert client.get("/api/matches?skill_level=advanced", headers=headers).get_json() == []

    # Profil public du joueur (sans fuite d'e-mail)
    pub = client.get(f"/api/users/{others[0][1]['id']}", headers=headers).get_json()
    assert pub["id"] == others[0][1]["id"] and "email" not in pub and pub["skill_rating"] == 3.0


def test_create_match_from_existing_reservation(client, player, day):
    headers, _ = player
    res = book(client, headers, day, "16:00", 90, 1).get_json()
    m = client.post("/api/matches", headers=headers, json={
        "name": "Depuis résa", "reservation_id": res["id"], "skill_level": "all"})
    assert m.status_code == 201 and m.get_json()["spots_left"] == 3
    my_res = client.get("/api/reservations", headers=headers).get_json()[0]
    assert my_res["match_id"] == m.get_json()["id"]


def test_post_match_ratings_accumulate_and_notify(app, client, player, day):
    from datetime import datetime, timedelta
    from app.extensions import db
    from app.models import Match, MatchParticipant, Reservation

    headers, org = player
    h2, u2 = make_player(client, 2)
    h3, u3 = make_player(client, 3)

    # Match futur : impossible de noter avant la fin
    m_future = client.post("/api/matches", headers=headers, json={
        "name": "Futur", "court_id": 1, "date": day, "start_time": "15:00", "payment": TEST_CARD}).get_json()
    client.post(f"/api/matches/{m_future['id']}/join", headers=h2)
    client.post(f"/api/matches/{m_future['id']}/requests/{u2['id']}/accept", headers=headers)
    assert client.post(f"/api/matches/{m_future['id']}/rate", headers=headers, json={
        "ratee_id": u2["id"], "score": 5}).get_json()["error"] == "match_not_finished"

    # Match terminé en base pour tester l'évaluation
    with app.app_context():
        past_start = datetime.now() - timedelta(hours=3)
        past_res = Reservation(
            user_id=org["id"], court_id=2, start_at=past_start,
            end_at=past_start + timedelta(minutes=90), total_price=60, status="confirmed")
        db.session.add(past_res)
        db.session.flush()
        past_match = Match(
            organizer_id=org["id"], reservation_id=past_res.id,
            name="Match Passé", skill_level="all", max_players=4, status="full")
        for uid in (org["id"], u2["id"]):
            past_match.participants.append(MatchParticipant(user_id=uid, status="accepted"))
        db.session.add(past_match)
        db.session.commit()
        past_mid = past_match.id

    # Non-participant refusé
    assert client.post(f"/api/matches/{past_mid}/rate", headers=h3, json={
        "ratee_id": u2["id"], "score": 5}).status_code == 403
    # Auto-évaluation refusée
    assert client.post(f"/api/matches/{past_mid}/rate", headers=headers, json={
        "ratee_id": org["id"], "score": 5}).status_code == 422

    # Note 5/5 sur u2 -> (3.0*2 + 5) / 3 = 3.7
    r = client.post(f"/api/matches/{past_mid}/rate", headers=headers, json={
        "ratee_id": u2["id"], "score": 5, "impression": "great_partner", "comment": "Super match !"})
    assert r.status_code == 200 and u2["id"] in r.get_json()["rated_user_ids"]
    # Doublon refusé
    assert client.post(f"/api/matches/{past_mid}/rate", headers=headers, json={
        "ratee_id": u2["id"], "score": 4}).status_code == 409

    pub2 = client.get(f"/api/users/{u2['id']}", headers=headers).get_json()
    assert pub2["skill_rating"] == 3.7 and pub2["rating_count"] == 1
    assert pub2["recent_reviews"][0]["comment"] == "Super match !"
    u2_notifs = client.get("/api/notifications", headers=h2).get_json()
    assert any(n["kind"] == "rating_received" for n in u2_notifs["items"])


def test_cancelling_reservation_cancels_match(client, player, day):
    headers, _ = player
    m = client.post("/api/matches", headers=headers, json={
        "name": "M", "court_id": 1, "date": day, "start_time": "10:00", "payment": TEST_CARD}).get_json()
    rid = client.get("/api/reservations", headers=headers).get_json()[0]["id"]
    client.delete(f"/api/reservations/{rid}", headers=headers)
    assert client.get("/api/matches", headers=headers).get_json() == []
    other, _ = make_player(client, 2)
    assert client.post(f"/api/matches/{m['id']}/join", headers=other).get_json()["error"] == "match_cancelled"


def test_concurrent_accept_never_exceeds_capacity(app, day):
    c = app.test_client()
    headers, _ = make_player(c, 1)
    mid = c.post("/api/matches", headers=headers, json={
        "name": "M", "court_id": 3, "date": day, "start_time": "11:00", "payment": TEST_CARD}).get_json()["id"]
    players = [make_player(app.test_client(), n) for n in range(2, 9)]
    for h, _ in players:
        app.test_client().post(f"/api/matches/{mid}/join", headers=h)
    codes = []

    def worker(uid):
        codes.append(app.test_client().post(f"/api/matches/{mid}/requests/{uid}/accept", headers=headers).status_code)

    threads = [threading.Thread(target=worker, args=(u["id"],)) for _, u in players]
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert codes.count(200) == 3 and codes.count(409) == 4, codes


# ------------------------------------------------------------------ paiements en ligne, promos, avis & chat
def test_online_payment_promo_refund_and_admin(client, player, admin, day):
    headers, _ = player
    promo = client.post("/api/payments/validate-promo", headers=headers, json={"code": "PADEL10", "amount": 80})
    assert promo.status_code == 200 and promo.get_json()["final_amount"] == 72.0
    assert client.post("/api/payments/validate-promo", headers=headers, json={"code": "NOPE", "amount": 80}).status_code == 422

    # Carte invalide refusée avant de bloquer le créneau
    bad_card = book(client, headers, day, "17:00", 120, 1, payment={**TEST_CARD, "card_number": "1234567890123456"})
    assert bad_card.status_code == 422 and bad_card.get_json()["error"] == "invalid_card"

    # Réservation payée avec code promo PADEL10 : 80 -> 72 TND
    r = book(client, headers, day, "17:00", 120, 1, payment={**TEST_CARD, "promo_code": "PADEL10"})
    assert r.status_code == 201
    res_body = r.get_json()
    assert res_body["total_price"] == 72.0 and res_body["payment"]["status"] == "paid"
    assert res_body["payment"]["card_brand"] == "Visa" and res_body["payment"]["card_last4"] == "4242"

    # Espèces interdites sur /api/payments aussi
    assert client.post("/api/payments", headers=headers, json={"reservation_id": res_body["id"], "method": "on_site"}).status_code == 422

    listing = client.get("/api/admin/payments", headers=admin).get_json()
    assert listing["summary"]["total_paid"] == 72.0 and listing["items"][0]["user"]["email"] == "player1@test.tn"
    ref = client.post(f"/api/admin/payments/{res_body['payment']['id']}/refund", headers=admin)
    assert ref.status_code == 200 and ref.get_json()["status"] == "refunded"
    assert client.get("/api/payments", headers=headers).get_json()[0]["status"] == "refunded"


def test_cancel_reservation_refunds_paid_payment(client, player, day):
    headers, _ = player
    res = book(client, headers, day, "09:00", 60).get_json()
    assert res["payment"]["status"] == "paid"
    client.delete(f"/api/reservations/{res['id']}", headers=headers)
    assert client.get("/api/payments", headers=headers).get_json()[0]["status"] == "refunded"


def test_club_reviews_match_chat_and_leaderboard(client, player, day):
    headers, u1 = player
    h2, u2 = make_player(client, 2)

    # Avis club bloqué tant que le joueur n'a pas réservé dans ce club
    assert client.post("/api/clubs/1/reviews", headers=headers, json={"score": 5}).status_code == 403

    # Après réservation payée, avis accepté et note moyenne recalculée
    book(client, headers, day, "10:00", 60, court_id=1)
    rev = client.post("/api/clubs/1/reviews", headers=headers, json={"score": 5, "comment": "Top !"})
    assert rev.status_code == 201 and rev.get_json()["average_rating"] == 5.0 and rev.get_json()["reviews_count"] == 1
    assert client.post("/api/clubs/1/reviews", headers=headers, json={"score": 4}).status_code == 409

    # Chat de match réservé aux participants acceptés
    m = client.post("/api/matches", headers=headers, json={
        "name": "Match Chat", "court_id": 2, "date": day, "start_time": "14:00", "payment": TEST_CARD}).get_json()
    assert client.get(f"/api/matches/{m['id']}/comments", headers=h2).status_code == 403
    client.post(f"/api/matches/{m['id']}/join", headers=h2)
    client.post(f"/api/matches/{m['id']}/requests/{u2['id']}/accept", headers=headers)
    c1 = client.post(f"/api/matches/{m['id']}/comments", headers=headers, json={"content": "J'amène les balles !"})
    assert c1.status_code == 201 and len(client.get(f"/api/matches/{m['id']}/comments", headers=h2).get_json()) == 1
    assert any(n["kind"] == "match_chat" for n in client.get("/api/notifications", headers=h2).get_json()["items"])

    # Classement communauté
    lb = client.get("/api/users/leaderboard", headers=headers)
    assert lb.status_code == 200 and len(lb.get_json()) >= 2


# ------------------------------------------------------------------ profil
def test_profile(client, player):
    headers, _ = player
    r = client.put("/api/users/me", headers=headers, json={"city": "Tunis", "bio": "Hello", "skill_level": "advanced"})
    assert r.get_json()["city"] == "Tunis" and r.get_json()["skill_level"] == "advanced"
    me = client.get("/api/users/me", headers=headers).get_json()
    assert me["stats"] == {"upcoming_reservations": 0, "hours_played": 0.0, "matches_played": 0}
    assert client.put("/api/users/me", headers=headers, json={"city": ""}).get_json()["city"] is None
    make_player(client, 2)
    assert client.put("/api/users/me", headers=headers, json={"email": "player2@test.tn"}).status_code == 409
    assert client.put("/api/users/me", headers=headers, json={"skill_level": "god"}).status_code == 422


# ------------------------------------------------------------------ administration
def test_admin_users_and_permissions(client, player, admin):
    headers, user = player
    assert client.get("/api/admin/users", headers=headers).status_code == 403
    assert client.get("/api/admin/stats", headers=headers).status_code == 403
    users = client.get("/api/admin/users?role=player", headers=admin).get_json()
    assert users["total"] == 1 and users["items"][0]["reservations_count"] == 0

    created = client.post("/api/admin/users", headers=admin, json={"full_name": "Sami Ben Ali", "email": "sami@test.tn", "role": "admin"})
    body = created.get_json()
    assert created.status_code == 201 and body["role"] == "admin" and body["last_name"] == "Ben Ali" and body["temporary_password"]
    assert auth(client, "sami@test.tn", body["temporary_password"])

    assert client.patch(f"/api/admin/users/{user['id']}", headers=admin, json={"status": "suspended"}).get_json()["status"] == "suspended"
    assert client.patch(f"/api/admin/users/{user['id']}", headers=admin, json={"role": "admin"}).status_code == 403
    assert client.get("/api/clubs", headers=headers).status_code == 403  # jeton existant refusé
    assert client.post("/api/auth/login", json={"email": user["email"], "password": "Password123"}).status_code == 403
    me = client.get("/api/auth/me", headers=admin).get_json()
    assert client.patch(f"/api/admin/users/{me['id']}", headers=admin, json={"status": "suspended"}).status_code == 409


def test_admin_courts_clubs_reservations_stats(client, player, admin, day):
    headers, _ = player
    c = client.post("/api/admin/courts", headers=admin, json={
        "club_name": "Nouveau Club", "location": "Sousse", "price_per_hour": 25, "surface": "outdoor"})
    assert c.status_code == 201 and c.get_json()["name"] == "Court 01" and c.get_json()["price_per_hour"] == 25.0
    cid = c.get_json()["id"]
    assert client.post("/api/admin/courts", headers=headers, json={}).status_code == 403
    assert client.put(f"/api/admin/courts/{cid}", headers=admin, json={"status": "maintenance"}).get_json()["status"] == "maintenance"
    assert book(client, headers, day, "10:00", 60, cid).get_json()["error"] == "court_unavailable"
    assert all(x["id"] != cid for x in client.get("/api/courts", headers=headers).get_json())

    club = client.post("/api/admin/clubs", headers=admin, json={"name": "Club Z", "location": "Tunis", "price_per_hour": 50, "amenities": ["Parking", "Café"]})
    assert club.status_code == 201 and club.get_json()["amenities"] == ["Parking", "Café"]
    assert client.post("/api/admin/clubs", headers=admin, json={"name": "Club Z", "location": "Tunis", "price_per_hour": 50}).status_code == 409

    rid = book(client, headers, day, "10:00", 60).get_json()["id"]
    lst = client.get("/api/admin/reservations", headers=admin).get_json()
    assert lst["total"] == 1 and lst["items"][0]["user"]["email"] == "player1@test.tn"
    assert client.delete(f"/api/admin/reservations/{rid}", headers=admin).get_json()["status"] == "cancelled"

    stats = client.get("/api/admin/stats?days=30", headers=admin).get_json()
    assert len(stats["activity"]) == 30 and stats["users"]["total"] == 2 and stats["courts"]["total"] == 12
    assert client.get("/api/admin/stats?days=5", headers=admin).status_code == 422


def test_unknown_route_returns_json(client):
    r = client.get("/api/nope")
    assert r.status_code == 404 and r.get_json()["error"] == "not_found"
    assert client.get("/api/health").get_json() == {"status": "ok"}


def test_logout_refresh_and_password_change(client, player):
    headers, user = player
    login_res = client.post("/api/auth/login", json={"email": user["email"], "password": "Password123"}).get_json()
    assert login_res["refresh_token"]
    ref = client.post("/api/auth/refresh", headers={"Authorization": "Bearer " + login_res["refresh_token"]})
    assert ref.status_code == 200 and ref.get_json()["access_token"]

    assert client.put("/api/users/me/password", headers=headers, json={
        "current_password": "WrongPassword", "new_password": "NewPassword123"
    }).status_code == 401
    assert client.put("/api/users/me/password", headers=headers, json={
        "current_password": "Password123", "new_password": "NewPassword123"
    }).status_code == 200
    assert client.post("/api/auth/login", json={"email": user["email"], "password": "NewPassword123"}).status_code == 200

    assert client.post("/api/auth/logout", headers=headers).status_code == 200
    assert client.get("/api/auth/me", headers=headers).status_code == 401


def test_notifications_reservation_detail_refund_and_exports(client, player, admin, day):
    headers, _ = player
    res = book(client, headers, day, "14:00", 60).get_json()
    assert client.get(f"/api/reservations/{res['id']}", headers=headers).get_json()["id"] == res["id"]

    notifs = client.get("/api/notifications", headers=headers).get_json()
    assert notifs["unread_count"] >= 1
    nid = notifs["items"][0]["id"]
    assert client.patch(f"/api/notifications/{nid}/read", headers=headers).get_json()["is_read"] is True
    assert client.post("/api/notifications/read-all", headers=headers).status_code == 200
    assert client.get("/api/notifications", headers=headers).get_json()["unread_count"] == 0

    pay = res["payment"]
    assert pay["status"] == "paid" and pay["method"] == "online"
    assert client.get(f"/api/payments/{pay['id']}", headers=headers).get_json()["id"] == pay["id"]
    assert client.post(f"/api/admin/payments/{pay['id']}/refund", headers=admin).get_json()["status"] == "refunded"

    res_csv = client.get("/api/admin/reservations/export", headers=admin)
    assert res_csv.status_code == 200 and "text/csv" in res_csv.content_type and f"PB-{res['id']}" in res_csv.get_data(as_text=True)
    pay_csv = client.get("/api/admin/payments/export", headers=admin)
    assert pay_csv.status_code == 200 and "text/csv" in pay_csv.content_type and f"TX-{pay['id']}" in pay_csv.get_data(as_text=True)


def test_club_filters_and_sorting(client, player, admin):
    headers, _ = player
    c2 = client.post("/api/admin/courts", headers=admin, json={
        "club_name": "Club Outdoor Sud",
        "location": "Sousse",
        "price_per_hour": 30,
        "surface": "outdoor",
        "court_name": "Terrain Soleil",
    })
    assert c2.status_code == 201

    indoor = client.get("/api/clubs?surface=indoor", headers=headers).get_json()
    assert indoor and all(any(k["surface"] == "indoor" for k in c["courts"]) for c in indoor)
    outdoor = client.get("/api/clubs?surface=outdoor&location=sousse", headers=headers).get_json()
    assert len(outdoor) == 1 and outdoor[0]["name"] == "Club Outdoor Sud"

    asc = client.get("/api/clubs?sort=price", headers=headers).get_json()
    desc = client.get("/api/clubs?sort=price_desc", headers=headers).get_json()
    assert float(asc[0]["price_from"]) <= float(asc[-1]["price_from"])
    assert float(desc[0]["price_from"]) >= float(desc[-1]["price_from"])
