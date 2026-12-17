# POC Avantages Sportifs — Sport Data Solution

> Projet 12 du parcours **Data Engineer** d'OpenClassrooms : *Gérez un projet d'infrastructure de données*.

## Objectif du projet

Sport Data Solution souhaite encourager la pratique sportive de ses salariés grâce à deux avantages :

- **Une prime sportive** de 5 % du salaire brut annuel pour les salariés qui viennent au travail
  par un moyen de transport sportif : marche ou course (jusqu'à 15 km), vélo, trottinette ou équivalent (jusqu'à 25 km).
- **5 journées bien-être** pour les salariés ayant pratiqué au moins 15 activités sportives dans l'année.

Ce projet est une **preuve de concept (POC)** : il vérifie qu'il est possible de calculer ces avantages
automatiquement et de façon fiable, puis d'en mesurer l'impact financier.

Le projet :

- **charge les données RH et sportives** depuis les fichiers Excel, les nettoie et les stocke dans PostgreSQL ;
- **vérifie la cohérence des déclarations** de trajet en calculant la distance domicile-travail avec l'API Google Maps ;
- **simule 12 mois d'activités sportives**, à la manière d'une application de type Strava ;
- **reçoit les nouvelles activités en temps réel** et félicite le salarié sur Slack ;
- **calcule l'éligibilité et le coût des avantages**, avec des paramètres modifiables sans toucher au code ;
- **contrôle la qualité des données** avec Great Expectations ;
- **orchestre les traitements** avec Airflow ;
- **restitue les indicateurs** dans un rapport Power BI.

## Arborescence

```
.
├── dags/                          # DAG Airflow
│   ├── employees_pipeline.py      # Chargement des salariés + contrôles qualité (chaque nuit)
│   └── init_history.py            # Génération de l'historique + contrôles qualité (manuel)
├── data/raw/                      # Fichiers sources Excel (non versionnés)
├── docker/
│   ├── airflow.Dockerfile
│   └── consumers.Dockerfile
├── docs/
│   ├── architecture.png           # Schéma d'architecture
│   ├── rapport_powerbi.pdf        # Export du rapport Power BI
│   └── SALMON_Florent_presentation_122026.pdf  # Support de soutenance
├── sql/
│   ├── postgre_tables.sql         # Tables et paramètres
│   └── views.sql                  # Vues de calcul des avantages
├── src/
│   ├── db.py                      # Connexion PostgreSQL
│   ├── activities.py              # Règles de simulation des activités
│   ├── batch/
│   │   ├── extract.py             # Lecture des fichiers Excel
│   │   ├── transform.py           # Nettoyage et fusion
│   │   ├── distance.py            # Distances via Google Routes
│   │   ├── load.py                # Chargement en base
│   │   ├── pipeline.py            # ETL salariés complet
│   │   ├── generate_activities.py # Historique de 12 mois
│   │   └── quality.py             # Contrôles Great Expectations
│   └── streaming/
│       ├── common.py              # Connexion Redpanda et boucle de lecture
│       ├── producer.py            # Publication d'une activité
│       ├── consumer_db.py         # Enregistrement en base
│       └── consumer_slack.py      # Notification Slack
├── docker-compose.yml
├── requirements.txt               # Environnement local
├── requirements-airflow.txt       # Image Airflow
├── requirements-consumers.txt     # Image des consumers
└── .env.sample
```

## Stack technique

| Outil | Rôle |
|---|---|
| Python, pandas | Traitements batch |
| PostgreSQL | Stockage et calcul des avantages (vues SQL) |
| API Google Routes | Distance domicile-travail |
| Redpanda | Transport des activités en temps réel |
| Slack | Notification des activités |
| Great Expectations | Contrôles qualité |
| Airflow | Orchestration des traitements batch |
| Docker | Conteneurisation de l'ensemble des services |
| Power BI | Reporting |

## Architecture

![Architecture du projet](docs/architecture.png)

Le projet repose sur deux flux qui alimentent une même base PostgreSQL.

**Batch, orchestré par Airflow.** Chaque nuit, le DAG `employees_pipeline` lit les fichiers RH et sportifs,
les nettoie et calcule la distance domicile-travail via Google Routes. La distance n'est recalculée que si
l'adresse ou le moyen de transport change. Le DAG `init_history`, lancé manuellement, génère 12 mois
d'activités simulées.

**Temps réel, via Redpanda.** Chaque nouvelle activité est publiée dans le topic `activites`.
Deux consumers indépendants la lisent : l'un l'enregistre en base, l'autre envoie un message de félicitations sur Slack.

**Calcul des avantages.** Les règles métier sont des vues SQL (`v_prime`, `v_bien_etre`) qui s'appuient
sur la table `parametres`. Modifier un taux ou un seuil se fait donc sans toucher au code, et le reporting
est recalculé à la lecture.

**Qualité et suivi.** Chaque DAG se termine par des contrôles Great Expectations : une anomalie critique
fait échouer le DAG, une anomalie mineure est signalée dans les logs. L'exécution se suit dans Airflow,
les messages dans Redpanda Console.

## Résultats

Le rapport Power BI lit les vues SQL et ne fait aucun calcul métier : un paramètre modifié en base s'applique dès l'actualisation.

- **Synthèse** : coût global des avantages, éligibles et paramètres en vigueur.
- **Prime sportive** : éligibles, coût par BU, moyens de transport et déclarations à vérifier.
- **Bien-être** : éligibles, journées accordées et activités par sport et par mois.

Rapport complet : [docs/rapport_powerbi.pdf](docs/rapport_powerbi.pdf)

## Installation

### Prérequis

- Docker
- Git
- Python 3.12 ou supérieur
- Power BI Desktop
- Une clé API Google Maps (Routes API)
- Un webhook Slack

### 1. Récupérer le projet

```bash
git clone https://github.com/florentslmn/P12_poc_avantages_sportifs.git
cd P12_poc_avantages_sportifs
```

### 2. Configurer l'environnement

```bash
cp .env.sample .env
```

| Variable | Exemple |
|---|---|
| `GOOGLE_MAPS_API_KEY` | — |
| `POSTGRES_USER` | `p12_admin` |
| `POSTGRES_PASSWORD` | — |
| `POSTGRES_DB` | `sport_data` |
| `POSTGRES_HOST` | `localhost` |
| `POSTGRES_PORT` | `5433` |
| `SLACK_WEBHOOK_URL` | — |

### 3. Ajouter les fichiers sources

```
data/raw/Données+RH.xlsx
data/raw/Données+Sportive.xlsx
```

### 4. Initialiser la base de données

```bash
docker compose up -d postgres
docker exec -i p12_postgres psql -U p12_admin -d sport_data -c "CREATE DATABASE airflow;"
docker exec -i p12_postgres psql -U p12_admin -d sport_data < sql/postgre_tables.sql
docker exec -i p12_postgres psql -U p12_admin -d sport_data < sql/views.sql
```

### 5. Lancer les services

```bash
docker compose up -d --build
docker exec p12_redpanda rpk topic create activites
```

| Service | Adresse |
|---|---|
| Airflow | http://localhost:8081 |
| Redpanda Console | http://localhost:8080 |
| PostgreSQL | `localhost:5433` |

### 6. Charger les données

Dans Airflow :

1. Activer `employees_pipeline`.
2. Activer puis lancer `init_history`.

### 7. Environnement Python local

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 8. Tester le temps réel

```bash
python -m src.streaming.producer --salarie 56482
```