# L1 — Fiche de Cadrage & Exigences (Section 10)

## 1. Sujet et application retenue
- **Projet** : **PadelBook** — Plateforme web de réservation de terrains de padel en ligne et de matchmaking communautaire.
- **Problématique adressée** : Éliminer les réservations manuelles non confirmées et les désistements de dernière minute grâce au **paiement en ligne obligatoire**, à la **prévention atomique des doubles réservations**, à la **validation des participants par profil/rating** et à une **infrastructure Cloud AWS hautement disponible, reproductible et maîtrisée en coûts**.
- **Stack applicative** :
  - **Frontend** : HTML5 / CSS3 / JavaScript Vanilla (espaces Joueur et Administrateur).
  - **Backend** : API REST Python 3.12 / Flask / SQLAlchemy / Gunicorn / Alembic (23 tests automatisés `pytest`).
  - **Base de données** : Amazon RDS MySQL 8.0 (10 tables migrées par Alembic).

## 2. Acteurs du système
| Acteur | Rôle principal |
|---|---|
| **Visiteur non authentifié** | Découvre la plateforme et crée un compte ou se connecte (aucun accès aux créneaux/données privées avant connexion). |
| **Joueur** | Recherche/filtre les clubs, réserve et paie un créneau en ligne par carte (codes promo, reçu, remboursement auto), consulte son profil & notifications. |
| **Organisateur de match** | Ouvre un match sur un terrain réservé, consulte le profil et le rating des demandeurs, accepte ou refuse les demandes, échange dans le lobby chat. |
| **Administrateur club** | Supervise les KPI/revenus/paiements en ligne, gère les clubs/terrains/créneaux et modère les réservations/comptes (changement de rôle verrouillé). |
| **Exploitant Cloud / SRE** | Déploie, supervise (CloudWatch), audite (Boto3), teste les bascules Standby/Auto Scaling, sauvegarde et détruit l'infrastructure via Terraform. |

## 3. Objectifs non fonctionnels chiffrés
| Exigence | Cible chiffrée | Mécanisme mis en œuvre |
|---|---|---|
| **Haute disponibilité applicative** | **0 interruption** lors de la perte d'une instance ou d'une AZ | ALB multi-AZ + App ASG (`min=2, max=3`) sur 2 AZ privées + `/health` bloqué `503` tant que Gunicorn n'est pas prêt |
| **Temps de reprise sur panne EC2 (RTO)** | **< 8 minutes** (App et NAT) | App ASG + NAT ASG (`padelbook-nat-asg`) avec remplacement et `replace-route` automatiques |
| **Tolérance panne Base de données** | Bascule Standby **< 2 minutes** (RPO ≈ 0) | RDS MySQL **Multi-AZ** (`db_multi_az = true`) + sauvegarde auto 1 j + snapshot manuel avant `destroy` |
| **Reconstruction complète depuis zéro** | **< 15 minutes** (1 seule commande) | IaC Terraform modulaire (`apply.sh --wait` / `--from-snapshot`) + archive S3 pré-publiée |
| **Performance & Charge HTTP** | **< 1 % d'erreurs 5xx** à **50–90 req/s**, latence p95 **< 500 ms** | Gunicorn (2 workers × 4 threads) + Nginx gzip + TargetTracking CPU à 60 % |
| **Intégrité transactionnelle** | **1 seule réservation `201`** sur 50 requêtes simultanées (`49 × 409`) | Isolation MySQL `READ COMMITTED` + verrou ligne/intervalle `SELECT ... FOR UPDATE` |
| **Sécurité & Secrets** | **0 secret** dans Git, **0 SSH `0.0.0.0/0`** | Bastion `/32` + SSH Agent Forwarding `-A`, IMDSv2 obligatoire, S3 privé SSE-AES256, RDS/EBS chiffrés |
| **Maîtrise du coût (Learner Lab 50 $)** | **~0,13 $/h** actif, **0,00 $/h** hors séance | `t3.micro` / `db.t3.micro`, ASG NAT vs NAT Gateway (-77 %), VPC Endpoint S3 (`0 $`), `destroy.sh` systématique |

## 4. Justification des services AWS (§4)
| Service AWS | Rôle dans PadelBook | Justification |
|---|---|---|
| **Amazon VPC** | Isolation réseau 3 tiers sur 2 AZ | Sépare strictement public (ALB/Bastion/NAT), app privée et data privée |
| **VPC Endpoint Gateway S3** | Accès privé S3 sans Internet | Gratuit (`0 $/h`), accélère le bootstrap et allège la NAT |
| **EC2 Bastion Public** | Rebond SSH unique (`/32`) | SSH Agent Forwarding (`ssh -A`) sans aucune clé `.pem` sur serveur distant |
| **EC2 Auto Scaling NAT** | Sortie Internet des sous-réseaux privés | Remplace une NAT Gateway coûteuse (-33 $/mois) tout en assurant la tolérance aux pannes |
| **Application Load Balancer** | Point d'entrée HTTP unique `:80` | Répartit la charge sur 2 AZ et isole immédiatement toute instance défaillante |
| **EC2 App Auto Scaling Group** | Hébergement Nginx + Flask/Gunicorn | Passe automatiquement de 2 à 3 instances à 60 % de CPU |
| **Amazon RDS MySQL Multi-AZ** | Données relationnelles transactionnelles | Chiffré au repos, isolé en sous-réseau data, Standby synchrone + snapshots |
| **Amazon S3** | State Terraform, archives app (`releases/`), `secrets/db.env` | Versionné, chiffré AES-256, accès public totalement bloqué |
| **Amazon CloudWatch** | Dashboard, logs (`/padelbook/*`), 5 alarmes (dont budget) | Observabilité centralisée et déclenchement Auto Scaling / alertes |

## 5. Schéma d'architecture de haut niveau
```text
Internet
   ├── [Bastion Public (SSH /32, Agent Forwarding -A)] ──► rebond SSH sans .pem
   ▼
 [ALB Public (2 AZ, /health)]
   ▼
 [App ASG : 2..3 EC2 t3.micro (AZ-a & AZ-b privées)] ──► [NAT ASG (1..2 t3.micro)] ──► Internet
   │                                                   └──► [VPC Endpoint S3 (0 $/h)] ──► [S3]
   ▼
 [RDS MySQL Multi-AZ (AZ-a Primaire <-> AZ-b Standby, sous-réseaux data privés)]
```
