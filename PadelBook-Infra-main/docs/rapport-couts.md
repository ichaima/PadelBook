# Rapport de coûts & optimisation PadelBook (L2 / L6)

Les prix ci-dessous correspondent aux tarifs à la demande AWS (`us-east-1`). Le suivi réel des dépenses par séance est consigné dans `docs/journal-couts.md` et mesurable à tout moment via `bash scripts/budget-status.sh` ou `python scripts/padelbook_ops.py cost-report` (Boto3).

## 1. Inventaire chiffré des ressources actives (Mode Haute Disponibilité par défaut)

| Ressource | Quantité | Type / Spécification | Prix unitaire | Coût / heure |
|---|---|---|---|---|
| Serveurs App (`padelbook-asg`, min 2) | 2 | `t3.micro` (2 AZ privées) | 0,0104 $/h | 0,0208 $/h |
| ASG NAT (`padelbook-nat-asg`) | 1 | `t3.micro` (multi-AZ public) | 0,0104 $/h | 0,0104 $/h |
| Bastion public (SSH `-A`) | 1 | `t3.micro` (`public_a`) | 0,0104 $/h | 0,0104 $/h |
| Application Load Balancer (ALB) | 1 | ALB (2 AZ publiques) | ~0,0225 $ + LCU | 0,0305 $/h |
| Adresses IPv4 publiques | 4 | ALB (2) + NAT (1) + Bastion (1) | 0,0050 $/h | 0,0200 $/h |
| Base RDS MySQL **Multi-AZ Standby** | 1 | `db.t3.micro` (Primaire + Standby) | 0,0340 $/h | 0,0340 $/h |
| Stockage RDS `gp3` | 20 Go | chiffré AES-256 (Multi-AZ) | 0,115 $/Go/mois | 0,0063 $/h |
| **VPC Endpoint Gateway S3** | 1 | Trafic privé S3 -> VPC | **0,00 $/h** | **0,0000 $/h** |
| CloudWatch + S3 (`releases/`, `tfstate`) | | Dashboard, 5 alarmes, logs 7 j | quasi nul | ~0,0000 $/h |
| **Total horaire (Mode Multi-AZ complet)** | | | | **~0,1324 $/h** |
| **Total horaire (Mode `--single-az` éco)** | | `db_multi_az = false` (-0,020 $/h) | | **~0,1124 $/h** |

*(Si l'ASG App scale à 3 serveurs en pic de charge : +0,0104 $/h soit ~0,143 $/h.)*

## 2. Projection sur le budget Learner Lab (50 $)

| Scénario | Calcul | Coût estimé |
|---|---|---|
| Une séance de lab / soutenance de 3 h | 0,132 × 3 h | **~0,40 $** |
| Déploiement + démo complète + `destroy.sh` (1 h) | 0,132 × 1 h | **~0,13 $** |
| Mode économie `--single-az` sur 4 h | 0,112 × 4 h | **~0,45 $** |
| Infra laissée allumée 24 h/24 pendant 30 jours | 0,132 × 730 h | ~96,65 $ (hors budget !) |

**Règle d'or :** avec un budget de **50 $**, la destruction systématique en fin de séance (`bash scripts/destroy.sh`) permet **plus de 120 séances de 3 heures** (~375 heures d'exploitation totale).

## 3. Optimisations de coût appliquées et chiffrées

1. **ASG NAT (`t3.micro`) au lieu d'une AWS NAT Gateway managée** :
   - NAT Gateway = 0,045 $/h + 0,045 $/Go (~33 $/mois fixe).
   - Instance NAT en ASG `t3.micro` = **0,0104 $/h**, soit **~0,0346 $/h économisés (~77 % d'économie sur le NAT)** tout en conservant la tolérance aux pannes.
2. **VPC Endpoint Gateway S3 gratuit (`0,00 $/h`)** :
   - Évite le passage des archives `releases/*.tar.gz`, paquets/secrets S3 par le NAT et réduit la latence de boot EC2.
3. **Dimensionnement minimal pertinent (`t3.micro` / `db.t3.micro`, `gp3` 20 Go)** :
   - Option `--single-az` disponible dans `apply.sh` hors tests Standby RDS (-15 %/h).
4. **Rétention CloudWatch Logs bornée à 7 jours & backups RDS à 1 jour** :
   - Évite la dérive silencieuse du stockage après des dizaines de redéploiements.
5. **Destruction automatisée + snapshot + audit Boto3** :
   - `destroy.sh` vérifie 0 EC2, 0 ALB, 0 RDS, 0 EBS orphelin (`0,0000 $/h`), complété par `python scripts/padelbook_ops.py cleanup-idle`.
