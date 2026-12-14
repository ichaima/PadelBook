# PadelBook : infrastructure AWS (déploiement automatisé Learner Lab)

Application de réservation de terrains de padel déployée en **architecture 3-tiers haute disponibilité** sur AWS Academy Learner Lab (`us-east-1`), **100% automatisée via Terraform (IaC)** et scripts Bash.

## Architecture

```
Internet
   |-- [Bastion Public (t3.micro, SSH /32 + Agent Forwarding -A)] ---> rebond SSH sans .pem vers App & NAT
   |
   v
 [ALB Public (2 AZ, port 80, healthcheck /health)]
   |
   v
 [App Auto Scaling Group (2 à 3 EC2 t3.micro, 2 AZ privées app)]
   |-- Nginx (:80 -> Frontend statique + proxy /api/ & /health)
   |-- Gunicorn + Flask API + Alembic + MySQL GET_LOCK
   |          | (sortie Internet via route dynamique 0.0.0.0/0)
   |          +---> [NAT Auto Scaling Group (1 à 2 EC2 t3.micro, multi-AZ public)]
   |          +---> [VPC Endpoint Gateway S3 (accès S3 privé direct, 0 $/h)]
   v
 [RDS MySQL 8.0 Multi-AZ (Primaire AZ1 + Standby AZ2, chiffrée)]
```

- **Sécurité SSH zéro-copie** : seul le **Bastion public** accepte le SSH (limité à votre IP `/32` auto-détectée), avec **SSH Agent Forwarding (`ssh -A`)** pour rebondir vers les instances privées App et NAT sans jamais copier la clé `.pem`.
- **Double IaC (Terraform + AWS CloudFormation)** : infrastructure modulaire Terraform (`infra/`) et équivalent CloudFormation ([`cloudformation/padelbook.yaml`](cloudformation/padelbook.yaml)) avec scripts de démo ([`scripts/cfn-demo.sh`](scripts/cfn-demo.sh)).
- **Haute disponibilité réseau & données** : **ASG NAT** avec auto-réparation (`modify-instance-attribute --no-source-dest-check` + `replace-route` dynamique au boot), **ASG App** sur 2 AZ (TargetTracking CPU 60%), et **RDS Multi-AZ Standby**.
- **Supervision, Notifications E-mail & Budget** : tableau de bord CloudWatch `padelbook`, **6 alarmes** (`cibles-non-saines`, `cpu-eleve`, `nat-cpu-eleve`, `base-espace-faible`, `budget-estime`, `erreurs-5xx`), topic **SNS e-mail** (`padelbook-alertes` pour CloudWatch, ASG HA et événements RDS), journaux applicatifs et système (`/padelbook/nginx`, `/padelbook/api`, `/padelbook/system`).
- **Stockage S3** : `padelbook-app-<compte>` (archives versionnées `releases/` + secrets `secrets/db.env`) et `padelbook-tfstate-<compte>` (état Terraform distant).
- **Bonus Boto3 (§9.1)** : script Python [scripts/padelbook_ops.py](scripts/padelbook_ops.py) (`audit`, `cost-report`, `cleanup-idle`) intégré à `scripts/verifier.sh`.

## Documentation Livrables (L1 → L7 & §8.1)

| Livrable | Document |
|---|---|
| **L1 — Cadrage, acteurs, NFR, services §4** | [docs/fiche-l1.md](docs/fiche-l1.md) |
| **L2 / L3 — Architecture & état Terraform S3** | [docs/dossier-architecture.md](docs/dossier-architecture.md) |
| **L2 / L6 — Coûts, calculateur & journal** | [docs/rapport-couts.md](docs/rapport-couts.md) · [docs/journal-couts.md](docs/journal-couts.md) |
| **L6 — Sécurité & durcissement** | [docs/securite.md](docs/securite.md) |
| **L7 / §8.1 — Dépannage, incidents & résultats** | [docs/runbook-depannage.md](docs/runbook-depannage.md) · [docs/rapport-incident.md](docs/rapport-incident.md) · [docs/resultats-l7.md](docs/resultats-l7.md) |
| **Validation finale (25 min) — Guide Scénarios 1→4** | [docs/guide-soutenance.md](docs/guide-soutenance.md) |

## Cycle de vie & scripts de démonstration (AWS Academy Learner Lab — Budget 50 $)

Collez vos identifiants Learner Lab dans `~/.aws/credentials`, puis lancez depuis `PadelBook-Infra-main` dans Git Bash :

| Action | Commande |
|---|---|
| **Créer toute l'infra + déployer l'app** | `bash scripts/apply.sh --wait` |
| **Démo AWS CloudFormation (valider / déployer / détruire)** | `bash scripts/cfn-demo.sh validate\|deploy\|status\|destroy` |
| **Créer en mode économie (RDS Single-AZ)** | `bash scripts/apply.sh --single-az --wait` |
| **Recréer en restaurant un snapshot RDS** | `bash scripts/apply.sh --from-snapshot <nom-snapshot> --wait` |
| **Tester la restauration d'un snapshot vers DB temporaire** | `bash scripts/restaurer.sh` (ou `--create-now`) |
| **Simuler panne BDD -> alarme + e-mail SNS -> rétablir** | `bash scripts/test-panne-bdd.sh panne` (`failover` / `restore`) |
| **Accès SSH Bastion (Agent Forwarding `-A`)** | `bash scripts/ssh-bastion.sh` (`info` / `app` / `nat`) |
| **Tester les Standby & Failovers (NAT ASG + RDS Multi-AZ + App)** | `bash scripts/test-standby.sh all` (`nat` / `rds` / `app`) |
| **Test de surmenage HTTP & Scale-Out ASG (2 → 3)** | `bash scripts/test-autoscaling.sh 90 480` |
| **Mettre à jour l'app (rolling zero-downtime)** | `bash scripts/deploy.sh` |
| **Vérifier l'état des ressources & coût/h** | `bash scripts/budget-status.sh` |
| **Audit conformité & rapport coût Boto3 (Bonus §9.1)** | `python scripts/padelbook_ops.py audit` / `cost-report` / `cleanup-idle` |
| **Tester l'API complète via l'ALB** | `bash scripts/test-api.sh` |
| **Test concurrence (50 réservations simultanées)** | `bash scripts/charge-reservations.sh` |
| **Détruire toute l'infra (obligatoire fin de séance)** | `bash scripts/destroy.sh` |
| **Purge totale fin de projet (S3 + snapshots)** | `bash scripts/cleanup-all.sh` |
