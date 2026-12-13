# Qualité de Vie

Monorepo de la plateforme d’analyse de la qualité de vie des quartiers en France. Le projet
contient le socle Next.js/FastAPI/PostGIS, le schéma géographique et la recherche d’adresses BAN.

## Prérequis

- Git
- Docker Desktop avec Docker Compose v2

Node.js et Python ne sont pas nécessaires sur l’hôte pour le démarrage avec Docker.

## Démarrage

Sous PowerShell:

```powershell
Copy-Item .env.example .env
docker compose up --build -d
docker compose ps
```

Avant le premier lancement, remplacez la valeur d’exemple de `POSTGRES_PASSWORD` dans `.env`
par un mot de passe local. Le fichier `.env` est ignoré par Git.

Services disponibles:

- Frontend: http://localhost:3000
- API: http://localhost:8000
- Documentation OpenAPI: http://localhost:8000/docs
- PostgreSQL/PostGIS: `localhost:5432`

## Vérifications

```powershell
Invoke-RestMethod http://localhost:8000/health
Invoke-WebRequest http://localhost:3000 -UseBasicParsing
docker compose exec api python -m app.db.healthcheck
docker compose exec api pytest /tests
```

Le healthcheck du service `api` appelle l’endpoint HTTP et exécute
`SELECT PostGIS_Version()` via SQLAlchemy et `asyncpg`. Un état `healthy` confirme donc que
l’API est joignable et que son environnement peut communiquer avec PostgreSQL/PostGIS.

Les tests de base de données vérifient les tables géographiques, les types et SRID PostGIS,
les clés étrangères, les index GiST, l’insertion d’un point et `ST_DWithin`.

## Géocodage BAN

La recherche utilise le service officiel de géocodage de la Géoplateforme associé à la BAN:

```text
https://data.geopf.fr/geocodage/search
```

Le backend transmet `q`, `index=address`, `limit` et `autocomplete=0` avec `httpx`. Il normalise
le GeoJSON fournisseur, applique un timeout, ne relance pas les réponses HTTP 429 et conserve
les recherches dans un cache mémoire à durée limitée. L’URL et les réglages sont configurables:

```dotenv
GEOCODING_API_URL=https://data.geopf.fr/geocodage/search
GEOCODING_TIMEOUT_SECONDS=5
GEOCODING_CACHE_TTL_SECONDS=300
GEOCODING_RESULT_LIMIT=5
```

Exemple de recherche:

```http
GET /api/v1/geocoding/search?q=10%20rue%20de%20Rivoli%20Paris
```

```json
{
	"results": [
		{
			"selection_id": "a878a55d-dd94-40da-815f-f053e0915c11",
			"ban_id": "10ee511a-2616-4186-948f-ab4ae0dffab4",
			"label": "10 Rue de Rivoli 75004 Paris",
			"house_number": "10",
			"street_name": "Rue de Rivoli",
			"postcode": "75004",
			"city": "Paris",
			"latitude": 48.8555,
			"longitude": 2.36041,
			"score": 0.9701581818181818
		}
	]
}
```

Le jeton `selection_id` référence temporairement un résultat validé côté serveur. Le frontend
ne peut donc pas fournir ses propres coordonnées lors de l’enregistrement:

```http
POST /api/v1/locations
Content-Type: application/json

{"selection_id":"a878a55d-dd94-40da-815f-f053e0915c11"}
```

PostGIS construit le point en EPSG:4326, le transforme en EPSG:2154, puis recherche la commune
et l’IRIS éventuels avec `ST_Covers`. Sans données administratives réelles, ces relations restent
simplement nulles. Voir aussi `docs/data-sources.md`.

Résolution géographique directe:

```http
GET /api/v1/geography/resolve?latitude=48.8555&longitude=2.36041
```

```json
{
	"region": {"code": "11", "name": "Île-de-France"},
	"department": {"code": "75", "name": "Paris"},
	"commune": {"insee_code": "75056", "name": "Paris"},
	"iris": {"code": "751041404", "name": "Saint-Gervais 4"}
}
```

Réponse observée avec les sources géographiques 2026 importées.

Tests sans accès Internet:

```powershell
docker compose exec api pytest /tests/api/test_geocoding.py /tests/api/test_locations.py
docker compose exec api pytest /tests/database/test_ban_location_persistence.py
```

