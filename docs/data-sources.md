# Sources de données

## Base Adresse Nationale

La Base Adresse Nationale (BAN) est la source officielle utilisée par la plateforme pour les
adresses françaises. Les recherches passent exclusivement par le service de géocodage de la
Géoplateforme opéré par l’IGN:

- Documentation: https://cartes.gouv.fr/aide/fr/guides-utilisateur/utiliser-les-services-de-la-geoplateforme/geocodage/
- OpenAPI: https://data.geopf.fr/geocodage/openapi
- Géocodage direct: https://data.geopf.fr/geocodage/search

L’application interroge uniquement l’index `address`, avec les paramètres `q`, `limit` et
`autocomplete`. Elle ne fait aucun appel à l’ancien service `api-adresse.data.gouv.fr`.

Le service officiel annonce une limite de 50 requêtes par seconde et par adresse IP. Cette
application ne lance une recherche qu’après soumission explicite, limite le nombre de résultats
et conserve temporairement les réponses dans un cache en mémoire.

Les coordonnées reçues sont en longitude/latitude (EPSG:4326). Lors de l’enregistrement,
PostGIS construit le Point en 4326 puis le transforme avec `ST_Transform` vers le SRID 2154.

## Limites administratives

| Champ | Valeur |
| --- | --- |
| Nom | ADMIN EXPRESS 4.0 |
| Organisme | IGN / Géoplateforme |
| Fiche | https://cartes.gouv.fr/rechercher-une-donnee/dataset/IGNF_ADMIN-EXPRESS |
| Ressource | https://data.geopf.fr/telechargement/resource/ADMIN-EXPRESS/ADMIN-EXPRESS_4-0__GPKG_LAMB93_FXX_2026-08-25 |
| Millésime utilisé | COG 2026, extraction du 25 août 2026 |
| Format | GeoPackage distribué dans une archive 7z |
| Archive | 244 884 509 octets, MD5 `6c4af34271288239b66930f0b4a6a090` |
| Territoire | France métropolitaine (FXX) |
| CRS source et cible | EPSG:2154, RGF93 / Lambert-93 |
| Licence | Licence ouverte Etalab 2.0 |
| Date d’import | 31 août 2026 (UTC) |
| Volumes importés | 13 régions, 96 départements, 34 746 communes |

Cette ressource fournit les codes et géométries des régions, départements et communes. Le
pipeline résout le lien binaire depuis le flux Atom officiel au moment de l’exécution et conserve
l’archive dans `data/raw`.

## Limites IRIS

| Champ | Valeur |
| --- | --- |
| Nom | Contours…IRIS 3.0 |
| Organisme | Coédition INSEE et IGN, diffusion Géoplateforme |
| Référence INSEE | https://www.insee.fr/fr/information/2017372 |
| Table IRIS 2026 | https://www.insee.fr/fr/statistiques/fichier/7708995/reference_IRIS_geo2026.zip |
| Ressource géométrique | https://data.geopf.fr/telechargement/resource/CONTOURS-IRIS/CONTOURS-IRIS_3-0__GPKG_LAMB93_FXX_2026-01-01 |
| Millésime utilisé | Géographie au 1er janvier 2026 |
| Format | GeoPackage distribué par la Géoplateforme |
| Archive | 42 269 590 octets, MD5 `0462dcf1de71cca15c5de7466ad7602d` |
| Territoire | France métropolitaine (FXX) |
| CRS source et cible | EPSG:2154, RGF93 / Lambert-93 |
| Licence | Licence ouverte Etalab 2.0 |
| Date d’import | 31 août 2026 (UTC) |
| Volume importé | 48 522 géométries IRIS ou communales assimilées |

L’INSEE définit les IRIS et renvoie officiellement vers les fonds de carte diffusés par l’IGN.
La table de référence INSEE documente le millésime et les appartenances; les géométries utilisées
ici viennent de la coédition Contours…IRIS.

Les DROM sont publiés dans des CRS locaux distincts (par exemple EPSG:2972 pour la Guyane et
EPSG:2975 pour La Réunion). Ils ne sont pas inclus dans le premier lot Lambert-93 métropolitain.
Ils devront être importés par lots territoriaux explicites afin de ne pas leur appliquer abusivement
EPSG:2154.

Lors de l’import métropolitain, 1 570 objets IRIS portaient un code communal ne correspondant pas
directement à la couche `commune` ADMIN EXPRESS, notamment pour les arrondissements municipaux.
Le pipeline privilégie le code exact puis rattache ces objets par `ST_Covers` sur leur point
intérieur. Le contrôle final compte 48 522 IRIS rattachés, zéro orphelin et zéro géométrie
nulle, vide, invalide ou dans un mauvais SRID.

