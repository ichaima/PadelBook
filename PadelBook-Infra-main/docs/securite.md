# Sécurité de l'infrastructure PadelBook (L6)

Cette liste décrit uniquement les mesures réellement implémentées dans le code Terraform (`infra/`) et applicatif.

## 1. Réseau & Cloisonnement
- **Architecture 3 tiers multi-AZ** : ALB et Bastion en sous-réseaux publics, serveurs applicatifs en sous-réseaux privés `app`, RDS MySQL en sous-réseaux privés `data` (sans route Internet).
- **Une seule entrée applicative Internet** : le port `80` de l'ALB (`sg-alb`). Les serveurs applicatifs (`sg-app`) n'acceptent le HTTP que depuis `sg-alb`.
- **Bastion public dédié + SSH Agent Forwarding (`-A`)** : seul `sg-bastion` accepte le port `22`, strictement limité à votre IP `/32` (`var.admin_cidrs`). `sg-app` n'accepte le SSH que depuis `sg-bastion`, et `sg-nat` n'expose aucun port SSH public. La clé `.pem` reste en mémoire locale dans `ssh-agent` et n'est jamais copiée sur le Bastion.
- **Sortie Internet & S3 privée** :
  - **ASG NAT (`padelbook-nat-asg`)** pour le trafic sortant des EC2 privées avec auto-réparation et `replace-route` dynamique.
  - **VPC Endpoint Gateway S3** (`padelbook-vpce-s3`) : les téléchargements d'archives et de secrets depuis S3 transitent en privé sur le réseau AWS sans traverser Internet.
- **Base de données isolée** : `publicly_accessible = false`, `sg-db` n'accepte le port `3306` que depuis `sg-app`.

## 2. Données & Secrets
- **Chiffrement au repos** : RDS chiffrée (`storage_encrypted = true`), volumes EBS tous chiffrés (`encrypted = true`), bucket S3 chiffré AES-256 (`SSEAlgorithm = AES256`).
- **Sauvegardes & Restauration** : sauvegarde automatique RDS (1 jour), mode **Multi-AZ Standby** (`db_multi_az = true`), snapshot manuel systématique avant destruction (`destroy.sh`), et restauration vérifiée (`restaurer.sh`, `apply.sh --from-snapshot`).
- **Bucket S3 applicatif durci** : `Block Public Access` complet (4 drapeaux à `true`) + versioning activé.
- **Gestion des secrets** : mot de passe RDS généré aléatoirement par Terraform (`random_password`), stocké dans `s3://padelbook-app-<compte>/secrets/db.env` (chiffrement SSE-S3), récupéré au démarrage via `LabInstanceProfile` avec `set +x` (aucun secret dans Git ni dans les logs).

## 3. Serveurs & Application
- **IMDSv2 obligatoire** (`http_tokens = "required"`, `http_put_response_hop_limit = 1`) sur toutes les instances (App ASG, NAT ASG, Bastion).
- **Sécurité applicative** :
  - JWT + révocation de session (`/api/auth/logout`), changement de rôle Admin/Joueur bloqué côté API (`403`) et retiré de l'interface.
  - Transactions SQL atomiques (`READ COMMITTED` + `SELECT ... FOR UPDATE`) contre la double réservation.
  - Paiement en ligne obligatoire vérifié côté serveur (`402` si absent, `422` si `on_site`).

## 4. Dépôt Git, IaC & Supervision
- **Zéro secret dans Git** : `.gitignore` bloque `.env`, `.venv/`, `*.db`, `*.tfstate*`, `backend.hcl`, `*.pem`, `encryption.json`.
- **État Terraform distant dans S3** avec verrouillage (`use_lockfile = true`).
- **Supervision centralisée CloudWatch** : tableau de bord `padelbook`, journaux `/padelbook/nginx` et `/padelbook/api` (7 jours), et **5 alarmes** (`cibles-non-saines`, `cpu-eleve`, `nat-cpu-eleve`, `base-espace-faible`, `budget-estime`).
- **Audit automatisé Boto3** : `python scripts/padelbook_ops.py audit` vérifie en direct la conformité IMDSv2, EBS, SG, RDS, S3 et CloudWatch.

## 5. Limites connues (Learner Lab) & pistes de production
| Limite | Raison (Learner Lab) | Évolution production |
|---|---|---|
| HTTP (`:80`) uniquement | Pas de domaine ni ACM dans Learner Lab | Certificat ACM + listener HTTPS `443` + redirection HTTP->HTTPS |
| Rôle IAM partagé (`LabInstanceProfile`) | Création IAM restreinte par Vocareum | Rôles IAM dédiés par service (moindre privilège) |
| Secrets dans S3 chiffré (`db.env`) | Secrets Manager restreint | AWS Secrets Manager avec rotation automatique |
| `autoscaling:StartInstanceRefresh` bloqué | Politique SCP Learner Lab | Instance Refresh natif (remplacé ici par `scripts/deploy.sh` zero-downtime) |
