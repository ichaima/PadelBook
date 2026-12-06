# Dossier d'architecture : PadelBook (partie deploiement)

## 1. Vue d'ensemble

Infrastructure en 3 niveaux sur AWS (Learner Lab, us-east-1), creee uniquement avec Terraform, repartie sur 2 zones de disponibilite.

    Internet
       |-- [ Bastion Public ] <- SSH /32 uniquement, Agent Forwarding (-A, aucune cle .pem sur serveur)
       |
       v
    [ ALB public ]  <- controle de sante sur /health (toutes les 15 s)
       |        |
       v        v
    [ Serveur 1a ]   [ Serveur 1b ]  <- App Auto Scaling Group (2 a 3 serveurs, sous-reseaux prives "application")
       Nginx (:80 -> Frontend statique + reverse proxy /api/ & /health -> Gunicorn 127.0.0.1:8000)
       API Flask (PadelBook-Backend, migrations Alembic + seed proteges par GET_LOCK MySQL)
       |        |
       |        +---> [ NAT Auto Scaling Group (1 a 2 serveurs) ] : auto-reparation + route 0.0.0.0/0 dynamique
       |        +---> [ VPC Endpoint Gateway S3 ]               : acces S3 prive direct (0 $/h)
       v
     [ RDS MySQL Multi-AZ ]  <- sous-reseau prive "donnees" (Primaire AZ1 + Standby AZ2, 3306 depuis sg-app)

    [ Bucket S3 ]    : archives de l'application (releases/) et secrets (secrets/db.env)
    [ CloudWatch ]   : tableau de bord `padelbook`, 4 alarmes, logs Nginx et API

## 2. Composants

| Composant | Role |
|---|---|
| VPC, sous-reseaux public / application / donnees | isoler les niveaux sur 2 zones de disponibilite |
| Bastion public (t3.micro) | point d'entree SSH unique `/32` avec SSH Agent Forwarding (`ssh -A`) |
| NAT Auto Scaling Group (`padelbook-nat-asg`) | sortie Internet haute disponibilite + `replace-route` automatique au boot |
| VPC Endpoint Gateway S3 | telechargement S3 prive direct depuis les sous-reseaux prives (0 $/h) |
| ALB + groupe cible | repartir le trafic et isoler les serveurs non sains |
| App Auto Scaling Group (`padelbook-asg`) | 2 a 3 serveurs, TargetTracking CPU a 60 % |
| RDS MySQL 8.0 Multi-AZ (`db.t3.micro`) | base relationnelle avec Standby synchrone dans la 2e zone |
| Bucket S3 | archives versionnees (PadelBook-Frontend + PadelBook-Backend) et `secrets/db.env` |
| CloudWatch | tableau de bord `padelbook`, 4 alarmes (ALB, CPU App, CPU NAT, disque RDS), logs |

## 3. Decisions techniques

| Decision | Raison |
|---|---|
| Terraform (modules reseau, donnees, stockage, supervision) | infrastructure reproductible, versionnee dans Git |
| Bastion public + SSH Agent Forwarding (`-A`) | rebond securise vers App & NAT sans jamais copier la cle `.pem` sur un serveur distant |
| Auto Scaling Group sur NAT (`padelbook-nat-asg`) | suppression du point de defaillance unique (SPOF) sur la sortie Internet |
| RDS Multi-AZ Standby | basculement automatique en cas de panne de zone, verifiable via `scripts/test-standby.sh` |
| VPC Endpoint Gateway S3 | economise le trafic NAT et accelere les telechargements S3 des EC2 privees |
| Snapshot avant `destroy` & restauration automatisee | conservation des donnees tout en protegeant le budget de 50 $ entre les seances |

## 4. Limites connues (contraintes Learner Lab)

| Limite | Raison | Amelioration possible |
|---|---|---|
| `StartInstanceRefresh` interdit | restriction SCP Learner Lab | Instance Refresh natif sur compte AWS standard |
| Bucket S3 conserve apres `terraform destroy` | conservation de l'etat et des releases | purge finale avec `scripts/cleanup-all.sh` |
| Pas de HTTPS | pas de nom de domaine | certificat ACM et listener 443 |

## 5. Procedure d'exploitation

Tous les scripts se lancent depuis la racine `PadelBook-Infra-main`, dans Git Bash.

| Besoin | Commande |
|---|---|
| Creer l'infrastructure + app | `bash scripts/apply.sh --wait` |
| Verifier ALB, NAT ASG, RDS Multi-AZ & Bastion | `bash scripts/verifier.sh` |
| Connexion SSH Bastion (Agent Forwarding) | `bash scripts/ssh-bastion.sh` |
| Tester le Standby (NAT ASG + RDS Multi-AZ + App) | `bash scripts/test-standby.sh all` |
| Tester le surmenage HTTP & Auto Scaling (2 -> 3) | `bash scripts/test-autoscaling.sh` |
| Tester la restauration d'un snapshot RDS | `bash scripts/restaurer.sh` |
| Recréer toute l'infra depuis un snapshot | `bash scripts/apply.sh --from-snapshot <id> --wait` |
| Tester l'API & concurrence 50 reservations | `bash scripts/test-api.sh && bash scripts/charge-reservations.sh` |
| Publier une nouvelle version sans coupure | `bash scripts/deploy.sh` |
| Detruire l'infrastructure (avec snapshot) | `bash scripts/destroy.sh` |
