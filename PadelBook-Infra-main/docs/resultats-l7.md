# Resultats des epreuves L7

Toutes les mesures ont ete faites sur AWS (Learner Lab, us-east-1), infrastructure creee uniquement avec Terraform.

| Epreuve | Objectif | Resultat mesure |
|---|---|---|
| Remplacement d'un serveur en panne | moins de 8 min | 1 min 54 s |
| Reconstruction complete de l'infrastructure | moins de 25 min | 8 min 38 s |
| 50 reservations simultanees du meme creneau | 1 reussite (201) et 49 refus (409) | 1 x 201 et 49 x 409 |
| Charge de 50 requetes/s pendant 5 min | moins de 1 % d'erreurs | 0,02 % (14 999 requetes, mediane 11 ms, p95 23 ms) |
| Test de l'API (`scripts/test-api.sh`) | 9 verifications | 9 reussies sur des serveurs stables |
| Mise a jour sans coupure (`scripts/deploy.sh`) | site disponible pendant la mise a jour | environ 5 min par serveur (304 s mesure pour le premier) |

## Remarques

- La charge a ete lancee depuis l'instance NAT (`scripts/charge.py`), car Python n'est pas installe sur le PC.
- Pendant un premier deploiement, un serveur neuf etait declare sain avant la fin de l'installation de l'application (erreurs 404 et 405). Correction : `/health` repond 503 tant que l'application n'est pas prete, et le delai de demarrage de l'ASG passe a 420 s.
- Le Learner Lab interdit `StartInstanceRefresh` : la mise a jour se fait par remplacement progressif (voir `docs/securite.md`).
- Une reservation de test restee dans la base a fait echouer un test de creation (409). La base est detruite avec l'infrastructure, ce n'est donc pas un defaut de l'application.
