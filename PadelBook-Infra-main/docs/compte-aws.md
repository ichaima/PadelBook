# Compte AWS porteur

Le projet utilise un seul compte AWS Academy Learner Lab à la fois (crédit d'environ 50 $ par compte).

- Compte porteur : MSALMI Sarra
- Ordre de bascule si le crédit du compte porteur est épuisé : BARAKET Chaima, puis HAGGUI Maram, puis HDHILI Molka

## Règles

- Un seul membre déploie à la fois, pour éviter les conflits sur l'état Terraform.
- Chaque membre met sa propre IP publique en /32 dans `infra/env/dev.tfvars` avant de déployer.
- Détruire l'infrastructure (`bash scripts/destroy.sh`) à la fin de chaque session, puis noter le crédit restant dans `docs/journal-couts.md`.
- Ne jamais enregistrer dans Git les identifiants AWS, la clé `.pem` ou `backend.hcl`.

## Bascule vers un autre compte

1. Le nouveau porteur crée son bucket d'état avec `bash scripts/bootstrap-state.sh` et son propre `backend.hcl` (non enregistré dans Git).
2. Il déploie avec `bash scripts/apply.sh`.
3. L'ancien porteur détruit son infrastructure avec `bash scripts/destroy.sh`.