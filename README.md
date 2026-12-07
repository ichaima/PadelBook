<div align="center">

# 🎾 PadelBook

**Réservation de terrains de padel, matchmaking entre joueurs et infrastructure cloud AWS haute disponibilité**

*Application full-stack · API REST sécurisée · Terraform (IaC) · Tests de panne et de charge*

![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![Flask](https://img.shields.io/badge/Flask-3-000000?logo=flask&logoColor=white)
![MySQL](https://img.shields.io/badge/MySQL-8-4479A1?logo=mysql&logoColor=white)
![JavaScript](https://img.shields.io/badge/Frontend-Vanilla%20JS-F7DF1E?logo=javascript&logoColor=black)
![Terraform](https://img.shields.io/badge/Terraform-IaC-7B42BC?logo=terraform&logoColor=white)
![AWS](https://img.shields.io/badge/AWS-ALB%20·%20ASG%20·%20RDS%20Multi--AZ-FF9900?logo=amazonaws&logoColor=white)
![Tests](https://img.shields.io/badge/pytest-23%20passed-2ea44f)

<img src="docs/screenshots/home.png" alt="Page d'accueil PadelBook" width="860"/>

[Aperçu](#-aperçu) · [Fonctionnalités](#-fonctionnalités) · [Architecture](#-architecture) · [Démarrage local](#-démarrage-en-local) · [Déploiement AWS](#-déploiement-sur-aws-academy-learner-lab) · [Documentation](#-documentation)

</div>

---

## 📖 À propos

**PadelBook** est une plateforme web permettant de **réserver un terrain de padel**, de **trouver des partenaires de jeu** et de **suivre sa progression**, déployée sur une **infrastructure AWS 3-tiers résiliente** entièrement décrite en code.

Le projet couvre l'ensemble de la chaîne : conception et développement de l'application, puis déploiement, supervision, tests de panne et exploitation sur **AWS Academy Learner Lab**. Il a été réalisé dans le cadre du projet **ING-4-CIM** (TEK-UP University).

### Ce qui le distingue

| | |
|---|---|
| 🔒 **Intégrité des réservations** | Aucune double réservation, même avec 50 requêtes simultanées : verrouillage transactionnel `SELECT … FOR UPDATE`, vérifié par un test de charge (1 × `201`, 49 × `409`) |
| 🤝 **Matchmaking avec validation** | L'organisateur consulte le profil public et le rating d'un joueur avant d'accepter sa demande ; évaluation croisée après le match |
| ☁️ **Cloud résilient** | ALB, Auto Scaling Groups, NAT en ASG, RDS Multi-AZ chiffré, bastion avec SSH Agent Forwarding, alarmes CloudWatch |
| 🧪 **Testé et démontré** | 23 tests automatisés côté API, scripts de bascule (failover), de montée en charge et de restauration de snapshot |

---

## 🖼️ Aperçu

> Captures réalisées avec les données de démonstration générées par `flask seed`.

<table>
  <tr>
    <td align="center" width="50%"><img src="docs/screenshots/booking.png" alt="Réservation d'un terrain"/><br/><sub><b>Réservation</b> : créneaux en temps réel, paiement en ligne, avis vérifiés</sub></td>
    <td align="center" width="50%"><img src="docs/screenshots/matchmaking.png" alt="Matchmaking"/><br/><sub><b>Matchmaking</b> : demandes en attente, profil et rating, accepter / refuser</sub></td>
  </tr>
  <tr>
    <td align="center"><img src="docs/screenshots/leaderboard.png" alt="Classement"/><br/><sub><b>Classement</b> de la communauté</sub></td>
    <td align="center"><img src="docs/screenshots/player-dashboard.png" alt="Tableau de bord joueur"/><br/><sub><b>Espace joueur</b></sub></td>
  </tr>
  <tr>
    <td align="center" colspan="2"><img src="docs/screenshots/admin-dashboard.png" alt="Tableau de bord administrateur" width="560"/><br/><sub><b>Espace administrateur</b> : KPI, activité des réservations, répartition des paiements</sub></td>
  </tr>
</table>

---

## ✨ Fonctionnalités

### 🎾 Espace joueur
- **Réservation de terrains** : durées de 60 / 90 / 120 min, créneaux au pas de 30 min, dans les horaires du club (fuseau `Africa/Tunis`)
- **Paiement 100 % en ligne** : aucune réservation sans paiement par carte validé côté serveur (algorithme de Luhn, date d'expiration, CVC). Codes promo `PADEL10`, `PADEL20` et `BIENVENUE`, reçu numérique, **remboursement automatique** en cas d'annulation avant le créneau
- **Matchmaking** : conversion d'une réservation confirmée en match ouvert (4 joueurs), demande de participation, notifications `match_request` / `match_accepted` / `match_rejected`
- **Évaluation après match** : note de 1 à 5 ★, tag d'impression et commentaire ; la note globale suit une **moyenne bayésienne** `((3.0 × 2) + Σ scores) / (2 + N)` qui évite les variations extrêmes dès le premier match
- **Vie de la communauté** : classement des joueurs, avis de clubs vérifiés (réservés aux clients ayant réservé), chat privé par match, notifications

### 🛠️ Espace administrateur
- Tableau de bord **KPI** et graphiques (activité des réservations, revenus, statut des paiements)
- Gestion des **clubs, terrains et créneaux**
- Suivi des **réservations** et des **paiements** (encaissement, remboursement, exports)
- Gestion des **comptes** : aucune bascule de rôle Admin / Joueur en un clic, verrouillée par une réponse `403` côté API

### 🔐 Sécurité applicative
- Authentification **JWT** (access + refresh), déconnexion avec liste de révocation des tokens
- Inscription publique limitée au rôle `player` ; les administrateurs n'ont pas les droits joueur
- Validation systématique des entrées, erreurs normalisées, profil public sans fuite d'e-mail ni de téléphone

---

## 🏗️ Architecture

### Infrastructure AWS (Terraform)

```mermaid
flowchart TB
    U([Internet]) --> ALB
    subgraph AWS["AWS · VPC 10.0.0.0/16 · 2 zones de disponibilité"]
        subgraph PUB["Sous-réseaux publics"]
            ALB["ALB public :80<br/>health check /health"]
            BAS["Bastion t3.micro<br/>SSH restreint /32 + Agent Forwarding"]
            NAT["ASG NAT<br/>1 à 2 × t3.micro"]
        end
        subgraph APP["Sous-réseaux privés · Application"]
            ASG["ASG Application · 2 à 3 × t3.micro<br/>Nginx → Gunicorn + Flask"]
        end
        subgraph DATA["Sous-réseaux privés · Données"]
            RDS[("RDS MySQL 8.0<br/>Multi-AZ · chiffré")]
        end
        S3[("S3<br/>archives de release")]
        CW["CloudWatch<br/>dashboard · 5 alarmes · journaux"]
    end
    ALB --> ASG
    ASG --> RDS
    ASG -. "sortie Internet" .-> NAT
    ASG -. "VPC Endpoint" .-> S3
    BAS -. "SSH" .-> ASG
    BAS -. "SSH" .-> NAT
    ASG -.-> CW
```

- **SSH sans copie de clé** : seul le bastion accepte le SSH (IP `/32` détectée automatiquement) ; la clé `.pem` n'est jamais copiée sur un serveur grâce à `ssh -A`.
- **NAT en Auto Scaling Group** : la route `0.0.0.0/0` est reprise dynamiquement par une nouvelle instance en cas de panne. Le trafic S3 passe par un **VPC Endpoint** (0 $/h).
- **Déploiement sans coupure** : mise à jour en *rolling* derrière l'ALB (`scripts/deploy.sh`) ; l'API applique les migrations Alembic sous verrou MySQL `GET_LOCK` pour éviter les exécutions concurrentes.
- **Supervision** : tableau de bord `padelbook`, **5 alarmes** (`cibles-non-saines`, `cpu-eleve`, `nat-cpu-eleve`, `base-espace-faible`, `budget-estime`), journaux centralisés `/padelbook/nginx`, `/padelbook/api` et `/padelbook/system`.
- **Automatisation Boto3** : [`padelbook_ops.py`](PadelBook-Infra-main/scripts/padelbook_ops.py) (`audit` de conformité sécurité et tags, `cost-report`, `cleanup-idle`), intégré à `verifier.sh`.

### Application

```mermaid
flowchart LR
    FE["Frontend<br/>HTML · CSS · JS natif"] -- "REST + JWT" --> R["routes/<br/>auth · validation"]
    R --> S["services/<br/>logique métier"]
    S --> M["models.py<br/>SQLAlchemy"]
    M --> DB[("MySQL 8<br/>ou SQLite en local")]
```

Le backend suit une séparation en trois couches : les **routes** valident et authentifient, les **services** portent les règles métier (réservation, paiement, matchmaking, statistiques), les **modèles** décrivent la persistance. Les migrations sont gérées par **Alembic** ; des schémas SQL de référence sont fournis pour MySQL, SQLite et Oracle (`sql/`).

### Anti-double-réservation

```mermaid
sequenceDiagram
    participant A as Joueur A
    participant B as Joueur B
    participant API as API Flask
    participant DB as MySQL
    A->>API: POST /reservations (terrain 2, 18:30)
    B->>API: POST /reservations (terrain 2, 18:30)
    API->>DB: BEGIN, SELECT terrain FOR UPDATE (A)
    Note over DB: le terrain est verrouillé
    API->>DB: SELECT terrain FOR UPDATE (B), mise en attente
    API->>DB: contrôle des chevauchements, INSERT, COMMIT (A)
    API-->>A: 201 Réservation créée
    DB-->>API: verrou libéré, requête B reprend
    API-->>B: 409 Créneau déjà réservé
```

Le niveau d'isolation `READ COMMITTED` est configuré sur le moteur MySQL ; en SQLite (développement), `BEGIN IMMEDIATE` joue le même rôle.

### Cycle de vie d'un match

```mermaid
flowchart LR
    A["Un joueur demande à rejoindre"] --> B["Notification match_request à l'organisateur"]
    B --> C{"Profil public<br/>et rating consultés"}
    C -- "Accepte" --> D["match_accepted<br/>place confirmée"]
    C -- "Refuse" --> E["match_rejected"]
    D --> F["Match terminé"]
    F --> G["Évaluations croisées 1 à 5 ★"]
    G --> H["Mise à jour de la note<br/>bayésienne"]
```

### Modèle de données

```mermaid
erDiagram
    ROLES ||--o{ USERS : "attribue"
    USERS ||--o{ RESERVATIONS : "réserve"
    CLUBS ||--o{ COURTS : "possède"
    COURTS ||--o{ RESERVATIONS : "est réservé"
    RESERVATIONS ||--o{ PAYMENTS : "est payée par"
    RESERVATIONS ||--o{ MATCHES : "ouvre"
    USERS ||--o{ MATCHES : "organise"
    MATCHES ||--o{ MATCH_PARTICIPANTS : "réunit"
    USERS ||--o{ MATCH_PARTICIPANTS : "participe"
    MATCHES ||--o{ MATCH_RATINGS : "donne lieu à"
    MATCHES ||--o{ MATCH_COMMENTS : "contient"
    CLUBS ||--o{ CLUB_REVIEWS : "reçoit"
    USERS ||--o{ CLUB_REVIEWS : "rédige"
    USERS ||--o{ NOTIFICATIONS : "reçoit"
    USERS ||--o{ TOKEN_BLOCKLIST : "révoque"
```

---

## 🛠️ Stack technique

| Couche | Technologies |
|---|---|
| **Backend** | Python 3.12, Flask 3, Flask-SQLAlchemy 3 (SQLAlchemy 2), Flask-Migrate (Alembic), Flask-JWT-Extended, Flask-CORS, PyMySQL, Gunicorn |
| **Base de données** | MySQL 8 (RDS Multi-AZ chiffré en production), SQLite (développement et tests) |
| **Frontend** | HTML5, CSS3 (système de design à variables), JavaScript natif, icônes SVG, sans framework |
| **Infrastructure** | Terraform (modules `reseau`, `donnees`, `stockage`, `supervision`), AWS : VPC, ALB, Auto Scaling, EC2, RDS, S3, CloudWatch |
| **Exploitation** | Scripts Bash, Python / Boto3, Nginx |
| **Qualité** | Pytest (23 tests), tests de charge, de panne et de montée en charge scriptés |

---

## 🔌 API REST

56 routes sous le préfixe `/api`, authentifiées par `Authorization: Bearer <token>`. Le tableau complet figure dans le [README du backend](PadelBook-Backend/backend/README.md).

| Domaine | Routes principales |
|---|---|
| **Authentification** | `POST /auth/register` · `/auth/login` · `/auth/refresh` · `/auth/logout` · `/auth/change-password` · `GET /auth/me` |
| **Utilisateurs** | `GET` `PUT /users/me` · `PUT /users/me/password` · `GET /users/leaderboard` · `GET /users/:id` (profil public) |
| **Clubs et terrains** | `GET /clubs` · `/clubs/:id` · `/courts` · `/courts/:id/availability` · `POST /clubs/:id/reviews` |
| **Réservations** | `GET` `POST` `DELETE /reservations` |
| **Matchs** | `GET` `POST /matches` · `GET /matches/mine` · `POST` `DELETE /matches/:id/join` · `POST /matches/:id/requests/:uid/accept` · `/reject` · `POST /matches/:id/rate` · `GET` `POST /matches/:id/comments` |
| **Paiements** | `POST /payments` · `POST /payments/validate-promo` · `GET /payments` |
| **Notifications** | `GET /notifications` · `PATCH /notifications/:id/read` · `POST /notifications/read-all` |
| **Administration** | `GET /admin/stats` · `/admin/users` · `/admin/clubs` · `/admin/courts` · `/admin/reservations` · `/admin/payments` (`mark-paid`, `refund`, exports CSV) |
| **Supervision** | `GET /health` |

---

## 🚀 Démarrage en local

### Prérequis
- Python 3.12 ou supérieur
- Aucune base à installer : le mode local utilise **SQLite**. MySQL est optionnel (voir plus bas).

### 1. Backend (`http://127.0.0.1:5000`)

**Git Bash / Linux / macOS**
```bash
cd PadelBook-Backend/backend
python -m venv .venv
source .venv/bin/activate            # Git Bash sous Windows : source .venv/Scripts/activate
pip install -r requirements.txt

mkdir -p instance
export DATABASE_URL="sqlite:///$PWD/instance/padelbook_local.db"
python -m flask --app run.py db upgrade     # migrations
python -m flask --app run.py seed           # rôles, comptes de démo, clubs, matchs
python run.py                               # http://127.0.0.1:5000/api/health
```

**PowerShell**
```powershell
cd PadelBook-Backend\backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt

New-Item -ItemType Directory -Force instance | Out-Null
$env:DATABASE_URL = "sqlite:///" + ((Get-Location).Path -replace '\\','/') + "/instance/padelbook_local.db"
.\.venv\Scripts\python.exe -m flask --app run.py db upgrade
.\.venv\Scripts\python.exe -m flask --app run.py seed
.\.venv\Scripts\python.exe run.py
```

### 2. Frontend (`http://127.0.0.1:5500`)

Dans un second terminal :
```bash
cd PadelBook-Frontend
python -m http.server 5500
```

### 3. Comptes de démonstration

| Rôle | E-mail | Mot de passe |
|---|---|---|
| Joueur | `joueur@padelbook.tn` | `Joueur1234` |
| Administrateur | `admin@padelbook.tn` | `ChangeMe123!` |

> ⚠️ Comptes réservés au développement local. Le mot de passe administrateur se change via la variable `SEED_ADMIN_PASSWORD` avant d'exécuter `seed`. Hors développement, définissez aussi `SECRET_KEY` et `JWT_SECRET_KEY`.

### 4. Tests automatisés

```bash
cd PadelBook-Backend/backend
python -m pytest -v        # 23 tests
```

### Utiliser MySQL (optionnel)

Créer la base, copier `.env.example` en `.env`, renseigner `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `SECRET_KEY` et `JWT_SECRET_KEY`, puis relancer `db upgrade` et `seed` sans définir `DATABASE_URL` :

```sql
CREATE DATABASE IF NOT EXISTS padelbook CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
```

---

## ☁️ Déploiement sur AWS Academy Learner Lab

### Prérequis
Git Bash, Terraform 1.11 ou supérieur, AWS CLI, credentials Learner Lab copiés dans `~/.aws/credentials` et clé `labsuser.pem` dans `~/.ssh/` :

```bash
chmod 600 ~/.ssh/labsuser.pem
cd PadelBook-Infra-main
```

### Scénarios

| # | Objectif | Commande |
|:-:|---|---|
| 1 | Déployer l'infrastructure et l'application, puis vérifier la santé ALB / API | `bash scripts/apply.sh --wait` |
| 2 | Accéder aux serveurs via le bastion (SSH Agent Forwarding) | `bash scripts/ssh-bastion.sh info` puis `bash scripts/ssh-bastion.sh` |
| 3 | Tester les bascules : NAT, RDS Multi-AZ, application | `bash scripts/test-standby.sh nat` · `rds` · `app` |
| 4 | Provoquer une montée en charge HTTP et l'Auto Scaling (2 → 3 instances) | `bash scripts/test-autoscaling.sh 90 480` |
| 5 | Vérifier la concurrence stricte : 50 réservations simultanées → 1 × `201`, 49 × `409` | `bash scripts/charge-reservations.sh` |
| 6 | Sauvegarder et restaurer un snapshot RDS | `bash scripts/restaurer.sh --create-now` |
| 7 | Auditer la conformité et estimer les coûts (Boto3) | `pip install -r scripts/requirements.txt` puis `python scripts/padelbook_ops.py audit` · `cost-report` |
| 8 | Mettre à jour l'application sans coupure (*rolling*) | `bash scripts/deploy.sh` |
| 9 | **Fin de séance** : snapshot RDS puis destruction complète (0 $/h) | `bash scripts/destroy.sh` puis `bash scripts/budget-status.sh` |

> 💸 Pensez à lancer l'étape 9 à la fin de chaque séance : le Learner Lab dispose d'un budget limité.

---

## 📚 Documentation

| Document | Contenu |
|---|---|
| [`fiche-l1.md`](PadelBook-Infra-main/docs/fiche-l1.md) | Fiche de cadrage et exigences |
| [`dossier-architecture.md`](PadelBook-Infra-main/docs/dossier-architecture.md) | Dossier d'architecture (partie déploiement) |
| [`securite.md`](PadelBook-Infra-main/docs/securite.md) | Sécurité et durcissement de l'infrastructure |
| [`rapport-couts.md`](PadelBook-Infra-main/docs/rapport-couts.md) · [`journal-couts.md`](PadelBook-Infra-main/docs/journal-couts.md) | Coûts et optimisation |
| [`runbook-depannage.md`](PadelBook-Infra-main/docs/runbook-depannage.md) | Runbook de dépannage rapide |
| [`resultats-l7.md`](PadelBook-Infra-main/docs/resultats-l7.md) | Résultats des épreuves d'exploitation |
| [`journal-pannes.md`](PadelBook-Infra-main/docs/journal-pannes.md) · [`rapport-incident.md`](PadelBook-Infra-main/docs/rapport-incident.md) | Tests de panne et analyse d'incident |
| [`journal-destructions.md`](PadelBook-Infra-main/docs/journal-destructions.md) · [`compte-aws.md`](PadelBook-Infra-main/docs/compte-aws.md) | Suivi des constructions / destructions et compte AWS |
| [`rapport/`](rapport) | Rapport de projet complet en **LaTeX** (`main.tex` et 13 chapitres), compilable sur Overleaf |
| [`PadelBook-Backend/backend/README.md`](PadelBook-Backend/backend/README.md) | Documentation détaillée de l'API |

---

## 📁 Structure du dépôt

```text
PadelBook/
├── PadelBook-Backend/backend/        # API REST Flask
│   ├── app/
│   │   ├── routes/                   #   auth, clubs, courts, reservations, matches, payments, admin…
│   │   ├── services/                 #   logique métier
│   │   ├── models.py · validators.py · errors.py · cli.py
│   ├── migrations/                   #   migrations Alembic
│   ├── sql/                          #   schémas MySQL, SQLite, Oracle
│   ├── tests/                        #   23 tests Pytest
│   ├── config.py · run.py · requirements.txt · .env.example
├── PadelBook-Frontend/               # Interface joueur et administrateur
│   ├── index.html
│   ├── pages/ (+ admin/)             #   14 pages
│   ├── css/ · js/ · assets/
├── PadelBook-Infra-main/             # Infrastructure et exploitation
│   ├── infra/                        #   Terraform : modules reseau, donnees, stockage, supervision
│   ├── scripts/                      #   déploiement, tests de panne et de charge, audit Boto3
│   └── docs/                         #   dossiers d'architecture, sécurité, coûts, runbook
├── rapport/                          # Rapport LaTeX
└── docs/screenshots/                 # Captures de l'application
```

---

## ⚠️ Limites actuelles

- **Le paiement est simulé** : la carte est validée côté serveur (Luhn, expiration, CVC) et seuls la marque et les **4 derniers chiffres** sont conservés, mais aucun prestataire de paiement réel n'est connecté. N'utilisez jamais de vraie carte bancaire.
- Le trafic public passe en **HTTP** (port 80) derrière l'ALB : pas encore de HTTPS ni de nom de domaine.
- Les tests automatisés couvrent l'API ; le frontend n'a pas de tests automatisés.
- Les environnements AWS Academy imposent une session limitée : l'infrastructure est conçue pour être détruite et reconstruite à chaque séance.

## 🗺️ Perspectives

- [ ] Intégrer un prestataire de paiement réel
- [ ] HTTPS via ACM et nom de domaine (Route 53)
- [ ] Intégration continue (GitHub Actions) : `pytest`, `terraform validate`, analyse de sécurité
- [ ] Tests de bout en bout du frontend
- [ ] Notifications par e-mail et chat en temps réel (WebSocket)
- [ ] Photos de clubs et internationalisation (FR / EN / AR)

---


🔗 [GitHub : @ichaima](https://github.com/ichaima) · [LinkedIn](www.linkedin.com/in/chaimabaraket)

---

<div align="center">

⭐ Si ce projet vous plaît, n'hésitez pas à lui laisser une étoile !

</div>
