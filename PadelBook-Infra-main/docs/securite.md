# Sécurité de l'infrastructure PadelBook (L6-4)

Cette liste ne contient que des mesures présentes dans le code Terraform. Les limites connues sont listées à la fin.

## 1. Réseau

- **Trois niveaux** : ALB dans les sous-réseaux publics, serveurs applicatifs dans des sous-réseaux privés, base de données dans des sous-réseaux privés dédiés (réseau `data`).
- **Une seule entrée ouverte à Internet** : le port 80 de l'ALB. Toutes les autres règles `0.0.0.0/0` sont des sorties (`egress`).
- **SSH jamais ouvert à tout le monde** : l'accès SSH est limité aux adresses IP en `/32` de la variable `admin_cidrs`. Il passe par l'instance NAT, qui sert de point d'entrée (bastion).
- **Base de données isolée** : `publicly_accessible = false`, groupe de sécurité `sg-db` qui n'accepte le port 3306 que depuis `sg-app`.
- **Serveurs privés** : sans adresse IP publique, ils sortent vers Internet par la NAT (installation des paquets).

## 2. Données

- **RDS chiffrée** (`storage_encrypted = true`).
- **Sauvegardes** : sauvegarde automatique 1 jour, et un **snapshot manuel avant chaque destruction** (`destroy.sh`). Restauration testée en 8 min 42 s.
- **Bucket S3** de l'application : accès public bloqué (4 options `Block Public Access`), chiffrement côté serveur, versioning activé.
- **Mot de passe de la base** généré aléatoirement par Terraform (`random_password`), jamais écrit dans le code. Les serveurs le lisent au démarrage depuis le bucket S3, avec le rôle IAM du Learner Lab (`LabInstanceProfile`). Le script de démarrage désactive l'affichage des commandes (`set +x`) pendant qu'il manipule ce secret.

## 3. Serveurs

- **IMDSv2 obligatoire** (`http_tokens = "required"`) sur les serveurs applicatifs et sur la NAT : protège contre le vol d'identifiants via les métadonnées de l'instance.
- Aucun accès SSH par mot de passe : connexion par clé uniquement (fichier `.pem` gardé **hors du dépôt**).

## 4. Dépôt Git et Terraform

- **Aucun secret dans Git** : `.gitignore` exclut `*.tfstate`, `backend.hcl`, `*.pem`, `encryption.json`, `*.log`. Aucun identifiant AWS n'est commité.
- **État Terraform distant** dans S3, avec verrouillage (`use_lockfile = true`) pour éviter deux `apply` en même temps.
- **Tags** sur toutes les ressources (`Projet`, `Groupe`, `Environnement`, `Responsable`, `GéréPar`).
- **Infrastructure uniquement par code** (IaC), relue par Pull Request.

## 5. Supervision

- Dashboard CloudWatch, 3 alarmes (cibles non saines, CPU élevé, espace disque de la base faible), logs nginx envoyés dans CloudWatch (conservés 7 jours).

## 6. Limites connues et améliorations possibles

| Limite | Pourquoi | Amélioration |
|---|---|---|
| Site en **HTTP** (port 80), pas de HTTPS | pas de nom de domaine ni de certificat dans le Learner Lab | certificat ACM + écouteur 443 sur l'ALB |
| Rôle IAM unique et large (`LabRole`) | imposé par le Learner Lab | un rôle par composant, avec les droits minimum |
| Secret de la base stocké dans un objet S3 | Secrets Manager restreint dans le Learner Lab | AWS Secrets Manager, avec rotation |
| Mot de passe aussi présent dans l'état Terraform | comportement normal de Terraform | état chiffré et accès restreint (déjà en S3) |
| Règles de sortie ouvertes (`egress` vers tout) | simplicité | limiter aux destinations utiles |
| Base RDS en une seule zone | coût | `multi_az = true` en production |
| Bucket S3 non détruit par `terraform destroy` | contournement des restrictions du Learner Lab | à supprimer à la main en fin de projet |
## Limite du Learner Lab : mise a jour des serveurs

L'action `autoscaling:StartInstanceRefresh` est interdite par le Learner Lab (erreur AccessDenied).
Nous avons donc remplace l'Instance Refresh par un script, `scripts/deploy.sh`, qui remplace les serveurs un par un :
1. il termine un serveur ;
2. il attend que les autres serveurs soient sains dans l'ALB ;
3. il passe au serveur suivant.

Le site reste disponible pendant toute la mise a jour. Avec un compte AWS standard, on utiliserait l'Instance Refresh.