Test optionnel du service officiel:

```powershell
docker compose exec -e RUN_LIVE_GEOCODING_TEST=1 api pytest /tests/api/test_geocoding.py -k official
```

## Schéma géographique local

Les migrations sont exécutées dans leur ordre numérique lors de la création d’un nouveau volume.
Pour appliquer la migration géographique à une base locale initialisée avant son ajout:

```powershell
Get-Content database/migrations/002_create_geographic_schema.sql -Raw |
	docker compose exec -T db sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB"'
Get-Content database/migrations/003_add_ban_id_to_locations.sql -Raw |
	docker compose exec -T db sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB"'
Get-Content database/migrations/004_add_geography_reference_years.sql -Raw |
	docker compose exec -T db sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB"'
```

Pour charger le petit jeu de données fictives de développement, clairement marqué `TEST`:

```powershell
docker compose exec db sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -f /seeds/001_test_geography.sql'
```

## Import géographique officiel

Le pipeline utilise GDAL/OGR dans un conteneur d’outillage séparé. Il télécharge et met en cache
ADMIN EXPRESS 2026 et Contours…IRIS 2026, valide les couches et champs, transforme vers
EPSG:2154, charge une table de staging, répare les géométries invalides avec `ST_MakeValid`,
effectue des upserts puis lance `ANALYZE`. Les rapports sont écrits dans `data/reports`.

Import complet, dans l’ordre des relations:

```powershell
docker compose --profile tools run --rm geography-import
```

Imports unitaires relançables:

```powershell
docker compose --profile tools run --rm geography-import python -m data.ingestion.geography.regions
docker compose --profile tools run --rm geography-import python -m data.ingestion.geography.departments
docker compose --profile tools run --rm geography-import python -m data.ingestion.geography.communes
docker compose --profile tools run --rm geography-import python -m data.ingestion.geography.iris
```

Pour utiliser une archive déjà téléchargée, montez-la sous `data/raw` puis définissez selon le
module `REGIONS_SOURCE_FILE`, `DEPARTMENTS_SOURCE_FILE`, `COMMUNES_SOURCE_FILE` ou
`IRIS_SOURCE_FILE` dans le conteneur. Les codes officiels portent les upserts, donc une seconde
exécution met à jour les mêmes entités sans doublon.

Contrôles après import:

```sql
SELECT 'regions' AS entity, COUNT(*) FROM regions
UNION ALL SELECT 'departments', COUNT(*) FROM departments
UNION ALL SELECT 'communes', COUNT(*) FROM communes
UNION ALL SELECT 'iris', COUNT(*) FROM iris;

SELECT 'regions' AS entity,
	   COUNT(*) FILTER (WHERE geometry IS NULL OR ST_IsEmpty(geometry)) AS missing,
	   COUNT(*) FILTER (WHERE geometry IS NOT NULL AND NOT ST_IsValid(geometry)) AS invalid
FROM regions
UNION ALL
SELECT 'departments',
	   COUNT(*) FILTER (WHERE geometry IS NULL OR ST_IsEmpty(geometry)),
	   COUNT(*) FILTER (WHERE geometry IS NOT NULL AND NOT ST_IsValid(geometry))
FROM departments
UNION ALL
SELECT 'communes',
	   COUNT(*) FILTER (WHERE geometry IS NULL OR ST_IsEmpty(geometry)),
	   COUNT(*) FILTER (WHERE geometry IS NOT NULL AND NOT ST_IsValid(geometry))
FROM communes
UNION ALL
SELECT 'iris',
	   COUNT(*) FILTER (WHERE geometry IS NULL OR ST_IsEmpty(geometry)),
	   COUNT(*) FILTER (WHERE geometry IS NOT NULL AND NOT ST_IsValid(geometry))
FROM iris;
```

Exécution via Docker:

```powershell
Get-Content data/scripts/verify_geography.sql -Raw |
	docker compose exec -T db sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB"'
docker compose exec api pytest /tests/api/test_geography.py /tests/database/test_geography_resolution.py /tests/data/test_geography_ingestion.py
```

Les sources, millésimes, formats, CRS, licences et l’état d’import sont détaillés dans
`docs/data-sources.md`. La métropole est traitée en EPSG:2154; les DROM restent explicitement
hors de ce premier lot car leurs projections locales exigent des imports territoriaux séparés.

