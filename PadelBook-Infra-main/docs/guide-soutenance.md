# Guide complet de soutenance — PadelBook (25 minutes)

Ce guide couvre exactement les 4 scénarios obligatoires de validation (**15 min présentation + 10 min démonstration pratique**) sans dépassement de temps.

---

## 0. Préparation obligatoire 30 min avant l'épreuve

1. Ouvrir Git Bash dans `PadelBook-Infra-main` :
   ```bash
   cd /c/Users/HP/Downloads/PadelBook/PadelBook/PadelBook-Infra-main
   ```
2. Déployer l'infrastructure complète (si pas encore active) :
   ```bash
   bash scripts/apply.sh --wait
   ```
3. **Confirmer l'abonnement SNS par e-mail** : ouvrir `contact.baraketchaima@gmail.com`, ouvrir l'e-mail *AWS Notification - Subscription Confirmation* et cliquer sur **Confirm subscription**.
4. Vérifier que tout est vert avant d'entrer en salle :
   ```bash
   bash scripts/cfn-demo.sh validate
   python scripts/padelbook_ops.py audit
   ```
   *(Vérifier la ligne `Notification e-mail SNS confirmee` = `[OK]`.)*
5. Préparer à l'écran :
   - **Terminal Git Bash** (dans `PadelBook-Infra-main`)
   - **Console AWS** (onglets EC2, CloudFormation, RDS, CloudWatch)
   - **Navigateur sur `http://<alb_dns_name>`** + **Boîte mail `contact.baraketchaima@gmail.com`**

---

## 1. Présentation orale (15 minutes max — sans notes lues)

| Temps | Partie | Idées clés à dire naturellement |
|---|---|---|
| **0:00 – 3:30** | **Projet & App PadelBook** | Problème des désistements / doubles réservations ; solution PadelBook (paiement en ligne obligatoire `402`, verrou atomique MySQL `READ COMMITTED` + `SELECT ... FOR UPDATE`, matchmaking + rating, Admin KPI). |
| **3:30 – 7:30** | **Architecture AWS 3-tiers** | VPC 2 AZ (Public / App privé / Data privé), ALB (`/health`), App ASG (`2..3 t3.micro`), NAT ASG `t3.micro` (`-77 %` vs NAT Gateway), VPC Endpoint Gateway S3 (`0 $/h`), Bastion `/32` + SSH `-A`, RDS MySQL Multi-AZ Standby. |
| **7:30 – 11:30** | **IaC (Terraform + CloudFormation) & Sécurité** | Terraform modulaire (`reseau`, `donnees`, `stockage`, `supervision`) + état distant S3 verrouillé ; équivalent AWS CloudFormation ([`cloudformation/padelbook.yaml`](../cloudformation/padelbook.yaml)) ; SG durcis (`sg-db` 0 egress), IMDSv2, secrets `random_password` chiffrés AES-256 dans S3, audit `check-secrets.sh`. |
| **11:30 – 15:00** | **HA, Sauvegardes, Supervision & Coût** | Remplacement ASG EC2 + NAT, bascule RDS Multi-AZ, snapshots RDS, 3 groupes CloudWatch Logs + 6 alarmes + **notifications SNS e-mail**, coût maîtrisé (**~0,132 $/h** sur 50 $) + audit Boto3. |

---

## 2. Démonstration pratique pas à pas (10 minutes max)

> **Astuce timing :** Enchaîner **Scénario 1 -> Scénario 3 -> Scénario 4 -> Scénario 2** pour garder l'application active pendant les tests fonctionnels et de résilience, puis tout détruire proprement à la fin (Scénario 2).

### Scénario 1 — Déploiement Terraform + AWS CloudFormation (~2 min 30)

1. **Terraform (étapes complètes & vérification état) :**
   ```bash
   cd /c/Users/HP/Downloads/PadelBook/PadelBook/PadelBook-Infra-main/infra
   terraform init -reconfigure -backend-config=backend.hcl
   terraform validate
   terraform plan -var-file=env/dev.tfvars
   terraform output
   ```
   *(Montrer aussi `bash ../scripts/apply.sh --wait` qui automatise `init` -> `apply` -> `verifier.sh`.)*

