# Rapport de coûts PadelBook (L6-4)

Les prix sont des **estimations** pour la région us-east-1 (tarif à la demande). À vérifier sur la page de tarification AWS. Le coût réel est mesuré dans `docs/journal-couts.md` (crédit lu dans AWS Academy).

## 1. Ressources facturées et coût par heure

| Ressource | Quantité | Type | Prix unitaire | Coût / heure |
|---|---|---|---|---|
| Serveurs applicatifs (ASG, min 2) | 2 | t3.micro | 0,0104 $/h | 0,0208 $ |
| Instance NAT | 1 | t3.micro | 0,0104 $/h | 0,0104 $ |
| Load balancer (ALB) | 1 | ALB | 0,0225 $/h + environ 0,008 $/h de capacité | 0,0305 $ |
| Adresses IPv4 publiques (2 pour l'ALB, 1 pour la NAT) | 3 | | 0,005 $/h | 0,0150 $ |
| Base de données RDS | 1 | db.t3.micro, MySQL, 1 zone | 0,017 $/h | 0,0170 $ |
| Stockage RDS | 20 Go | gp3 | 0,115 $/Go/mois | 0,0032 $ |
| CloudWatch (dashboard, 3 alarmes, logs 7 jours), S3 | | | quasi nul | environ 0 $ |
| **Total (2 serveurs)** | | | | **environ 0,097 $/h** |

Avec 3 serveurs (maximum de l'ASG), le total monte à environ 0,107 $/h.

## 2. Coût selon l'usage

| Scénario | Calcul | Coût |
|---|---|---|
| Une session de 4 h (durée d'une session du Learner Lab) | 0,097 x 4 | environ 0,40 $ |
| Reconstruction complète (environ 9 min) + démo + destruction | environ 0,5 h | environ 0,05 $ |
| Infra allumée 24 h/24 pendant un mois | 0,097 x 730 h | environ 71 $ |

**Conclusion** : le budget de 30 $ est tenu parce que l'infra est **détruite à la fin de chaque session** (script `destroy.sh`). Avec 30 $, on peut faire fonctionner l'infra environ 310 heures au total, soit près de 77 sessions de 4 h. Laissée allumée en continu, elle dépasserait le budget en environ 13 jours.

## 3. Choix qui réduisent le coût

- **Instance NAT** (t3.micro) au lieu d'une NAT Gateway : environ 0,045 $/h économisés, soit près de 33 $/mois.
- Serveurs `t3.micro` et base `db.t3.micro` (plus petites tailles utiles).
- Base RDS en **une seule zone** (la haute disponibilité est assurée pour les serveurs web, pas pour la base).
- Stockage **gp3** de 20 Go, sauvegardes automatiques limitées à **1 jour**.
- Logs CloudWatch conservés **7 jours** seulement.
- Destruction systématique à la fin de chaque session, avec un snapshot avant de détruire.
- Tags (`Projet`, `Responsable`, etc.) pour retrouver ce qui coûte.

## 4. Coûts qui restent après un destroy

- Les **snapshots RDS manuels** (`padelbook-manuel-...`) : quelques centimes par mois. À supprimer en fin de projet.
- Le **bucket S3** `padelbook-app-<compte>` (non détruit par Terraform) : coût quasi nul.

## 5. Coût réel mesuré

Voir `docs/journal-couts.md` (crédit utilisé par session).