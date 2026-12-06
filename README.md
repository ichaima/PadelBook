# PadelBook — Plateforme de Réservation Padel, Matchmaking & Infrastructure Cloud AWS

Application web full-stack complète et infrastructure **Cloud 3-tiers Haute Disponibilité** déployée sur **AWS Academy Learner Lab** via **Terraform (IaC)** et scripts d'automatisation Bash/Python.

---

## Architecture du Dépôt

```text
PadelBook/
├── PadelBook-Backend/
│   └── backend/            # API REST Flask, SQLAlchemy, Alembic, MySQL 8 / SQLite, Pytest (23 tests)
├── PadelBook-Frontend/     # Interface Joueur & Admin (HTML5 / CSS3 / Vanilla JS, icônes SVG, thème v5)
└── PadelBook-Infra-main/   # Infrastructure Terraform (VPC, ALB, ASG App, ASG NAT, Bastion, RDS Multi-AZ, S3, CloudWatch)
```

---

## Fonctionnalités Clés

### Espace Joueur & Logique Métier
- **Paiement 100 % en ligne obligatoire** : aucune réservation possible sans paiement carte valide côté serveur (`Luhn`, expiration, CVC) ; codes promo (`PADEL10`, `PADEL20`, `BIENVENUE`), reçu numérique et remboursement automatique en cas d'annulation avant le créneau.
- **Anti-double-réservation atomique (`FOR UPDATE` + `READ COMMITTED`)** : verrouillage transactionnel MySQL sur le terrain et les créneaux chevauchants pour garantir l'unicité même sous 50 requêtes simultanées.
- **Matchmaking avec validation & notifications** : demander à rejoindre un match envoie une notification (`match_request`) à l'organisateur qui consulte le profil public du joueur (sans fuite e-mail/téléphone) avant d'accepter ou de refuser (`match_accepted` / `match_rejected`).
- **Rating accumulé post-match** : après la fin d'un match, les joueurs s'évaluent (`1..5 ★`, tag d'impression, commentaire) et la note globale évolue selon une moyenne bayésienne `((3.0 × 2) + Σ scores) / (2 + N)`.
- **Valeur ajoutée** : classement communauté (`/api/users/leaderboard`), avis clubs vérifiés (réservés aux clients ayant réservé), chat privé par match et conversion d'une réservation confirmée en match ouvert.

### Espace Administrateur
- Tableau de bord KPI, graphiques revenus & paiements, gestion des clubs/terrains/créneaux, suivi des réservations et remboursements, gestion sécurisée des comptes (aucune bascule de rôle Admin/Joueur en 1 clic — verrouillée `403` côté API).

---

## Architecture Cloud AWS (Terraform)

```text
Internet
   ├── [Bastion Public (t3.micro, SSH /32 + Agent Forwarding -A)] ──► rebond SSH sans .pem vers App & NAT
   │
   ▼
 [ALB Public (2 AZ, HTTP :80, healthcheck /health)]
   │
   ▼
 [App Auto Scaling Group (2 à 3 EC2 t3.micro, 2 AZ privées App)]
   ├── Nginx (:80 -> Frontend statique + reverse proxy /api/ & /health)
   ├── Gunicorn + Flask API + Alembic + verrou MySQL GET_LOCK
   │       ├──► [NAT Auto Scaling Group (1 à 2 EC2 t3.micro, multi-AZ public)] : route 0.0.0.0/0 dynamique
   │       └──► [VPC Endpoint Gateway S3] : accès S3 privé direct (0 $/h)
   ▼
 [RDS MySQL 8.0 Multi-AZ (Primaire AZ1 + Standby AZ2, chiffrée)]
```

- **Sécurité SSH zéro-copie** : seul le Bastion accepte le SSH (IP `/32` auto-détectée), avec **SSH Agent Forwarding (`ssh -A`)** sans jamais copier la clé `.pem` sur un serveur distant.
- **Supervision & Budget CloudWatch** : tableau de bord `padelbook`, **5 alarmes** (`cibles-non-saines`, `cpu-eleve`, `nat-cpu-eleve`, `base-espace-faible`, `budget-estime`), journaux `/padelbook/nginx` et `/padelbook/api`.
- **Automatisation Python Boto3 (Bonus §9.1)** : [padelbook_ops.py](PadelBook-Infra-main/scripts/padelbook_ops.py) (`audit` de conformité sécurité/tags, `cost-report`, `cleanup-idle`), intégré dans `verifier.sh`.
- **Dossier complet L1–L7 & Runbook §8.1** : [fiche-l1.md](PadelBook-Infra-main/docs/fiche-l1.md), [dossier-architecture.md](PadelBook-Infra-main/docs/dossier-architecture.md), [securite.md](PadelBook-Infra-main/docs/securite.md), [rapport-couts.md](PadelBook-Infra-main/docs/rapport-couts.md), [runbook-depannage.md](PadelBook-Infra-main/docs/runbook-depannage.md), [resultats-l7.md](PadelBook-Infra-main/docs/resultats-l7.md).

---

## 1. Démarrage & Tests en Local

### Backend (`http://127.0.0.1:5000`)
```powershell
cd PadelBook-Backend\backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
$env:DATABASE_URL = "sqlite:///C:/Users/HP/Downloads/PadelBook/PadelBook/PadelBook-Backend/backend/instance/padelbook_local.db"
.\.venv\Scripts\python.exe -m flask --app run.py db upgrade
.\.venv\Scripts\python.exe -m flask --app run.py seed
.\.venv\Scripts\python.exe run.py
```

### Tests automatisés Backend (`pytest`)
```powershell
cd PadelBook-Backend\backend
.\.venv\Scripts\python.exe -m pytest -v   # 23 tests
```

### Frontend (`http://127.0.0.1:5500`)
```powershell
cd PadelBook-Frontend
python -m http.server 5500
```
Comptes démo :
- Joueur : `joueur@padelbook.tn` / `Joueur1234`
- Admin : `admin@padelbook.tn` / `ChangeMe123!`

---

## 2. Déploiement & Tests AWS Academy Learner Lab (Git Bash)

Après avoir copié vos credentials Learner Lab dans `~/.aws/credentials` et votre clé dans `~/.ssh/labsuser.pem` (`chmod 600 ~/.ssh/labsuser.pem`) :

```bash
cd PadelBook-Infra-main

# 1. Déployer toute l'infrastructure + application et vérifier la santé ALB/API
bash scripts/apply.sh --wait

# 2. Tester l'accès Bastion Public avec SSH Agent Forwarding (-A)
bash scripts/ssh-bastion.sh info
bash scripts/ssh-bastion.sh

# 3. Tester les Standby & Failovers (NAT ASG, RDS Multi-AZ, App ASG)
bash scripts/test-standby.sh nat
bash scripts/test-standby.sh rds
bash scripts/test-standby.sh app

# 4. Tester le surmenage HTTP & Auto Scaling (passage de 2 à 3 instances)
bash scripts/test-autoscaling.sh 90 480

# 5. Tester la concurrence stricte (50 réservations simultanées -> 1x 201, 49x 409)
bash scripts/charge-reservations.sh

# 6. Tester la sauvegarde & restauration snapshot RDS
bash scripts/restaurer.sh --create-now

# 7. Audit de conformité & rapport coût Boto3 (Bonus)
pip install -r scripts/requirements.txt
python scripts/padelbook_ops.py audit
python scripts/padelbook_ops.py cost-report

# 8. Mettre à jour l'application sans coupure (rolling zero-downtime)
bash scripts/deploy.sh

# 9. Fin de séance obligatoire : snapshot RDS + destruction complète (0 $/h)
bash scripts/destroy.sh
bash scripts/budget-status.sh
```
