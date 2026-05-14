# Systeme de gestion des plans de cours

Prototype full stack Django pour creer, mettre a jour, approuver, exporter et interroger les plans de cours.

## Pile

- Django 5.2 LTS
- PostgreSQL en production, SQLite possible en developpement
- Django Admin pour la gestion administrative
- openpyxl pour Excel
- ReportLab pour les PDF
- Docker Compose pour la production

## Demarrage local

```powershell
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py seed_demo
.\.venv\Scripts\python.exe manage.py runserver 127.0.0.1:8000
```

Comptes demo:

- admin / Admin123!ChangeMe
- enseignant / Demo123!ChangeMe

## Fonctions incluses

- Creation de plans de cours a partir de gabarits
- Validation des sections et du total des evaluations a 100 %
- Versionnage complet du contenu
- Journal d'audit des changements
- Workflow d'approbation sequentiel
- Signature finale et verrouillage de la version approuvee
- Export Excel des plans filtres
- Import Excel de cours
- Mise a jour batch de la clause IA generative
- Generation PDF officielle

## Gabarit analyse

Le fichier `C:\LaSalle\Winter2026\TT4\420TT4ASPC_Tendances_technologiques.pdf` a ete extrait et analyse.
La synthese se trouve dans `docs/analyse_gabarit_lasalle.md`.

## Production

```powershell
Copy-Item .env.production.example .env.production
docker compose -f docker-compose.prod.yml --env-file .env.production up -d --build
```

Sur le poste local actuel, Nginx expose l'application sur `http://127.0.0.1:8088`.

Avant une vraie production publique, changer `SECRET_KEY`, le mot de passe PostgreSQL, `ALLOWED_HOSTS`, `CSRF_TRUSTED_ORIGINS`, activer HTTPS et planifier les sauvegardes de la base.

Commandes utiles:

```powershell
docker compose -f docker-compose.prod.yml --env-file .env.production ps
docker compose -f docker-compose.prod.yml --env-file .env.production logs -f web
docker compose -f docker-compose.prod.yml --env-file .env.production exec web python manage.py seed_demo
docker compose -f docker-compose.prod.yml --env-file .env.production down
```
