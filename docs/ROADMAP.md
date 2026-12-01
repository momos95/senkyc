# Feuille de route et tâches ouvertes

Plan de livraison : voir le cahier des charges (12 semaines). Ce fichier suit ce qui est **fait**, **ouvert** et
**décidé de reporter**. Mis à jour à chaque étape.

## Fait
- Semaine 1 : socle (monorepo, API Spring Boot, service IA FastAPI, Compose, CI).
- Semaine 2 : Keycloak/OAuth2, PostgreSQL, Liquibase, isolation multi-tenant (RLS).
- Semaine 3 : sessions de vérification (création idempotente, lecture, dépôt d'images contrôlées), stockage
  chiffré (RustFS, AES-256-GCM), périmètre produit (CNI, passeport, permis ; Sénégal puis UEMOA), routage des
  connecteurs par pays et par document. Validé par `mvn -B verify` (2 décembre 2026).

## Tâches ouvertes (reportées volontairement)
| # | Tâche | Pourquoi c'est important | Décidé le |
|---|---|---|---|
| 1 | **Purge des objets échus** : tâche planifiée qui supprime du stockage les objets dont `stored_object.delete_after` est dépassé, marque `deleted_at`, journalise l'audit ; test sur PostgreSQL + RustFS réels | La date de purge est enregistrée mais **rien ne supprime encore les images** (protection des données) | 2 déc. 2026 |
| 2 | Limitation de débit de l'API | Protection contre l'abus | — |
| 3 | Endpoint d'attribution du droit de vérification officielle à un tenant | Aujourd'hui, seul un accès SQL peut l'activer | — |
| 4 | Création automatique du client Keycloak par tenant | Aujourd'hui créé à la main | — |
| 5 | Consultation du journal d'audit | L'audit est écrit mais non consultable | — |
| 6 | Reliquats techniques : message surefire « kill self fork JVM », avertissements ArchUnit (JDK récent), montée de Testcontainers, `httpx2` côté Python, planification de la migration Spring Boot 4.x | Hygiène | — |
| 7 | Décision : comportement si un connecteur officiel payé est indisponible (revue manuelle ou `APPROVED_TECHNICAL`) | À trancher avec le moteur de décision (semaine 8) | — |
| 8 | Avis juridique : durées de rétention (30 jours provisoires), conformité par pays, autorisations d'accès aux services officiels | Hors périmètre du dépôt | — |

## Semaine 4 (en cours) : OCR et extraction des informations
Voir `docs/adr/0012-ocr-et-extraction.md`.
- Fait : analyse MRZ (TD1/TD3) avec clés de contrôle, abstraction OCR + moteur docTR optionnel, endpoint `/v1/documents/extract`.
- Reste : essai réel de docTR en local ; champs imprimés de la CNI ; branchement côté Java (appel, stockage chiffré du résultat) à décider avec le propriétaire.
