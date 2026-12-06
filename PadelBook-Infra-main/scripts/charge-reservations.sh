#!/usr/bin/env bash
# Demonstration : 50 reservations SIMULTANEES du meme creneau sur l'API reelle (/api/reservations).
# Resultat attendu : 1 reponse 201 et 49 reponses 409 (protection transactionnelle FOR UPDATE).
set -uo pipefail
cd "$(dirname "$0")/.."

if [ -n "${BASE_URL:-}" ]; then
  U="$BASE_URL"
else
  U="http://$(cd infra && terraform output -raw alb_dns_name | tr -d '\r')"
fi

EMAIL="load-$(date +%s)-$RANDOM@padelbook.tn"
REG=$(curl -s --max-time 15 -X POST -H "Content-Type: application/json" \
  -d "{\"first_name\":\"Load\",\"last_name\":\"Test\",\"email\":\"$EMAIL\",\"password\":\"LoadTest123!\"}" \
  "$U/api/auth/register")
TOKEN=$(echo "$REG" | sed -n 's/.*"access_token":"\([^"]*\)".*/\1/p')
[ -n "$TOKEN" ] || { echo "Impossible d'obtenir un JWT : $REG"; exit 1; }

JOUR="2031-$(printf '%02d' $((RANDOM % 12 + 1)))-$(printf '%02d' $((RANDOM % 28 + 1)))"
CORPS="{\"court_id\":2,\"date\":\"$JOUR\",\"start_time\":\"18:30\",\"duration_minutes\":90,\"payment\":{\"method\":\"online\",\"card_holder\":\"Load Test\",\"card_number\":\"4242424242424242\",\"expiry\":\"12/30\",\"cvc\":\"123\"}}"
DOSSIER="build/simultane.$$"
mkdir -p "$DOSSIER"

echo "== 50 reservations simultanees sur $U/api/reservations (terrain 2, $JOUR 18:30)"
for i in $(seq 1 50); do
  curl -s --max-time 30 -X POST \
    -H "Content-Type: application/json" \
    -H "Authorization: Bearer $TOKEN" \
    -d "$CORPS" "$U/api/reservations" \
    -o "$DOSSIER/corps$i" -w "%{http_code}\n" > "$DOSSIER/code$i" &
done
wait

echo "Reponses recues (code : nombre) :"
cat "$DOSSIER"/code* | tr -d '\r' | sort | uniq -c | awk '{print "  " $2 " : " $1}'
N201=$(cat "$DOSSIER"/code* | tr -d '\r' | grep -c "^201$" || true)
N409=$(cat "$DOSSIER"/code* | tr -d '\r' | grep -c "^409$" || true)

# Nettoyage : annulation des reservations creees (attendu : 1 seule)
PY="$(command -v python3 || command -v python || true)"
if [ -n "$PY" ]; then
  for F in "$DOSSIER"/corps*; do
    ID=$("$PY" -c "import json,sys; d=json.load(open(sys.argv[1])); print(d.get('id','') if 'court' in d else '')" "$F" 2>/dev/null || true)
    [ -n "$ID" ] && curl -s -o /dev/null -X DELETE -H "Authorization: Bearer $TOKEN" "$U/api/reservations/$ID"
  done
else
  ID=$(cat "$DOSSIER"/corps* | sed -n 's/.*"id":\([0-9]*\).*/\1/p' | head -n 1 || true)
  [ -n "$ID" ] && curl -s -o /dev/null -X DELETE -H "Authorization: Bearer $TOKEN" "$U/api/reservations/$ID"
fi
rm -rf "$DOSSIER"

echo
if [ "$N201" = "1" ] && [ "$N409" = "49" ]; then
  echo "RESULTAT : REUSSI (1 reservation acceptee, 49 refusees)."
else
  echo "RESULTAT : ECHEC (attendu : 1x 201 et 49x 409 ; obtenu : ${N201}x 201 et ${N409}x 409)."
  exit 1
fi