Le millésime géographique est stocké dans `reference_year`. Il ne représente jamais le millésime
d’une future donnée statistique; ces deux dates resteront indépendantes.

## Risques communaux — Géorisques GASPAR

| Champ | Valeur |
| --- | --- |
| Organisme | Ministère de la Transition écologique, Géorisques |
| API vérifiée | https://www.georisques.gouv.fr/api/v1/gaspar/risques |
| Paramètre utilisé | `code_insee` |
| Unité géographique | Commune |
| Contenu importé | Code et libellé officiels des risques GASPAR, zone de sismicité lorsqu’elle est fournie |
| Géométrie | Limite communale ADMIN EXPRESS déjà importée, EPSG:2154 |
| Licence enregistrée | Licence Ouverte Etalab 2.0 |
| Vérification réelle | 4 septembre 2026, commune 75056 |
| Résultat vérifié | 2 risques: inondation et transport de marchandises dangereuses |

L’API renvoie `data[].risques_detail[]`, `code_insee` et `libelle_commune`; elle ne renvoie pas
de géométrie d’aléa, de distance, de probabilité ni de score. Le pipeline conserve donc la portée
`commune` dans les métadonnées et utilise `official_commune_declaration` comme méthode. La
présence d’une observation signifie uniquement que le risque est recensé pour la commune. Elle
ne doit pas être présentée comme la preuve qu’une adresse ou une parcelle se trouve dans une zone
d’aléa.

Les téléchargements sont limités aux communes explicitement demandées ou associées à une
adresse enregistrée. Les réponses JSON sont conservées pour la traçabilité. Le parseur refuse
les communes inattendues, les doublons de code risque, les familles de risque inconnues et les
réponses dont le contrat est invalide. Deux exécutions réelles sur Paris ont laissé exactement
deux observations et produit deux audits réussis.

## Services et proximité — OpenStreetMap via Overpass

| Champ | Valeur |
| --- | --- |
| Source | OpenStreetMap, interrogé via une instance Overpass configurable |
| Licence et attribution | Open Database License (ODbL) 1.0, © OpenStreetMap contributors |
| Portée d'import | Une ou plusieurs communes INSEE explicitement demandées |
| Géométrie | Points EPSG:4326 transformés et stockés en EPSG:2154 |
| Catégories | Transport, éducation, santé, alimentation, services publics, loisirs |
| Fraîcheur | Date de l'import dans `reference_date`; horodatage OSM conservé lorsqu'il est fourni |
| Audit | `amenity_import_runs` et rapport JSON dans `data/reports/amenities` |

La requête Overpass sélectionne les objets `amenity`, `shop`, `leisure`, les arrêts de bus et les
objets ferroviaires dans la limite administrative portant le code `ref:INSEE` demandé. Seuls les
types explicitement classés par le pipeline sont publiés; un objet non classé, dupliqué ou sans
coordonnée est rejeté. Les sources et identifiants OSM sont conservés afin qu'une relance mette à
jour les mêmes objets sans doublon logique.

La disponibilité est territoriale: une réponse vide ou l'absence d'import ne démontre pas qu'il
n'existe aucun équipement, seulement qu'aucune donnée exploitable n'a été chargée dans le rayon.
Les distances sont à vol d'oiseau. Les minutes de marche affichées sont une estimation à vitesse
constante et ne représentent pas un calcul d'itinéraire ni l'accessibilité réelle.

Imports réels réalisés (communes des adresses enregistrées) :

| Commune | Code INSEE | Date (UTC) | Équipements chargés |
| --- | --- | --- | --- |
| Éragny-sur-Oise | 95218 | 12 octobre 2026 | 177 |
| Sète | 34301 | 15 novembre 2026 | 2 184 |
| Compiègne | 60159 | 15 novembre 2026 | 1 062 |
| Paris | 75056 | 13 décembre 2026 | 30 321 |

Les stations de métro sont étiquetées dans OSM comme stations ferroviaires (`railway=station`
avec `station=subway`) ; elles sont classées « métro » et non « gare / train » depuis l'import
de Paris du 13 décembre 2026.

Aucune autre commune n'est couverte. Une valeur optionnelle OSM plus longue que sa colonne (par
exemple plusieurs codes postaux ou téléphones séparés par `;`) est écartée et l'objet est conservé
sans elle; auparavant, une seule valeur de ce type faisait échouer tout l'import d'une commune,
comme ce fut le cas pour Paris lors d'une première tentative. Les échecs restent tracés dans
`amenity_import_runs`.

## Recensement de la population 2022 — Population