2. **AWS CloudFormation (même processus, déploiement réel en ~35 s sans conflit) :**
   ```bash
   cd /c/Users/HP/Downloads/PadelBook/PadelBook/PadelBook-Infra-main
   bash scripts/cfn-demo.sh validate
   bash scripts/cfn-demo.sh deploy
   ```
   -> Montrer dans la console **CloudFormation -> `padelbook-cfn-demo` (`CREATE_COMPLETE`)** : VPC Multi-AZ, sous-réseaux, VPCE S3, Security Groups durcis, S3 chiffré, LogGroups et SNS. *(Montrer aussi que le même template supporte `DeployMode=complet` avec ALB + ASG + RDS Multi-AZ.)*

3. **Vérification des ressources déployées :**
   ```bash
   bash scripts/verifier.sh
   python scripts/padelbook_ops.py audit
   ```

---

### Scénario 3 — Workflow global de l'application & interactions (~2 min 30)

1. **Parcours Web sur `http://<alb_dns_name>` :**
   - Connexion joueur (`joueur@padelbook.tn` / `Joueur1234`), filtre terrain, code promo (`PADEL10`), paiement en ligne obligatoire, réservation et match communautaire.
   - Connexion Admin (`admin@padelbook.tn` + mot de passe lu depuis `s3://padelbook-app-<compte>/secrets/db.env`).
2. **Preuve des interactions Architecture (ALB -> App ASG -> RDS -> CloudWatch) :**
   ```bash
   bash scripts/test-api.sh
   bash scripts/charge-reservations.sh
   MSYS_NO_PATHCONV=1 aws logs tail /padelbook/api --since 10m --region us-east-1 | tail -n 10
   ```

---

### Scénario 4 — Résilience, Haute Disponibilité & Notifications E-mail (~3 min 30)

1. **Test 1 — Haute disponibilité EC2 (arrêt EC2 -> ASG -> remplacement + e-mail SNS) :**
   ```bash
   bash scripts/test-panne.sh
   ```
   - Montrer :
     - Le site reste **HTTP 200 continu** via le 2e serveur dans l'autre AZ.
     - L'ASG lance automatiquement une instance de remplacement (< 3 min).
     - Dans **`contact.baraketchaima@gmail.com`**, montrer la réception des **e-mails AWS Notifications** (`EC2_INSTANCE_TERMINATE` + `EC2_INSTANCE_LAUNCH` / alarme CloudWatch).

2. **Test 2 — Panne base de données -> alerte + e-mail -> restauration :**
   ```bash
   # Simule la coupure d'accès MySQL 3306 -> HTTP 500 -> Alarme CloudWatch 'padelbook-erreurs-5xx' -> e-mail SNS (~60-90s)
   bash scripts/test-panne-bdd.sh panne
   ```
   - Montrer l'alarme `padelbook-erreurs-5xx` passer en **`ALARM`** et **l'e-mail reçu**.
   - Démontrer ensuite le mécanisme de restauration RDS (bascule Multi-AZ ou restauration snapshot) :
     ```bash
     # Option rapide (bascule Multi-AZ + événement RDS SNS) :
     bash scripts/test-panne-bdd.sh failover
     # Ou restauration complète d'un snapshot vers padelbook-db-restore (~8 min, ou montrer snapshot prêt) :
     aws rds describe-db-snapshots --snapshot-type manual --region us-east-1 \
       --query "DBSnapshots[].[DBSnapshotIdentifier,SnapshotCreateTime,Status]" --output table
     bash scripts/restaurer.sh --create-now
     ```

---

### Scénario 2 — Destruction complète & vérification (~1 min 30)

1. **Suppression de la stack AWS CloudFormation :**
   ```bash
   bash scripts/cfn-demo.sh destroy
   ```
   -> Confirme `DELETE_COMPLETE` et 0 ressource CloudFormation restante.

2. **Destruction de l'infrastructure Terraform :**
   ```bash
   bash scripts/destroy.sh
   bash scripts/budget-status.sh
   ```
   -> Crée le snapshot manuel RDS de sauvegarde, détruit toutes les ressources Terraform (`terraform destroy`), puis prouve **0 EC2, 0 ALB, 0 RDS, 0 EBS orphelin (`0.00 $/h`)**.
