# ADR 0012 — OCR et extraction (semaine 4)

Statut : accepté (périmètre MRZ). Date : 2026-12-02.

## Décision
- Moteur OCR : **docTR**, derrière l'interface `OcrEngine` (`apps/senkyc-ai/src/senkyc_ai/ocr.py`). Dépendance
  **facultative** (`pip install '.[ocr]'`, PyTorch, lourd) : l'image de base reste légère.
- Réglage `SENKYC_AI_OCR_ENGINE=none|doctr`, défaut `none`. Un nom inconnu fait échouer le démarrage.
- Extraction **par la zone lisible par machine (MRZ, ICAO 9303)** : formats TD3 (passeport) et TD1.
  Les clés de contrôle (7-3-1) valident les champs ; les confusions OCR courantes (O/0, I/1, B/8, S/5, Z/2)
  sont corrigées dans les zones numériques et signalées (`corrected_fields`).
- Endpoint interne `POST /v1/documents/extract` (jeton interne, corps = image JPEG/PNG, 8 MiB max).
- Fail-closed : moteur absent ou non chargeable → 503 `ocr_engine_unavailable`, jamais de résultat inventé.
  Clé de contrôle fausse → `MRZ_CHECK_FAILED` (champs indicatifs, non fiables). Aucune MRZ → `MRZ_NOT_FOUND`.
- Minimisation : le texte OCR brut n'est ni renvoyé ni journalisé.

## Limites connues (non traitées)
- TD2 non géré ; numéros de document de plus de 9 caractères non reconstitués.
- Champs imprimés de la CNI (hors MRZ) : report, après validation d'une méthode avec le propriétaire du produit.
- **Non vérifié** : existence et disposition exactes de la MRZ sur la CNI sénégalaise ; licence, taille,
  performances et précision de docTR ; version de `python-doctr` à confirmer à la première installation.
- Le chargement de docTR télécharge ses modèles au premier appel (réseau) ou lit son cache.

## Tests
`test_mrz.py` (spécimens publics ICAO, altération, correction OCR) et `test_extract.py` (moteur factice).
Le fonctionnement réel de docTR doit être essayé localement sur des images non personnelles.
