#  PadelBook

**Plateforme de réservation de terrains de padel et de mise en relation entre joueurs.**

PadelBook permet aux joueurs de réserver des terrains, de rejoindre des matchs et d'échanger avec d'autres passionnés de padel.

Le projet comprend une application web développée avec Flask et JavaScript, ainsi qu'une infrastructure déployée sur AWS à l'aide de Terraform.

## Aperçu

![Page d'accueil](docs/screenshots/home.png)

| Réservation | Matchmaking |
|---|---|
| ![Booking](docs/screenshots/booking.png) | ![Matchmaking](docs/screenshots/matchmaking.png) |

| Classement | Espace joueur |
|---|---|
| ![Leaderboard](docs/screenshots/leaderboard.png) | ![Dashboard](docs/screenshots/player-dashboard.png) |

![Espace administrateur](docs/screenshots/admin-dashboard.png)

## Fonctionnalités

**Espace joueur**
- Inscription et connexion.
- Consultation des clubs et terrains.
- Réservation et annulation de créneaux.
- Paiement simulé par carte bancaire.
- Création et participation aux matchs.
- Acceptation ou refus des demandes de participation.
- Notifications et chat entre joueurs.
- Évaluation des joueurs et classement.

**Espace administrateur**
- Tableau de bord et statistiques.
- Gestion des clubs et des terrains.
- Gestion des réservations et des paiements.
- Gestion des utilisateurs.

## Technologies

| Composant | Technologies |
|---|---|
| Backend | Python, Flask |
| Frontend | HTML, CSS, JavaScript |
| Base de données | MySQL, SQLite |
| Infrastructure | AWS, Terraform |
| Serveur web | Nginx, Gunicorn |
| Tests | Pytest |

## Architecture AWS

L'application est déployée sur AWS avec une architecture répartie sur deux zones de disponibilité.

```mermaid
flowchart TB
    U[Internet] --> ALB[Application Load Balancer]

    subgraph AWS[AWS - VPC]
        ALB --> EC2[Auto Scaling Group - EC2]
        EC2 --> RDS[(RDS MySQL Multi-AZ)]
        EC2 --> S3[S3]
        EC2 --> CW[CloudWatch]
        B[Bastion] --> EC2
    end
```

L'infrastructure utilise notamment :
- VPC et sous-réseaux publics et privés.
- Application Load Balancer.
- EC2 et Auto Scaling.
- Amazon RDS Multi-AZ.
- Amazon S3 et CloudWatch.
- Terraform pour la création des ressources.

## Installation en local

**Prérequis :** Python 3.12 ou supérieur.

### Backend

```bash
cd PadelBook-Backend/backend

python -m venv .venv
source .venv/bin/activate

pip install -r requirements.txt

mkdir -p instance
export DATABASE_URL="sqlite:///$PWD/instance/padelbook_local.db"

python -m flask --app run.py db upgrade
python -m flask --app run.py seed
python run.py
```

API : `http://127.0.0.1:5000`

### Frontend

Dans un deuxième terminal :

```bash
cd PadelBook-Frontend
python -m http.server 5500
```

Application : `http://127.0.0.1:5500`

## Tests

Pour lancer les tests du backend :

```bash
cd PadelBook-Backend/backend
python -m pytest -v
```

## Déploiement AWS

Le dossier `PadelBook-Infra-main` contient les fichiers Terraform et les scripts nécessaires au déploiement.

Pour déployer l'infrastructure :

```bash
cd PadelBook-Infra-main
bash scripts/apply.sh --wait
```

Pour supprimer les ressources AWS à la fin de la session :

```bash
bash scripts/destroy.sh
```

Le projet utilise AWS Academy Learner Lab, qui dispose d'un budget limité.

## Limites

- Le paiement est simulé : aucun prestataire bancaire réel n'est intégré.
- L'application utilise HTTP, sans HTTPS pour le moment.
- Les tests automatisés concernent principalement le backend.

## Équipe

Projet réalisé dans le cadre de notre formation à TEK-UP.

- [Chaima Baraket](https://github.com/ichaima)
- [Molka Hdhili](https://github.com/molka-hdhili)
- [Maram Haggui](https://github.com/maramHaggui)

---

