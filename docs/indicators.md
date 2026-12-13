# Indicateurs

Les millésimes statistiques et géographiques sont indépendants. Le recensement 2022 utilise la
géographie au 1er janvier 2024. Filosofi 2021 utilise la géographie au 1er janvier 2022.

## Population

Source: INSEE, Recensement de la population 2022, base infracommunale Population.

| Code interne | Nom | Unité | Variable INSEE ou formule |
| --- | --- | --- | --- |
| `population_total` | Population | personnes | `P22_POP` |
| `population_male` | Hommes | personnes | `P22_POPH` |
| `population_female` | Femmes | personnes | `P22_POPF` |
| `population_0_14` | 0 à 14 ans | personnes | `P22_POP0014` |
| `population_15_29` | 15 à 29 ans | personnes | `P22_POP1529` |
| `population_30_44` | 30 à 44 ans | personnes | `P22_POP3044` |
| `population_45_59` | 45 à 59 ans | personnes | `P22_POP4559` |
| `population_60_74` | 60 à 74 ans | personnes | `P22_POP6074` |
| `population_75_plus` | 75 ans ou plus | personnes | `P22_POP75P` |
| `population_density` | Densité | personnes/km² | `P22_POP / (ST_Area(iris.geometry) / 1 000 000)` |

## Ménages et familles

Source: INSEE, Recensement de la population 2022, base infracommunale Couples-Familles-Ménages.

| Code interne | Nom | Unité | Variable INSEE ou formule |
| --- | --- | --- | --- |
| `households_total` | Ménages | ménages | `C22_MEN` |
| `average_household_size` | Taille moyenne | personnes | `C22_PMEN / C22_MEN` |
| `single_person_households_share` | Ménages d'une personne | % | `C22_MENPSEUL / C22_MEN * 100` |
| `families_share` | Ménages avec famille | % | `C22_MENFAM / C22_MEN * 100` |
| `families_with_children_share` | Familles avec enfants | % | `(C22_COUPAENF + C22_FAMMONO) / C22_FAM * 100` |
| `single_parent_families_share` | Familles monoparentales | % | `C22_FAMMONO / C22_FAM * 100` |
| `couples_with_children_share` | Couples avec enfants | % | `C22_COUPAENF / C22_FAM * 100` |
| `couples_without_children_share` | Couples sans enfant | % | `C22_COUPSENF / C22_FAM * 100` |

La moyenne d'enfants par famille n'est pas calculée: la classe officielle `C22_NE24F4P` est
ouverte (« quatre enfants ou plus »), ce qui ne permet pas une moyenne exacte sans hypothèse.

## Logement

Source: INSEE, Recensement de la population 2022, base infracommunale Logement.

| Code interne | Nom | Unité | Variable INSEE ou formule |
| --- | --- | --- | --- |
| `housing_total` | Logements | logements | `P22_LOG` |
| `main_residences` | Résidences principales | logements | `P22_RP` |
| `secondary_residences` | Résidences secondaires | logements | `P22_RSECOCC` |
| `vacant_housing` | Logements vacants | logements | `P22_LOGVAC` |
| `main_residence_share` | Résidences principales | % | `P22_RP / P22_LOG * 100` |
| `vacancy_rate` | Taux de vacance | % | `P22_LOGVAC / P22_LOG * 100` |
| `houses_share` | Maisons | % | `P22_MAISON / P22_LOG * 100` |
| `apartments_share` | Appartements | % | `P22_APPART / P22_LOG * 100` |
| `average_rooms` | Nombre moyen de pièces | pièces | `P22_NBPI_RP / P22_RP` |
| `owner_occupied_share` | Propriétaires | % | `P22_RP_PROP / P22_RP * 100` |
| `tenant_share` | Locataires | % | `P22_RP_LOC / P22_RP * 100` |
| `housing_before_1945_share` | Avant 1946 | % | `(P22_RP_ACH1919 + P22_RP_ACH1945) / P22_RP_ACHTOT * 100` |
| `housing_1945_1970_share` | 1946-1970 | % | `P22_RP_ACH1970 / P22_RP_ACHTOT * 100` |
| `housing_1971_1990_share` | 1971-1990 | % | `P22_RP_ACH1990 / P22_RP_ACHTOT * 100` |
| `housing_1991_2005_share` | 1991-2005 | % | `P22_RP_ACH2005 / P22_RP_ACHTOT * 100` |
| `housing_after_2005_share` | 2006-2019 | % | `P22_RP_ACH2019 / P22_RP_ACHTOT * 100` |
| `car_ownership_share` | Ménages motorisés | % | `P22_RP_VOIT1P / P22_RP * 100` |

