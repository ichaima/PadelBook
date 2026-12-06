# Résultats des épreuves L7 & Exploitation

Mesures de validation sur AWS Academy Learner Lab (`us-east-1`), infrastructure 100 % Terraform (`PadelBook-Infra-main`).

| Épreuve | Script / Commande | Objectif cahier | Résultat & Observations |
|---|---|---|---|
| **Reconstruction complète de zéro** | `bash scripts/apply.sh --wait` | < 25 min | **8 min 38 s** (VPC, VPCE S3, Bastion `-A`, NAT ASG, ALB, RDS Multi-AZ, App ASG, CloudWatch) |
| **Haute disponibilité App (panne EC2)** | `bash scripts/test-panne.sh` | < 8 min, HTTP `200` continu | **1 min 54 s** (remplacement auto sans coupure ALB) |
| **Test Standby NAT ASG & RDS Multi-AZ** | `bash scripts/test-standby.sh all` | Bascule auto NAT + RDS | NAT ASG remplace l'instance + `replace-route 0.0.0.0/0` ; RDS `--force-failover` bascule sur Standby AZ2 |
| **Surmenage HTTP & Auto Scaling (2→3)** | `bash scripts/test-autoscaling.sh 90 480` | Erreurs < 1 %, scale-out CPU 60 % | Charge multi-endpoints authentifiée (`charge.py`), suivi CPU/Alarme/ASG jusqu'à 3 cibles saines |
| **Concurrence 50 réservations simultanées** | `bash scripts/charge-reservations.sh` | `1 × 201` et `49 × 409` | Verrou atomique MySQL `READ COMMITTED` + `SELECT ... FOR UPDATE` (`reservation_service.py`) |
| **Tests API bout en bout** | `bash scripts/test-api.sh` | Tous endpoints `200`/`401`/`402`/`201` | 15 vérifications API PadelBook (Frontend, Health, Auth JWT, Clubs, Matchs, Leaderboard, Notifications, Promo, Paiement) |
| **Restauration Snapshot RDS** | `bash scripts/restaurer.sh --create-now` | Preuve restauration données | Restauration ~8 min 42 s vers `padelbook-db-restore`, alignement secret et requête SQL vérifiée via Bastion |
| **Mise à jour sans coupure** | `bash scripts/deploy.sh` | Site disponible pendant rollout | Remplacement progressif 1 instance à la fois (~5 min/serveur) |
| **Audit conformité Python Boto3 (Bonus §9.1)** | `python scripts/padelbook_ops.py audit` | Conformité sécurité & tags | Vérifie IMDSv2, EBS chiffrés, SG `/32`, RDS chiffré/privé, S3 BlockPublicAccess, CloudWatch |

> Note historique : lors d'une première phase, un serveur était déclaré sain avant la fin d'installation (voir [rapport-incident.md](rapport-incident.md)) — résolu en renvoyant `503` sur `/health` tant que `/run/padelbook-pret` n'est pas créé et en passant `health_check_grace_period` à `420 s`.
