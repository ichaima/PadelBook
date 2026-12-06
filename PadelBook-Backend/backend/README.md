# PadelBook — Backend (Flask / SQLAlchemy / MySQL 8.4 LTS)

API REST pour le frontend `PadelBook-Frontend`. Base de données cible : **MySQL 8.4 LTS** (via PyMySQL + Flask-Migrate / Alembic), compatible développement local et AWS RDS.

## Prérequis

- Python 3.12+
- MySQL 8.4 LTS (ou MySQL 8.0+) avec une base `padelbook` créée :

```sql
CREATE DATABASE IF NOT EXISTS padelbook CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
```

## Installation et démarrage (PowerShell)

```powershell
cd PadelBook-Backend\backend
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt

Copy-Item .env.example .env
# Renseigner DB_HOST, DB_PORT, DB_NAME, DB_USER, DB_PASSWORD, SECRET_KEY, JWT_SECRET_KEY dans .env

$env:FLASK_APP = "run.py"
flask db upgrade      # exécute les migrations Alembic sur MySQL
flask seed            # crée les rôles, admin, joueur démo et 4 clubs (idempotent)
python run.py         # http://127.0.0.1:5000/api/health
```

Tests automatisés (SQLite en mémoire/fichier temporaire) :

```powershell
.\venv\Scripts\python.exe -m pytest tests -v
```

Comptes créés par `flask seed` :
- Admin : `admin@padelbook.tn` / `ChangeMe123!` (ou `SEED_ADMIN_PASSWORD`)
- Joueur : `joueur@padelbook.tn` / `Joueur1234`

## Règles métier

- Inscription publique = rôle `player` uniquement. Les admins n'ont pas les droits joueur (réserver, matchs, paiements).
- Réservation créée directement `confirmed` ; durées `60 / 90 / 120` min ; pas de 30 min ; dans les horaires du club (`00:00` = minuit) ; pas dans le passé ; verrouillage transactionnel (`SELECT ... FOR UPDATE` sur MySQL, `BEGIN IMMEDIATE` sur SQLite) empêchant tout double booking.
- Heures métier = heure locale du club (`Africa/Tunis`), stockées sans fuseau.
- Match = réservation de 90 min de l'organisateur + 4 places ; inscription directe ; capacité verrouillée.
- Paiement : `on_site` (`pending` → admin `mark-paid` → `paid`, ou `refund`). Le paiement `online` retourne `501` tant que `PAYMENT_PROVIDER` et `PAYMENT_PROVIDER_SECRET` ne sont pas configurés.
- Annuler une réservation annule son paiement `pending`, le match associé et crée une notification.

## Endpoints (`/api`, JWT `Authorization: Bearer ...`)

| Méthode | Route | Rôle |
|---|---|---|
| GET | `/health` | public |
| POST | `/auth/register`, `/auth/login` | public |
| POST | `/auth/refresh` | refresh token |
| POST | `/auth/logout`, `/auth/change-password` | connecté |
| GET | `/auth/me`, `/users/me` ; PUT `/users/me`, `/users/me/password` | connecté |
| GET / PATCH / POST | `/notifications`, `/notifications/:id/read`, `/notifications/read-all` | connecté |
| GET | `/clubs`, `/clubs/:id`, `/courts`, `/courts/:id`, `/courts/:id/availability` | connecté |
| GET / POST / DELETE | `/reservations`, `/reservations/:id` | player |
| GET / POST / DELETE | `/matches`, `/matches/mine`, `/matches/:id/join` | player |
| GET / POST | `/payments`, `/payments/:id` | player |
| GET | `/admin/stats?days=7\|30` | admin |
| GET / POST / PATCH | `/admin/users`, `/admin/users/:id` | admin |
| GET / POST / PUT | `/admin/clubs(/:id)`, `/admin/courts(/:id)` | admin |
| GET / DELETE | `/admin/reservations(/:id)`, `/admin/reservations/export` | admin |
| GET / POST | `/admin/payments`, `/admin/payments/:id/mark-paid`, `/admin/payments/:id/refund`, `/admin/payments/export` | admin |
