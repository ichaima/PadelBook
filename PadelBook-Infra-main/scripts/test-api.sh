#!/usr/bin/env bash
# Teste les endpoints reels de l'application PadelBook via l'ALB (frontend, sante, auth JWT, clubs, matchs, profils, notifications).
set -uo pipefail
cd "$(dirname "$0")/.."

if [ -n "${BASE_URL:-}" ]; then
  U="$BASE_URL"
else
  U="http://$(cd infra && terraform output -raw alb_dns_name | tr -d '\r')"
fi
OK=0; KO=0

code() { curl -s -o /dev/null -w "%{http_code}" --max-time 10 "$@"; }
verifier() {
  if [ "$2" = "$3" ]; then echo "  OK     $1 -> $3"; OK=$((OK+1))
  else echo "  ECHEC  $1 : attendu $2, obtenu $3"; KO=$((KO+1)); fi
}

echo "== Test de l'application PadelBook : $U"
verifier "GET / (frontend index.html)" 200 "$(code "$U/")"
verifier "GET /health (ALB health check)" 200 "$(code "$U/health")"
verifier "GET /api/health (Flask API)" 200 "$(code "$U/api/health")"
verifier "GET /api/clubs (sans JWT -> 401)" 401 "$(code "$U/api/clubs")"

TEST_EMAIL="smoke-$(date +%s)-$RANDOM@padelbook.tn"
REG_BODY='{"first_name":"Test","last_name":"Smoke","email":"'$TEST_EMAIL'","password":"SmokePass123!"}'
REG_RES=$(curl -s --max-time 10 -X POST -H "Content-Type: application/json" -d "$REG_BODY" "$U/api/auth/register" -w " HTTP%{http_code}")
verifier "POST /api/auth/register" 201 "${REG_RES##*HTTP}"

TOKEN=$(echo "${REG_RES% HTTP*}" | sed -n 's/.*"access_token":"\([^"]*\)".*/\1/p')
if [ -n "$TOKEN" ]; then
  verifier "GET /api/auth/me (avec JWT)" 200 "$(code -H "Authorization: Bearer $TOKEN" "$U/api/auth/me")"
  verifier "GET /api/users/me (profil + stats)" 200 "$(code -H "Authorization: Bearer $TOKEN" "$U/api/users/me")"
  verifier "GET /api/clubs (avec JWT)" 200 "$(code -H "Authorization: Bearer $TOKEN" "$U/api/clubs")"
  verifier "GET /api/courts (avec JWT)" 200 "$(code -H "Authorization: Bearer $TOKEN" "$U/api/courts")"
  verifier "GET /api/matches (avec JWT)" 200 "$(code -H "Authorization: Bearer $TOKEN" "$U/api/matches")"
  verifier "GET /api/users/leaderboard (avec JWT)" 200 "$(code -H "Authorization: Bearer $TOKEN" "$U/api/users/leaderboard")"
  verifier "GET /api/notifications (avec JWT)" 200 "$(code -H "Authorization: Bearer $TOKEN" "$U/api/notifications")"
  verifier "POST /api/payments/validate-promo (PADEL10)" 200 "$(code -X POST -H "Content-Type: application/json" -H "Authorization: Bearer $TOKEN" -d '{"code":"PADEL10","amount":60}' "$U/api/payments/validate-promo")"
  verifier "POST /api/reservations sans paiement -> 402" 402 "$(code -X POST -H "Content-Type: application/json" -H "Authorization: Bearer $TOKEN" -d '{"court_id":1,"date":"2030-06-01","start_time":"10:00","duration_minutes":60}' "$U/api/reservations")"
  verifier "POST /api/auth/logout" 200 "$(code -X POST -H "Authorization: Bearer $TOKEN" "$U/api/auth/logout")"
  verifier "GET /api/auth/me (token revoque -> 401)" 401 "$(code -H "Authorization: Bearer $TOKEN" "$U/api/auth/me")"
else
  echo "  ECHEC  jeton JWT absent dans la reponse /api/auth/register"
  KO=$((KO+1))
fi

echo
echo "Resultat : $OK reussis, $KO en echec."
[ "$KO" = "0" ]
