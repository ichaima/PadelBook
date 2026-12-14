# Sécurité & Durcissement de l'infrastructure PadelBook (L6)

Cette fiche synthétise uniquement les contrôles réellement présents dans le code Terraform (`infra/`), les scripts et l'application.

## 1. Journalisation centralisée (Applicative & Système)

L'agent CloudWatch (`amazon-cloudwatch-agent`) et `rsyslog` sont installés et configurés automatiquement par Terraform sur les instances App (`user_data.sh.tftpl`) et le Bastion (`bastion.tf`) :

| Groupe de journaux CloudWatch | Flux remontés | Contenu | Rétention |
|---|---|---|---|
| `/padelbook/nginx` | `{instance_id}/access`, `{instance_id}/error` | Requêtes HTTP entrantes et erreurs reverse-proxy | 7 jours |
| `/padelbook/api` | `{instance_id}/api` | Journaux applicatifs Gunicorn et Flask | 7 jours |
| `/padelbook/system` | `app/{id}/messages`, `app/{id}/secure`, `app/{id}/cloud-init`, `bastion/{id}/messages`, `bastion/{id}/secure` | Journaux système Linux (`rsyslog`), authentifications SSH/sudo et bootstrap `cloud-init` | 7 jours |

## 2. Durcissement des Groupes de Sécurité (Revue & Justification)

Toutes les ouvertures superflues (notamment `egress 0.0.0.0/0 all traffic` sur la base RDS et sur l'ALB, et l'accès VPC complet sur le NAT) ont été supprimées dans `infra/modules/reseau/security.tf` :

| Groupe | Sens | Protocole / Port | Source ou Destination | Justification |
|---|---|---|---|---|
| `sg-alb` | Entrée | TCP `80` | `0.0.0.0/0` | Point d'entrée web public unique (HTTPS non disponible sans domaine en Learner Lab). |
| `sg-alb` | Sortie | TCP `80` | `10.0.11.0/24`, `10.0.12.0/24` | Transmet uniquement HTTP/`/health` vers les sous-réseaux privés App. |
| `sg-bastion` | Entrée | TCP `22` | `var.admin_cidrs` (`/32`) | SSH administratif restreint aux IP `/32` validées par Terraform (auto-détectées par `apply.sh`). |
| `sg-bastion` | Sortie | TCP `22` / `80, 443` | `10.0.0.0/16` (SSH) / `0.0.0.0/0` (API/OS) | Rebond SSH Agent Forwarding (`-A`) vers App/NAT + installation agents & commande `padelbook-hosts`. |
| `sg-app` | Entrée | TCP `80` | `sg-alb` uniquement | Refuse toute connexion HTTP directe qui contournerait l'ALB. |
| `sg-app` | Entrée | TCP `22` | `sg-bastion` uniquement | Administration autorisée uniquement par rebond depuis le Bastion. |
| `sg-app` | Sortie | TCP `3306` | `10.0.21.0/24`, `10.0.22.0/24` | Connexion MySQL restreinte aux sous-réseaux Data. |
| `sg-app` | Sortie | TCP `80, 443` | `0.0.0.0/0` | Téléchargements S3 (via VPCE), CloudWatch Logs et paquets via NAT. |
| `sg-db` | Entrée | TCP `3306` | `sg-app` uniquement | Base RDS strictement isolée (`publicly_accessible = false`). |
| `sg-db` | Sortie | *(aucune)* | *(supprimée)* | Les SG AWS sont stateful : les réponses SQL passent sans `egress`, RDS n'initie aucun trafic sortant. |
| `sg-nat` | Entrée | Tous / TCP `22` | `10.0.11.0/24`, `10.0.12.0/24` / `sg-bastion` | Relais uniquement pour les sous-réseaux privés App + SSH via Bastion (aucun SSH public). |
| `sg-nat` | Sortie | TCP `80, 443`, UDP `123` | `0.0.0.0/0` | Trafic Web/API sortant des EC2 privées et synchronisation NTP (ports arbitraires bloqués). |

## 3. Gestion des secrets & vérification Git

- **Zéro secret dans Git** : `.gitignore` bloque `.env`, `.venv/`, `*.db`, `*.tfstate*`, `backend.hcl`, `*.pem`, `credentials`, `encryption.json`. Vérifiable sur tout l'historique via `bash scripts/check-secrets.sh`.
- **Génération aléatoire à la volée** : `random_password` génère le mot de passe RDS, `SECRET_KEY`, `JWT_SECRET_KEY` et `SEED_ADMIN_PASSWORD` dans Terraform (`infra/main.tf`).
- **Transport chiffré et droits stricts** : écrits dans `s3://padelbook-app-<compte>/secrets/db.env` (chiffrement SSE-AES256, `BlockPublicAccess` à 4× `true`), récupérés au boot via `LabInstanceProfile` sous `set +x` (masqué des journaux console) et stockés en `/etc/padelbook/db.env` (`chmod 600`).
- **IMDSv2 obligatoire** (`http_tokens = "required"`) sur App ASG, NAT ASG et Bastion ; aucune clé `.pem` sur le Bastion grâce au SSH Agent Forwarding (`ssh -A`).

## 4. Supervision, Alarmes déclenchables & Notifications E-mail SNS (6 alarmes CloudWatch)

- Dashboard `padelbook` (6 graphes) + 6 alarmes (`padelbook-cibles-non-saines`, `padelbook-cpu-eleve`, `padelbook-nat-cpu-eleve`, `padelbook-base-espace-faible`, `padelbook-budget-estime`, `padelbook-erreurs-5xx`).
- Topic **Amazon SNS** `padelbook-alertes` avec abonnement e-mail configuré (`var.alert_email`) relié aux alarmes CloudWatch, aux notifications ASG (`EC2_INSTANCE_TERMINATE` / `EC2_INSTANCE_LAUNCH`) et aux événements RDS (`aws_db_event_subscription`).
- Déclenchement en direct lors des soutenances via `bash scripts/demo-alarme.sh nginx`, `bash scripts/demo-alarme.sh cpu` (`reset` pour rétablir) et `bash scripts/test-panne-bdd.sh panne`.
- Audit automatisé Boto3 : `python scripts/padelbook_ops.py audit`.