## Import immobilier DVF+

Appliquer la migration à une base créée avant l’ajout du schéma immobilier:

```powershell
Get-Content database/migrations/006_create_property_market_schema.sql -Raw |
	docker compose exec -T db sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB"'
```

Placer l’archive officielle Île-de-France sous
`data/raw/DVF_PLUS_2026_1_CSV_R011_ED251.zip`, puis lancer:

```powershell
docker compose --profile tools run --rm property-market-import
```

Le pipeline refuse l’archive si sa taille, son SHA-1, son ZIP ou les colonnes attendues diffèrent
de la livraison vérifiée. Il charge les mutations dans une table interne, résout leurs IRIS avec
PostGIS et calcule uniquement des statistiques annuelles agrégées. Une seconde exécution met à
jour les mêmes mutations et les mêmes agrégats sans doublon logique. L’archive locale actuellement
présente est tronquée et ne doit pas être importée.

API publique agrégée:

```http
GET /api/v1/iris/751041404/property-market
GET /api/v1/locations/{location_id}/property-market
```

Les réponses contiennent les séries annuelles tous biens, appartements et maisons, ainsi que
l’évolution du prix médian et la répartition des ventes lorsque les deux catégories franchissent
le seuil de diffusion. Elles ne contiennent aucune mutation individuelle.

## Import des risques Géorisques

Le connecteur interroge l’API officielle GASPAR par code INSEE. Il importe les déclarations de
risques naturels et technologiques au niveau communal et reprend la géométrie officielle de la
commune déjà chargée dans PostGIS. Ces données indiquent qu’un risque est recensé dans la
commune; elles ne constituent ni un zonage d’aléa à la parcelle, ni un niveau d’exposition.

Par défaut, seules les communes associées à des adresses enregistrées sont traitées. Une liste
explicite peut être fournie sans déclencher de balayage national:

```powershell
docker compose --profile tools run --rm georisques-import `
	python -m data.ingestion.georisques.all --code-insee 75056 --refresh
```

Les réponses brutes sont mises en cache dans `data/raw/georisques`, les rapports sont écrits
dans `data/reports/georisques` et chaque exécution est auditée dans
`environmental_import_runs`. Une relance remplace transactionnellement les observations des
communes demandées et conserve une seule ligne par couple commune/code risque.

Contrôles après import:

```powershell
Get-Content data/scripts/verify_property_market.sql -Raw |
	docker compose exec -T db sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB"'
docker compose exec api pytest /tests/data/test_dvf_ingestion.py /tests/database/test_property_market_schema.py /tests/api/test_property_market.py
```

Import métropolitain exécuté le 31 août 2026 (UTC): 13 régions, 96 départements,
34 746 communes et 48 522 géométries IRIS/communes assimilées, toutes au millésime 2026.
Les contrôles finaux donnent zéro géométrie nulle, vide, invalide ou hors SRID 2154 et zéro
relation orpheline. Une recherche communale réelle utilise l’index GiST et s’exécute en moins
d’une milliseconde dans l’environnement local de validation.

## Services et proximité OpenStreetMap

Les équipements de proximité sont importés depuis OpenStreetMap au moyen d'une requête Overpass
limitée aux communes demandées. Ils couvrent les transports, l'éducation, la santé,
l'alimentation, les services publics et les loisirs. Les données ne sont disponibles dans
l'application qu'après un import réussi pour la commune concernée.

Pour importer une commune explicitement choisie:

```powershell
docker compose --profile tools run --rm amenities-import `
	python -m data.ingestion.amenities.osm.all --code-insee 75056 --refresh
```

