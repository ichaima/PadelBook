"""API PadelBook (Flask) : 5 routes, comme dans le cahier des charges.

GET    /slots?date=AAAA-MM-JJ   liste des creneaux libres et reserves
POST   /bookings                cree une reservation (201, 409 si deja prise, 400 si invalide)
DELETE /bookings/<id>           annule une reservation (204, 404 si inconnue)
GET    /health                  le processus repond (ne touche PAS la base)
GET    /health/db               la base repond (200) ou non (503)

La regle "un terrain ne peut pas etre reserve deux fois au meme creneau"
est garantie par la contrainte UNIQUE de la base, pas par ce code.
"""
import datetime
import os

import pymysql
from flask import Flask, jsonify, request

app = Flask(__name__)

# Creneaux de 90 minutes, de 8h00 a 23h00 (le dernier commence a 21h30).
CRENEAUX = ["08:00", "09:30", "11:00", "12:30", "14:00",
            "15:30", "17:00", "18:30", "20:00", "21:30"]


def get_conn():
    """Ouvre une connexion a la base. Les identifiants viennent de l'environnement
    (fichier /etc/padelbook/db.env charge par systemd), jamais du code."""
    return pymysql.connect(
        host=os.environ["DB_HOST"],
        user=os.environ["DB_USER"],
        password=os.environ["DB_PASSWORD"],
        database=os.environ["DB_NAME"],
        connect_timeout=3,
        autocommit=True,
        cursorclass=pymysql.cursors.DictCursor,
    )


def parse_date(texte):
    """Retourne la date (AAAA-MM-JJ) ou None si le format est invalide."""
    try:
        return datetime.datetime.strptime(texte or "", "%Y-%m-%d").date()
    except ValueError:
        return None


def hhmm(valeur):
    """Convertit une heure MySQL (timedelta ou texte) en 'HH:MM'."""
    if isinstance(valeur, datetime.timedelta):
        minutes = int(valeur.total_seconds() // 60)
        return "%02d:%02d" % (minutes // 60, minutes % 60)
    return str(valeur)[:5]


@app.get("/health")
def health():
    return "ok", 200, {"Content-Type": "text/plain"}


@app.get("/health/db")
def health_db():
    try:
        conn = get_conn()
        try:
            with conn.cursor() as cur:
                cur.execute("SELECT 1")
                cur.fetchone()
        finally:
            conn.close()
        return jsonify(status="ok"), 200
    except Exception:
        return jsonify(status="base injoignable"), 503


@app.get("/slots")
def slots():
    jour = parse_date(request.args.get("date"))
    if jour is None:
        return jsonify(erreur="date invalide, format attendu AAAA-MM-JJ"), 400
    conn = get_conn()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT id, nom FROM courts WHERE actif = 1 ORDER BY id")
            terrains = cur.fetchall()
            cur.execute(
                "SELECT id, court_id, heure_debut, nom_joueur "
                "FROM bookings WHERE date_reservation = %s", (jour,))
            reservations = cur.fetchall()
    finally:
        conn.close()
    prises = {(r["court_id"], hhmm(r["heure_debut"])): r for r in reservations}
    liste = []
    for t in terrains:
        for h in CRENEAUX:
            r = prises.get((t["id"], h))
            liste.append({
                "court_id": t["id"], "terrain": t["nom"], "heure_debut": h,
                "libre": r is None,
                "booking_id": r["id"] if r else None,
                "nom_joueur": r["nom_joueur"] if r else None,
            })
    return jsonify(date=jour.isoformat(), slots=liste), 200


@app.post("/bookings")
def creer_reservation():
    d = request.get_json(silent=True) or {}
    jour = parse_date(d.get("date"))
    court_id = d.get("court_id")
    heure = d.get("heure_debut")
    nom = (d.get("nom_joueur") or "").strip() if isinstance(d.get("nom_joueur"), str) else ""
    if (jour is None or not isinstance(court_id, int) or isinstance(court_id, bool)
            or heure not in CRENEAUX or not nom or len(nom) > 100):
        return jsonify(erreur="requete invalide"), 400
    conn = get_conn()
    try:
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO bookings (court_id, date_reservation, heure_debut, nom_joueur) "
                "VALUES (%s, %s, %s, %s)", (court_id, jour, heure + ":00", nom))
            nouvel_id = cur.lastrowid
    except pymysql.err.IntegrityError as e:
        code = e.args[0] if e.args else 0
        if code == 1062:   # contrainte UNIQUE : creneau deja reserve
            return jsonify(erreur="creneau deja reserve"), 409
        return jsonify(erreur="requete invalide"), 400   # terrain inconnu
    finally:
        conn.close()
    return jsonify(id=nouvel_id, court_id=court_id, date=jour.isoformat(),
                   heure_debut=heure, nom_joueur=nom), 201


@app.delete("/bookings/<int:booking_id>")
def annuler_reservation(booking_id):
    conn = get_conn()
    try:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM bookings WHERE id = %s", (booking_id,))
            supprimees = cur.rowcount
    finally:
        conn.close()
    if supprimees == 0:
        return jsonify(erreur="reservation inconnue"), 404
    return "", 204
