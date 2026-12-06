# Rapport d'incident : serveur declare sain avant la fin de l'installation

Session du 28/11/2026, environnement de test AWS (Learner Lab, us-east-1).

## Resume

Pendant un deploiement progressif, un serveur neuf etait declare sain par l'ALB avant que l'application soit installee. Des requetes ont recu des erreurs 404 et 405 de Nginx au lieu de la reponse de l'API.

## Impact

- Test de l'API pendant le deploiement : 4 verifications reussies sur 9.
- Erreurs 404 (GET /slots) et 405 (POST /bookings) pour une partie des requetes.
- Duree : tant que le serveur neuf installait l'application (environ 1 a 2 minutes apres sa mise en service).
- Aucune perte de donnees. Environnement de test, pas de joueurs reels.

## Detection

- `scripts/test-api.sh` lance pendant `scripts/deploy.sh` : plusieurs echecs 404 et 405.
- `scripts/verifier.sh` : un serveur affichait la nouvelle page de l'application, l'autre encore l'ancienne page de test.

## Cause

Le script de demarrage (`user_data`) creait d'abord une page de test Nginx avec `/health` qui repondait `ok` tout de suite. L'ALB declarait donc le serveur sain apres environ 2 minutes, alors que l'installation de Python, des librairies et de l'application n'etait pas finie.

## Correction

Dans `infra/modules/reseau/alb.tf` :
1. `/health` repond 503 tant que le fichier `/run/padelbook-pret` n'existe pas. Ce fichier est cree par le script de demarrage uniquement apres l'installation de l'application.
2. `health_check_grace_period` de l'Auto Scaling Group passe de 300 s a 420 s.

## Verification

- Apres correction, `scripts/deploy.sh` attend 304 s pour le premier serveur (au lieu de 126 s avant) : le serveur n'est compte sain qu'une fois l'application prete.
- Fin du deploiement : 2 serveurs `healthy` dans l'ALB. Les verifications GET (/health, /health/db, /slots valide, /slots invalide) sont reussies.
- Le test de creation (POST) a ete refuse en 409 car une reservation de test etait restee dans la base lors d'un test precedent. Ce n'est pas un defaut de l'application.
- A refaire a la prochaine reconstruction : `bash scripts/test-api.sh` doit afficher 9 reussis des le deploiement termine.

## Prevention et lecons

- Un serveur ne doit recevoir du trafic qu'une fois l'application prete : le controle de sante doit tester l'application, pas une page statique.
- Le temps de remplacement d'un serveur est desormais d'environ 5 minutes avec l'application installee, contre moins de 2 minutes pour une page de test.
- Amelioration possible : un test d'API qui utilise un creneau different a chaque execution, pour eviter les 409 dus a des donnees de test restantes.