| Champ | Valeur |
| --- | --- |
| Organisme | INSEE |
| Page officielle | https://www.insee.fr/fr/statistiques/8647014 |
| Fichier CSV | https://www.insee.fr/fr/statistiques/fichier/8647014/base-ic-evol-struct-pop-2022_csv.zip |
| Année statistique | 2022 |
| Géographie de diffusion | 1er janvier 2024 |
| Format | ZIP contenant CSV UTF-8 séparé par `;` et dictionnaire `meta_*.CSV` |
| Date de publication | 16 octobre 2025 |
| Date d’import | 1er septembre 2026 |
| Résultat | 49 276 lignes lues, 48 478 rapprochées, 798 non rapprochées, 484 780 valeurs |

Variables utilisées: `P22_POP`, `P22_POPH`, `P22_POPF`, `P22_POP0014`,
`P22_POP1529`, `P22_POP3044`, `P22_POP4559`, `P22_POP6074`, `P22_POP75P`.

## Recensement de la population 2022 — Logement

| Champ | Valeur |
| --- | --- |
| Organisme | INSEE |
| Page officielle | https://www.insee.fr/fr/statistiques/8647012 |
| Fichier CSV | https://www.insee.fr/fr/statistiques/fichier/8647012/base-ic-logement-2022_csv.zip |
| Année statistique | 2022 |
| Géographie de diffusion | 1er janvier 2024 |
| Format | ZIP contenant CSV UTF-8 séparé par `;` et dictionnaire `meta_*.CSV` |
| Date de publication | 16 octobre 2025 |
| Date d’import | 1er septembre 2026 |
| Résultat | 48 478 lignes rapprochées, 824 126 valeurs, 1 929 valeurs NULL |

Variables utilisées: `P22_LOG`, `P22_RP`, `P22_RSECOCC`, `P22_LOGVAC`,
`P22_MAISON`, `P22_APPART`, `P22_NBPI_RP`, `P22_RP_PROP`, `P22_RP_LOC`,
`P22_RP_ACHTOT`, `P22_RP_ACH1919`, `P22_RP_ACH1945`, `P22_RP_ACH1970`,
`P22_RP_ACH1990`, `P22_RP_ACH2005`, `P22_RP_ACH2019`, `P22_RP_VOIT1P`.

## Recensement de la population 2022 — Couples, familles et ménages

| Champ | Valeur |
| --- | --- |
| Organisme | INSEE |
| Page officielle | https://www.insee.fr/fr/statistiques/8647008 |
| Fichier CSV | https://www.insee.fr/fr/statistiques/fichier/8647008/base-ic-couples-familles-menages-2022_csv.zip |
| Année statistique | 2022 |
| Géographie de diffusion | 1er janvier 2024 |
| Format | ZIP contenant CSV UTF-8 séparé par `;` et dictionnaire `meta_*.CSV` |
| Date de publication | 16 octobre 2025 |
| Date d’import | 1er septembre 2026 |
| Résultat | 48 478 lignes rapprochées, 387 824 valeurs, 1 460 valeurs NULL |

Variables utilisées: `C22_MEN`, `C22_PMEN`, `C22_MENPSEUL`, `C22_MENFAM`,
`C22_FAM`, `C22_COUPAENF`, `C22_FAMMONO`, `C22_COUPSENF`.

## Filosofi 2021 — Revenus disponibles et pauvreté à l’IRIS

| Champ | Valeur |
| --- | --- |
| Organisme | INSEE |
| Page officielle | https://www.insee.fr/fr/statistiques/8229323 |
| Fichier CSV | https://www.insee.fr/fr/statistiques/fichier/8229323/BASE_TD_FILO_IRIS_2021_DISP_CSV.zip |
| Année statistique | 2021 |
| Géographie de diffusion | 1er janvier 2022 |
| Format | ZIP contenant CSV séparé par `;` et dictionnaire `meta_*.csv` |
| Date de publication | 31 juillet 2024 |
| Date d’import | 1er septembre 2026 |
| Résultat | 16 026 lignes lues, 15 525 rapprochées, 501 non rapprochées, 201 825 valeurs dont 18 867 NULL |

Variables utilisées: `DISP_MED21`, `DISP_Q121`, `DISP_Q321`, `DISP_D121`,
`DISP_D221`, `DISP_D321`, `DISP_D421`, `DISP_D621`, `DISP_D721`, `DISP_D821`,
`DISP_D921`, `DISP_TP6021`, `DISP_GI21`.

Filosofi couvre les IRIS des communes d’au moins 5 000 habitants de France métropolitaine,
Martinique et La Réunion. Ses indicateurs sont non sommables et soumis au secret statistique.
Les marqueurs `s`, `nd` et `ns` restent des valeurs numériques `NULL` avec leur disponibilité
explicite dans `metadata`; ils ne sont jamais transformés en zéro ou estimés.