## Revenus et pauvreté

Source: INSEE, Filosofi 2021, base IRIS des revenus disponibles, géographie 2022.

| Code interne | Nom | Unité | Variable INSEE |
| --- | --- | --- | --- |
| `median_income_per_consumption_unit` | Revenu médian | €/UC | `DISP_MED21` |
| `income_q1` | Premier quartile | €/UC | `DISP_Q121` |
| `income_q3` | Troisième quartile | €/UC | `DISP_Q321` |
| `income_d1` à `income_d4` | Déciles 1 à 4 | €/UC | `DISP_D121` à `DISP_D421` |
| `income_d6` à `income_d9` | Déciles 6 à 9 | €/UC | `DISP_D621` à `DISP_D921` |
| `poverty_rate` | Taux de pauvreté à 60 % | % | `DISP_TP6021` |
| `income_inequality` | Indice de Gini | indice | `DISP_GI21` |

Les indicateurs Filosofi sont non sommables et soumis au secret statistique. Les marqueurs
observés dans le fichier officiel sont conservés sans estimation:

- `s`: valeur `NULL`, `metadata.availability = "confidential"`;
- `nd`: valeur `NULL`, `metadata.availability = "not_available"`;
- `ns`: valeur `NULL`, `metadata.availability = "not_significant"`.

Toutes les divisions retournent `NULL` lorsque le dénominateur est nul ou lorsqu'une donnée
nécessaire est absente. Les indicateurs dérivés portent `calculation_version = "1"`.

## Environnement — risques communaux (Géorisques GASPAR)

Source: Ministère de la Transition écologique, portail Géorisques, API GASPAR
`https://www.georisques.gouv.fr/api/v1/gaspar/risques`.

Ces observations ne sont pas des indicateurs numériques agrégés par IRIS. Elles sont stockées
dans `environmental_observations` avec la géométrie communale officielle (EPSG:2154) et rattachées
à `environmental_sources` (`GEORISQUES_GASPAR_V1`).

| Champ | Description |
| --- | --- |
| `category` | `natural_risk` (code GASPAR commençant par 1) ou `technological_risk` (commençant par 2) |
| `phenomenon` | Libellé officiel du risque, par exemple « Inondation » |
| `original_classification` | Code de risque GASPAR d'origine |
| `status` | `available` lorsque le risque est recensé pour la commune |
| `method` | `official_commune_declaration` |
| `geometry` | Limite communale ADMIN EXPRESS, EPSG:2154 |
| `metadata.scope` | `commune` |
| `reference_year` | Millésime de l'exécution d'import |

| Définition | Valeur |
| --- | --- |
| Niveau géographique | Commune |
| Association à une adresse | La commune de l'adresse est intersectée avec les observations |
| Fréquence | À la demande, par code INSEE |
| Limite méthodologique | Présence d'un risque au niveau communal uniquement; ce n'est ni un zonage d'aléa à la parcelle, ni un niveau d'exposition. L'absence d'observation n'équivaut pas à une absence de risque. |

Les connecteurs de qualité de l'air et de bruit ne sont pas encore implémentés; leurs sections
d'API renvoient donc `not_available` tant qu'aucune donnée officielle correspondante n'est
importée. Voir `docs/data-sources.md` pour l'inventaire des sources.

## Services et proximité — équipements importés

Les équipements ne constituent pas un indicateur statistique: ils sont des objets géolocalisés
provenant d'OpenStreetMap et publiés avec leur source, identifiant source et date de référence.
Pour chaque catégorie et sous-catégorie, l'API renvoie le nombre d'objets à moins de 300 m,
500 m, 1 km et 2 km, ainsi que la distance du plus proche équipement.

Le temps à pied est calculé par $t = d / v$, où $d$ est la distance à vol d'oiseau et $v$ la
vitesse configurée. Il ne doit pas être interprété comme une durée d'itinéraire. Une catégorie
sans objet peut signifier qu'aucun import n'a couvert le secteur; ce statut ne confirme jamais
l'absence physique du service.
