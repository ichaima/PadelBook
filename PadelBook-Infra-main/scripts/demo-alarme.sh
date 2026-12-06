#!/usr/bin/env bash
# Declenche une alarme CloudWatch pour la demonstration.
# Usage : bash scripts/demo-alarme.sh nginx   (alarme : serveur non sain)
#         bash scripts/demo-alarme.sh cpu     (alarme : CPU eleve)
set -euo pipefail
cd "$(dirname "$0")/.."
case "${1:-}" in
  nginx)
    bash scripts/ssh-app.sh un "sudo systemctl stop nginx"
    echo "nginx arrete sur 1 serveur."
    echo "CloudWatch > Alarms : 'padelbook-cibles-non-saines' passe en ALARM en 1 a 3 minutes."
    echo "L'ASG remplace ensuite ce serveur tout seul. Le site reste en ligne (l'autre serveur repond)."
    ;;
  cpu)
    bash scripts/ssh-app.sh tous "for i in 1 2; do nohup timeout 420 yes >/dev/null 2>&1 & done; sleep 1"
    echo "CPU a 100 % pendant 7 minutes sur tous les serveurs."
    echo "CloudWatch > Alarms : 'padelbook-cpu-eleve' passe en ALARM en 3 a 5 minutes."
    echo "L'ASG ajoute aussi un 3e serveur (politique CPU 60 %)."
    ;;
  *)
    echo "Usage : bash scripts/demo-alarme.sh nginx|cpu"
    exit 1
    ;;
esac