Les correspondances statistiques reposent exclusivement sur le code `IRIS`. Un code d’une
géographie source qui n’existe pas dans les contours 2026 est conservé dans le rapport d’import
et n’est jamais rapproché par le nom.

Les quatre imports totalisent 1 898 555 observations sans doublon logique. Les 798 codes non
rapprochés du RP incluent principalement les DROM non chargés dans le lot géographique
métropolitain et des évolutions entre les géographies 2024 et 2026. Filosofi comporte 501 codes
non rapprochés entre ses géographies 2022 et 2026. Les listes intégrales sont conservées dans
`data/reports/insee`.

## Marché immobilier — DVF+ open-data

| Champ | Valeur |
| --- | --- |
| Producteur des données | DGFiP |
| Producteur de DVF+ | Cerema / Datafoncier |
| Dataset | DVF+ open-data, livraison avril 2026 |
| Fiche officielle | https://www.data.gouv.fr/datasets/dvf-open-data |
| Distribution | https://cerema.app.box.com/v/dvfplus-opendata |
| Lot retenu | `DVF_PLUS_2026_1_CSV_R011_ED251.zip`, Île-de-France |
| Millésimes couverts | 2014 à 2025 |
| Mise à jour | Semestrielle; livraison d’avril 2026 |
| Format | ZIP, huit CSV départementaux UTF-8 séparés par `|` |
| Taille publiée | 204 265 080 octets |
| SHA-1 publié | `9826860eafc2e156bdbbd6e52b8aeb8ac4a20a0e` |
| CRS des coordonnées | EPSG:2154, RGF93 / Lambert-93 |
| Licence | Licence Ouverte Etalab 2.0 |
| Vérification du format | 31 août 2026 (UTC) |
| Téléchargement validé | En attente; l’archive locale actuelle est incomplète et refusée |

Le pipeline lit la table principale, déjà livrée à une ligne par mutation, et conserve uniquement
les ventes de maisons et d’appartements ayant une valeur, une surface bâtie et un point valides.
Les champs utilisés sont `idmutation`, `datemut`, `coddep`, `l_codinsee`, `libnatmut`,
`valeurfonc`, `sbati`, `sterr`, `codtypbien`, `libtypbien`, `geompar_x`, `geompar_y` et les
compteurs de pièces `nbapt*pp`/`nbmai*pp`. Le point Lambert-93 est rattaché par `ST_Covers` aux
géométries IRIS et communales.

Les mutations restent dans une table interne sans route publique. Seules des statistiques
annuelles agrégées sont publiables: effectif, médiane et moyenne au m², quartiles, prix médian et
surface moyenne. Les séries existent pour l’ensemble des biens, les appartements et les maisons.
Un groupe de moins de cinq transactions est exclu par défaut; ce seuil peut seulement être relevé
avec `DVF_MIN_SAMPLE_SIZE`.

## Marché immobilier hors Île-de-France — géo-DVF

| Champ | Valeur |
| --- | --- |
| Producteur | DGFiP, géolocalisation Etalab |
| Dataset | Demandes de valeurs foncières géolocalisées (géo-DVF) |
| Fiche officielle | https://www.data.gouv.fr/datasets/demandes-de-valeurs-foncieres-geolocalisees |
| Distribution | `https://files.data.gouv.fr/geo-dvf/latest/csv/{année}/departements/{code}.csv.gz` |
| Millésimes | 2021 à 2025 |
| Licence | Licence Ouverte Etalab 2.0 |
| Commande | `docker compose --profile tools run --rm -e DVF_SOURCE_FILE= -e DVF_GEO_DEPARTMENTS=34,60 property-market-import python -m data.ingestion.dvf.geodvf` |

géo-DVF livre une ligne par lot ou parcelle. Le pipeline (`data/ingestion/dvf/geodvf.py`) regroupe
les lignes par `id_mutation`, ne garde que les ventes, classe comme DVF+ une vente d’un seul
appartement ou d’une seule maison (les ventes de plusieurs logements n’ont pas de prix au m²),
dédoublonne les lots répétés par nature de culture et projette le point WGS84 en Lambert-93. Les
identifiants sont préfixés `geodvf:`. Toutes les années d’un département sont importées dans la
même exécution, car l’import supprime les ventes absentes du lot pour les départements traités.
Les départements d’Île-de-France sont refusés pour ne pas écraser les données DVF+.

Import réalisé le 13 décembre 2026 : Hérault (34) et Oise (60), 613 798 lignes lues,
229 221 ventes importées, 3 sans rattachement IRIS.