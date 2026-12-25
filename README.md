# AGL, gestion d'académie

Application web pour gérer les collèges d'une académie : classes, comptes, emploi du temps, notes, appel et cours.

**Essayer en ligne : <https://agl-gestion-academie.onrender.com>** (l'hébergement gratuit se met en veille, la première ouverture peut prendre une minute).

Dans la démonstration, l'académie et toutes les personnes sont fictives.

![Accueil d'un élève, présenté comme une copie corrigée avec sa moyenne](docs/captures/eleve.png)

## Trois espaces

**Élève** : moyenne générale, notes par matière, absences, cours, exercices à rendre et emploi du temps.

**Enseignant** : carnet de notes modifiable comme un tableur, appel, publication de cours, et statistiques du département pour les responsables.

**Administration** : classes, élèves, enseignants, matières, salles et emploi du temps, avec la liste de ce qui reste à régler.

| Carnet de notes | Emploi du temps |
| --- | --- |
| ![Carnet de notes d'une classe](docs/captures/carnet.png) | ![Semaine d'un élève](docs/captures/semaine.png) |

## Points techniques

- **Droits par rôle**, vérifiés sur le serveur à chaque page. Un enseignant n'accède qu'à ses matières.
- **Académies étanches** : chaque requête est limitée à l'académie de l'utilisateur.
- **Conflits d'horaire** détectés pour la salle, la classe et l'enseignant.
- **Moyennes pondérées** par les coefficients des évaluations et des matières.
- **Comptes** : mots de passe hachés, mot de passe provisoire affiché une seule fois.
- **Démonstration isolée** : chaque visiteur reçoit sa propre académie. Celles de plus de 24 heures sont effacées à l'arrivée du visiteur suivant.

## Lancer le projet

Prérequis : Python 3.12 ou plus récent. Sous Windows (PowerShell) :

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
python manage.py migrate
python manage.py runserver
```

Le site s'ouvre sur http://127.0.0.1:8000.

Tests : `python manage.py test`

Pour un usage réel, mettre `MODE_DEMO=0` dans `.env`, puis créer l'académie et son premier compte :

```powershell
python manage.py creer_academie "Académie d'Abidjan" admin
```

## Configuration

| Variable | Rôle |
| --- | --- |
| `SECRET_KEY` | Obligatoire si `DEBUG` est désactivé |
| `DEBUG` | `1` en développement seulement |
| `MODE_DEMO` | `1` pour la démonstration (par défaut), `0` pour un usage réel |
| `ALLOWED_HOSTS` | Domaines autorisés, séparés par des virgules |
| `DATABASE_URL` | Facultatif, SQLite par défaut (autre base : installer aussi son pilote) |

`render.yaml` configure un hébergement gratuit sur Render : **New > Blueprint**, puis choisir ce dépôt.

## Origine et crédits

AGL est au départ un projet réalisé en équipe dans le cadre de nos études. Le dépôt d'origine est celui d'[Aymeric (aymeric-nzore)](https://github.com/aymeric-nzore/AGL).

Cette version est une reprise par Jean-Eudes Aka, avec l'accord d'Aymeric. L'idée, les trois espaces et l'essentiel du modèle de données viennent du projet d'équipe. L'authentification, les droits, le carnet, l'appel, l'emploi du temps, l'interface et les tests ont été réécrits.

Technologies : Django, HTML, CSS et JavaScript sans framework. Police : Andika (licence OFL).
