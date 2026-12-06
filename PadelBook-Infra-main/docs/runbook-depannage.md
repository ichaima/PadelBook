# Runbook de Dépannage Rapide — Épreuve d'Exploitation (§8.1)

Ce guide permet de **détecter, diagnostiquer, corriger et documenter** une panne injectée en conditions réelles en moins de **5 minutes**.

---

## 1. Triage express (30 secondes)

```bash
cd /c/Users/HP/Downloads/PadelBook/PadelBook/PadelBook-Infra-main

# 1. Vérifier l'état de bout en bout (ALB, AZ, NAT, RDS, Bastion, Audit Boto3)
bash scripts/verifier.sh

# 2. Vérifier l'API applicative
bash scripts/test-api.sh

# 3. Audit de conformité sécurité/infra Boto3 (détecte SG modifiés, IMDSv2, RDS, etc.)
python scripts/padelbook_ops.py audit
```

---

## 2. Fiches Diagnostic → Correction par type de panne

### Scénario A — Service Nginx ou Gunicorn arrêté sur une instance App (`502` / `UnHealthyHostCount >= 1`)
- **Symptômes** : Alarme `padelbook-cibles-non-saines` en `ALARM`, cible `unhealthy` dans le Target Group.
- **Diagnostic** :
  ```bash
  bash scripts/ssh-app.sh tous "sudo systemctl status nginx padelbook --no-pager; ls -la /run/padelbook-pret"
  ```
- **Correction** :
  ```bash
  bash scripts/ssh-app.sh tous "sudo systemctl restart padelbook nginx && curl -sf http://127.0.0.1/health"
  ```
  *(Si `/run/padelbook-pret` a été supprimé alors que Gunicorn répond : `sudo touch /run/padelbook-pret`.)*

### Scénario B — Règle de Security Group modifiée (`sg-alb`, `sg-app`, `sg-db`, `sg-bastion`, `sg-nat`)
- **Symptômes** : Timeout HTTP (`504` ou connexion refusée), API en erreur DB `Can't connect to MySQL server`, ou SSH impossible.
- **Diagnostic** :
  ```bash
  python scripts/padelbook_ops.py audit
  cd infra && terraform plan -var-file=env/dev.tfvars   # Détecte immédiatement toute dérive SG !
  ```
- **Correction** (100 % IaC, restaure toutes les règles d'origine en ~15 s) :
  ```bash
  bash scripts/apply.sh   # Ou depuis infra/ : terraform apply -var-file=env/dev.tfvars
  ```

### Scénario C — Fichier `/health` ou config Nginx altéré (`ALB` marque toutes les cibles `unhealthy` -> `503`)
- **Diagnostic** :
  ```bash
  bash scripts/ssh-app.sh tous "sudo nginx -t && cat /etc/nginx/default.d/padelbook.conf && curl -i http://127.0.0.1/health"
  ```
- **Correction** :
  - Si `/etc/nginx/default.d/padelbook.conf` ou Gunicorn port `8000` est cassé : corriger ou remplacer l'instance proprement via l'ASG (`bash scripts/deploy.sh` ou `aws ec2 terminate-instances` une par une).

### Scénario D — Paramètres DB altérés (`/etc/padelbook/db.env` ou mot de passe RDS)
- **Symptômes** : `/health` Nginx répond mais `/api/clubs` renvoie `500` ; logs CloudWatch `/padelbook/api` montrent `Access denied for user` ou `Unknown MySQL server host`.
- **Diagnostic** :
  ```bash
  bash scripts/ssh-app.sh un "sudo tail -n 30 /var/log/padelbook/api.log"
  bash scripts/ssh-app.sh un "sudo grep -E '^(DB_HOST|DB_PORT|DB_NAME|DB_USER)=' /etc/padelbook/db.env"
  ```
- **Correction** :
  ```bash
  # Re-synchroniser /etc/padelbook/db.env depuis S3 (source de vérité Terraform) et redémarrer l'API
  BUCKET=$(cd infra && terraform output -raw bucket_name | tr -d '\r')
  bash scripts/ssh-app.sh tous "sudo aws s3 cp s3://$BUCKET/secrets/db.env /etc/padelbook/db.env --region us-east-1 && sudo chmod 600 /etc/padelbook/db.env && sudo systemctl restart padelbook"
  ```

### Scénario E — Instance NAT tombée ou route privée `0.0.0.0/0` cassée
- **Symptômes** : Les instances privées n'ont plus accès Internet (ex. `dnf` / appels externes échouent).
- **Diagnostic & Correction** :
  ```bash
  bash scripts/test-standby.sh nat
  ```
  Vérifie la route dans `padelbook-rt-private` et remplace l'instance NAT via `padelbook-nat-asg` en mettant automatiquement `0.0.0.0/0` à jour.

### Scénario F — Saturation CPU ou Espace disque saturé (`padelbook-cpu-eleve` / `padelbook-base-espace-faible`)
- **Diagnostic** :
  ```bash
  bash scripts/ssh-app.sh tous "df -h; top -bn1 | head -n 15"
  ```
- **Correction** : Tuer le processus fautif (`pkill -f stress` / `pkill yes`) et laisser l'ASG stabiliser le trafic ou purger les fichiers temporaires (`/tmp`).

---

## 3. Rédaction du rapport d'incident (à compléter après l'épreuve §8.1)
1. **Résumé** (date, heure début/fin, impact utilisateur mesuré).
2. **Détection** (quelle alarme CloudWatch, log ou commande `verifier.sh` / `padelbook_ops.py` a révélé la panne).
3. **Diagnostic & Cause racine** (preuve console / log / `terraform plan`).
4. **Remédiation** (commandes exactes exécutées et temps de rétablissement RTO).
5. **Prévention** (mesure ajoutée dans Terraform ou les scripts pour éviter la récurrence).
