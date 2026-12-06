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
- **Haute disponibilité réseau & données** : **ASG NAT** avec auto-réparation (`modify-instance-attribute --no-source-dest-check` + `replace-route` dynamique au boot), **ASG App** sur 2 AZ (TargetTracking CPU 60%), et **RDS Multi-AZ Standby**.
- **Supervision** : tableau de bord CloudWatch `padelbook`, 4 alarmes (`cibles-non-saines`, `cpu-eleve`, `nat-cpu-eleve`, `base-espace-faible`), logs Nginx (`/padelbook/nginx`) et API (`/padelbook/api`).
- **Stockage S3** : `padelbook-app-<compte>` (archives versionnées `releases/` + secrets `secrets/db.env`) et `padelbook-tfstate-<compte>` (état Terraform distant).

## Cycle de vie & scripts de démonstration (AWS Academy Learner Lab — Budget 50 $)

Collez vos identifiants Learner Lab dans `~/.aws/credentials`, puis lancez depuis `PadelBook-Infra-main` dans Git Bash :

| Action | Commande |
|---|---|
| **Créer toute l'infra + déployer l'app** | `bash scripts/apply.sh --wait` |
| **Créer en mode économie (RDS Single-AZ)** | `bash scripts/apply.sh --single-az --wait` |
| **Recréer en restaurant un snapshot RDS** | `bash scripts/apply.sh --from-snapshot <nom-snapshot> --wait` |
| **Tester la restauration d'un snapshot vers DB temporaire** | `bash scripts/restaurer.sh` (ou `--create-now`) |
| **Accès SSH Bastion (Agent Forwarding `-A`)** | `bash scripts/ssh-bastion.sh` (`info` / `app` / `nat`) |
| **Tester les Standby & Failovers (NAT ASG + RDS Multi-AZ + App)** | `bash scripts/test-standby.sh all` (`nat` / `rds` / `app`) |
| **Test de surmenage HTTP & Scale-Out ASG (2 → 3)** | `bash scripts/test-autoscaling.sh 90 480` |
| **Mettre à jour l'app (rolling zero-downtime)** | `bash scripts/deploy.sh` |
| **Vérifier l'état des ressources & coût/h** | `bash scripts/budget-status.sh` |
| **Tester l'API complète via l'ALB** | `bash scripts/test-api.sh` |
| **Test concurrence (50 réservations simultanées)** | `bash scripts/charge-reservations.sh` |
| **Détruire toute l'infra (obligatoire fin de séance)** | `bash scripts/destroy.sh` |
| **Purge totale fin de projet (S3 + snapshots)** | `bash scripts/cleanup-all.sh` |
