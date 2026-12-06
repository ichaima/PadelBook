#!/usr/bin/env python3
"""Test de charge & surmenage HTTP reel sur l'API PadelBook (bibliotheque standard uniquement).

Usage :
  python scripts/charge.py URL_DE_BASE [requetes_par_seconde] [duree_en_secondes] [workers]
Exemple :
  python scripts/charge.py http://padelbook-alb-123.us-east-1.elb.amazonaws.com 80 300 40

Enregistre automatiquement un utilisateur de test pour obtenir un JWT, puis envoie un mix de
requetes reelles (/api/clubs, /api/matches, /api/courts/1/availability, /api/users/leaderboard)
et mesure : codes HTTP, taux d'erreurs 5xx (< 1 %), latences p50/p95/max et repartition par instance.
"""
import concurrent.futures
import json
import random
import sys
import threading
import time
import urllib.error
import urllib.request
from collections import Counter

if len(sys.argv) < 2:
    print("Usage: python scripts/charge.py URL_DE_BASE [rps] [duree_s] [workers]")
    sys.exit(1)

base = sys.argv[1].rstrip("/")
rps = int(sys.argv[2]) if len(sys.argv) > 2 else 60
duree = int(sys.argv[3]) if len(sys.argv) > 3 else 120
workers = int(sys.argv[4]) if len(sys.argv) > 4 else max(24, min(rps, 80))

# Creation d'un utilisateur temporaire pour tester les vrais endpoints authentifies Flask + RDS
token = None
try:
    email = f"stress-{int(time.time())}-{random.randint(1000,9999)}@padelbook.tn"
    payload = json.dumps({
        "first_name": "Stress",
        "last_name": "Tester",
        "email": email,
        "password": "StressPass123!",
    }).encode("utf-8")
    req = urllib.request.Request(
        f"{base}/api/auth/register",
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=15) as r:
        data = json.loads(r.read().decode("utf-8"))
        token = data.get("access_token")
except Exception as exc:
    print(f"Avertissement : creation JWT impossible ({exc}), test sur /api/health & / uniquement.")

if token:
    endpoints = [
        "/api/clubs",
        "/api/courts/1/availability?date=2030-06-15&duration_minutes=90",
        "/api/matches",
        "/api/users/leaderboard",
        "/api/health",
    ]
    headers = {"Authorization": f"Bearer {token}"}
else:
    endpoints = ["/api/health", "/"]
    headers = {}

codes = Counter()
instances = Counter()
latences = []
verrou = threading.Lock()


def requete(path):
    url = base + path
    debut = time.time()
    iid = None
    try:
        req = urllib.request.Request(url, headers=headers)
        with urllib.request.urlopen(req, timeout=12) as r:
            code = r.status
            iid = r.headers.get("X-Instance-Id")
            r.read()
    except urllib.error.HTTPError as e:
        code = e.code
        iid = e.headers.get("X-Instance-Id") if e.headers else None
    except Exception:
        code = 0
    ms = (time.time() - debut) * 1000
    with verrou:
        codes[code] += 1
        latences.append(ms)
        if iid:
            instances[iid] += 1


print(f"Test de charge API : {rps} req/s pendant {duree} s ({workers} workers) sur {base}")
print("Endpoints cibles : " + ", ".join(endpoints))
debut = time.time()
envoyees = 0
dernier_affichage = -1

with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as pool:
    futures = []
    while True:
        ecoule = time.time() - debut
        if ecoule >= duree:
            break
        cible = int(ecoule * rps)
        a_envoyer = cible - envoyees
        for _ in range(max(a_envoyer, 0)):
            path = endpoints[envoyees % len(endpoints)]
            futures.append(pool.submit(requete, path))
            envoyees += 1
        tranche = int(ecoule) // 15
        if tranche > dernier_affichage:
            dernier_affichage = tranche
            with verrou:
                fait = sum(codes.values())
                erreurs = sum(v for c, v in codes.items() if c == 0 or c >= 500)
                inst_str = ", ".join(f"{k}:{v}" for k, v in sorted(instances.items()))
            print(f"  {int(ecoule):3d}s : {envoyees} envoyees, {fait} terminees, {erreurs} erreurs | instances=[{inst_str}]")
        time.sleep(0.02)

total = sum(codes.values())
erreurs = sum(v for c, v in codes.items() if c == 0 or c >= 500)
taux = 100.0 * erreurs / total if total else 100.0
latences.sort()


def pct(p):
    return latences[min(int(len(latences) * p), len(latences) - 1)] if latences else 0


print()
print("Codes de reponse : " + ", ".join(f"{c if c else 'echec'} x{n}" for c, n in sorted(codes.items())))
if instances:
    print("Repartition ALB  : " + ", ".join(f"{k} ({n} req)" for k, n in sorted(instances.items())))
print(f"Requetes         : {total} en {duree} s ({total / max(duree, 1):.1f} req/s)")
print(f"Erreurs (5xx/0)  : {erreurs}, soit {taux:.2f} % (objectif < 1 %)")
print(f"Latence          : p50={pct(0.5):.0f} ms, p95={pct(0.95):.0f} ms, max={pct(1.0):.0f} ms")
print("RESULTAT : " + ("REUSSI" if taux < 1.0 else "ECHEC"))
sys.exit(0 if taux < 1.0 else 1)
