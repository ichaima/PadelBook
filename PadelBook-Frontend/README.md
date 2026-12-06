# PadelBook — Frontend

Frontend HTML5 / CSS3 / JavaScript Vanilla connecté à l'API REST Flask (`/api`).

## Démarrage local

1. Démarrer d'abord le backend Flask sur `http://127.0.0.1:5000`.
2. Servir le dossier `PadelBook-Frontend` sur un port autorisé par CORS (`5500`, `3000` ou `8080`), par exemple :

```powershell
cd PadelBook-Frontend
python -m http.server 5500
```

3. Ouvrir `http://127.0.0.1:5500/index.html` dans le navigateur.

## Configuration API

Dans `js/config/api.config.js` :
- `API_BASE_URL`: `"http://127.0.0.1:5000/api"`
- `USE_MOCK_DATA`: `false`

## Fonctionnalités intégrées

- Authentification JWT (`access_token` + `refresh_token`, déconnexion avec révocation, protection des routes par rôle `player` / `admin`).
- Espace joueur : tableau de bord, liste des clubs & filtres, fiche club & disponibilités temps réel, création/annulation de réservations, paiement sur place, matchs ouverts (créer, rejoindre, quitter), profil, changement de mot de passe et notifications.
- Espace administrateur : vue d'ensemble (KPIs, graphique d'activité, répartition des paiements), gestion des utilisateurs, gestion des terrains, gestion des réservations (+ export CSV) et gestion des paiements (encaissement, remboursement, export CSV).
