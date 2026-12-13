# Avis et modération

Les avis sont des témoignages subjectifs relatifs à un IRIS. Ils ne sont ni des statistiques
officielles, ni la preuve qu'un auteur habite le quartier. Le statut de résidence est une
déclaration de l'auteur et ne fait l'objet d'aucune vérification dans cette étape.

## Accès et statuts

La lecture expose uniquement les avis `published`. Les états possibles sont `pending`,
`published`, `rejected` et `hidden`. Seuls les comptes de rôle `moderator` peuvent modérer; le
serveur vérifie ce rôle et n'accepte que les transitions suivantes, toutes consignées dans
`review_moderation_events`:

| Statut actuel | Action | Nouveau statut |
| --- | --- | --- |
| `pending` | `publish` | `published` |
| `pending` | `reject` | `rejected` |
| `published` | `hide` | `hidden` |
| `hidden` | `restore` | `published` |

Toute autre combinaison renvoie `409`. Aucune interface d'administration n'est fournie : la file
de modération est accessible par l'API. Elle n'expose pas l'identité des auteurs et trie les avis
par nombre de signalements en attente. L'auteur connecté voit le statut de ses propres avis dans
l'interface.

Aucune route ne crée de modérateur. L'attribution du rôle est une opération d'administration
manuelle sur la base:

```sql
UPDATE users SET role = 'moderator' WHERE email = 'moderateur@example.com';
```

L'application utilise des comptes locaux avec des mots de passe dérivés par `scrypt` et des
sessions Bearer opaques stockées sous forme de condensat. Les routes d'écriture extraient l'auteur
du jeton serveur et ne lisent jamais un identifiant utilisateur envoyé dans le corps. La publication
est limitée à trois avis par utilisateur sur 24 heures; un même texte dans le même IRIS est refusé
pendant 30 jours. Un signalement par auteur et par avis est autorisé, sans masquage automatique.

## Endpoints

```text
GET  /api/v1/iris/{iris_code}/reviews?page=1&page_size=20&category=transport&rating=4
GET  /api/v1/iris/{iris_code}/reviews/summary
GET  /api/v1/reviews/{review_id}
POST /api/v1/iris/{iris_code}/reviews
POST /api/v1/reviews/{review_id}/reports
GET  /api/v1/me/reviews                          (auteur connecté)
GET  /api/v1/moderation/reviews?status=pending    (rôle moderator)
POST /api/v1/reviews/{review_id}/moderation       (rôle moderator)
POST /api/v1/auth/register
POST /api/v1/auth/login
POST /api/v1/auth/logout
```

Les moyennes générale et thématiques restent `null` avec moins de deux avis publiés. Les réponses
incluent toujours les effectifs afin d'éviter de présenter un faible échantillon comme représentatif.

## Points à traiter avant ouverture publique

Une revue juridique et produit est nécessaire avant mise en ligne: information RGPD, base légale,
durée de conservation, exercice des droits et suppression de compte, règles de publication,
procédure de signalement et de réexamen, conditions générales et responsabilité éditoriale. Ce
document ne constitue pas une déclaration de conformité juridique.