Les variables `OSM_OVERPASS_URLS` (liste d'URLs séparées par des virgules),
`OSM_API_TIMEOUT_SECONDS` et `AMENITIES_COMMUNE_CODES` permettent de choisir les miroirs,
le délai et les communes. Les réponses brutes sont mises en cache dans
`data/raw/amenities/osm`, les rapports sont écrits dans `data/reports/amenities` et chaque
exécution, y compris un échec distant, est tracée dans `amenity_import_runs`.

API de proximité:

```http
GET /api/v1/amenities/resolve?latitude=48.8566&longitude=2.3522
GET /api/v1/amenities/nearby?latitude=48.8566&longitude=2.3522&radius_m=1000
GET /api/v1/locations/{location_id}/amenities
```

Les distances sont géodésiques, à vol d'oiseau. Le temps à pied est une estimation fondée sur
une vitesse configurée, et non sur un itinéraire. L'interface indique explicitement l'absence
d'équipements lorsqu'aucun import exploitable n'existe; elle ne déduit pas une absence réelle
de services sur le territoire.

## Avis des habitants

Les avis sont rattachés à l'IRIS, jamais à une adresse personnelle affichée. Les lectures publiques
ne renvoient que les témoignages publiés; les moyennes ne sont fournies qu'à partir de deux avis.
Voir `docs/reviews-and-moderation.md` pour les routes, les statuts et les limites actuelles.

Les publications et signalements nécessitent un compte. Le backend obtient toujours l'identité à
partir d'une session Bearer opaque; aucun `user_id` fourni par un client n'est accepté. Les avis
sont créés avec le statut `pending` et deviennent publics seulement après une action de modération
autorisée.

## Indicateurs INSEE à l’IRIS

Les observations sont normalisées dans deux tables:

- `indicator_definitions`: définition, catégorie, source, unité, année et version de calcul;
- `indicator_values`: valeur numérique ou textuelle, rattachement IRIS/commune/location,
	millésime, source et métadonnées de traçabilité.

Les données RP 2022 utilisent la géographie au 1er janvier 2024. Filosofi 2021 utilise la
géographie au 1er janvier 2022. Elles restent distinctes de la géographie applicative 2026.

Importer les quatre sources officielles:

```powershell
docker compose --profile tools run --rm geography-import python -m data.ingestion.insee.all
```

Imports unitaires idempotents:

```powershell
docker compose --profile tools run --rm geography-import python -m data.ingestion.insee.population
docker compose --profile tools run --rm geography-import python -m data.ingestion.insee.households
docker compose --profile tools run --rm geography-import python -m data.ingestion.insee.housing
docker compose --profile tools run --rm geography-import python -m data.ingestion.insee.filosofi
```

Les archives sont mises en cache dans `data/raw/insee` et ignorées par Git. Chaque import écrit
un rapport JSON dans `data/reports/insee`, utilise `COPY` vers une table temporaire puis applique
un upsert transactionnel. Les codes IRIS inconnus restent dans le rapport et ne sont jamais
rapprochés par leur nom.

API:

```http
GET /api/v1/iris/751041404/indicators
GET /api/v1/locations/42/indicators
```

La réponse regroupe les observations par `population`, `housing`, `households` et `income`.
Chaque valeur contient son unité, sa source, son année statistique et sa variable INSEE dans
`metadata`. Les marqueurs Filosofi confidentiels ou non diffusés deviennent `value: null` avec
une disponibilité explicite, jamais zéro.

Contrôles et tests:

```powershell
Get-Content data/scripts/verify_indicators.sql -Raw |
	docker compose exec -T db sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB"'
docker compose exec api pytest /tests
```

Les variables officielles et les formules sont détaillées dans `docs/indicators.md`; les URLs,
années et géographies sont consignées dans `docs/data-sources.md`.

Import exécuté le 1er septembre 2026: 48 définitions et 1 898 555 observations, sans doublon
logique. Les rapports conservent 798 codes RP et 501 codes Filosofi non rapprochés de la
géographie applicative 2026; aucune correspondance par nom ni estimation n’a été effectuée.

## Commandes utiles

```powershell
docker compose logs -f
docker compose down
docker compose down --volumes
```

Les migrations de `database/migrations` sont appliquées par PostgreSQL lors de l’initialisation
d’un nouveau volume. La commande avec `--volumes` supprime les données locales.

## Git et GitHub

Après installation de Git, initialisez le dépôt puis associez-le à un dépôt GitHub vide:

```powershell
git init
git add .
git commit -m "Initialise le socle technique"
git branch -M main
git remote add origin https://github.com/VOTRE_COMPTE/quality-life.git
git push -u origin main
```

## Organisation

- `apps/web`: application Next.js avec TypeScript strict et App Router
- `apps/api`: API FastAPI, configuration, accès base et domaines futurs
- `database`: migrations d’infrastructure et futurs seeds
- `data`: futurs pipelines d’ingestion et de traitement
- `infrastructure`: images Docker des applications
- `tests`: tests transverses du monorepo
- `docs`: documentation technique future