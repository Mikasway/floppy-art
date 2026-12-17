# Ledger disc-nds — floppy-art : NDS / PS1 / PSP

Branche : claude/disc-nds-20681 (base c1fdafa7 = origin/main).

## Avancement
- [x] 1. Ledger commité
- [x] 2. tools/import_local.py (import + --check)
- [x] 3. tools/crop_labels.py (copie du script de recadrage local)
- [x] 4. README ; PLATFORMS des outils existants inchangé, car filter/fetch/convert lisent le jeu du harvester, sans NDS/PS1/PSP
- [x] 5. Import + --check (NDS 49 / PS1 101 / PSP 79)
- [x] 6. Review round 1 → correctifs :
  - PS1 : 2 étiquettes fausses retirées (Gex 3D, MGS Special Missions), liste EXCLUDED dans import_local.py, re-scrape plus tard ; leurs webp restent (Gex Deep Cover, MGS France les utilisent). PS1 101 → 99.
  - Filtre romhack : tag (Hack), [h…] ou mot « hack » isolé ; « .hack//… » conservé.
  - --check : clés PS1/PSP (non vides, sans extension disque, sans / ni \), region ∈ nomenclature des index, entrée non-objet = erreur sans traceback, webp orphelins de files/ (tous systèmes).
  - Liste CRC lue en utf-8-sig.
  - Historique de la branche reconstruit : aucune donnée d'infrastructure dans les commits.
  - Décisions utilisateur 2026-12-17 : 2 traductions FR de NDS.json gardées ; 2863 webp orphelins préexistants sur main (systèmes historiques) = avertissement de --check (exit 0), nettoyage dans un lot séparé.
  - Review round 2 : PASS (reviewer + sécurité) ; mineurs corrigés (« Hacked » exclu, index relus en utf-8-sig).
- [ ] 7. Push + PR par l'orchestrateur

## Brief

### Lot A — floppy-art : ajouter NDS / PS1 / PSP (langue : français)

Dépôt public floppy-art (CC BY-NC-SA). Worktree dédié, base `main`. Pipeline jusqu'à la PR ouverte. Merge interdit, push uniquement de la branche claude/… (jamais main). Question → orchestrateur, jamais une supposition.

## Contrat (NON négociable, partagé avec le lot B Floppy)
Reproduit en fin de ce fichier.

## Entrées
- Étiquettes déjà recadrées, PNG nommés `<stem>.png`, dossiers NDS, PS1 et PSP d'une prévisualisation locale (GBA/SNES/MD hors périmètre).
- Script de recadrage d'origine, copié tel quel dans tools/crop_labels.py, docstring de provenance en tête.
- Région : déduite du stem (tags No-Intro/Redump : (USA)→us, (Europe)→eu, (Japan)→jp, (World)→wor, sinon le code utilisé par convert.py).
- Clé NDS = CRC32 de la ROM (fichier entier ; zip = entrée ROM), relevé en lecture seule hors de ce dépôt.

## Tâches
1. Écrire et commiter le ledger `.claude/plans/disc-nds.md` (contenu = ce brief + le contrat, cases à cocher).
2. `tools/import_local.py` (nouveau fichier, 1 responsabilité) : lit les 3 dossiers, convertit en webp q90 (Pillow), nomme `files/<sha1[:2]>/<sha1>.webp` (sha1 du webp, comme les existants — vérifie dans convert.py), écrit/merge `NDS.json`, `PS1.json`, `PSP.json` au format exact du contrat. Option `--check` : relit les index, vérifie que chaque fichier référencé existe, 0 doublon de clé, imprime les comptes par plateforme. Exclure romhacks (aucun attendu ; le signaler si un stem contient « hack »).
3. `tools/crop_labels.py` = copie de conv2.py (provenance en docstring, chemins d'entrée en arguments si c'est trivial, sinon tel quel).
4. Ajouter NDS/PS1/PSP à `PLATFORMS` dans les outils existants si l'ajout est nécessaire à la cohérence (sans casser filter/fetch/convert pour les 9 autres) ; README : 3 plateformes, provenance (ScreenScraper, recadrage local), licence.
5. Lancer import, puis `python -I tools/import_local.py --check` → exit 0, attendu NDS 49 / PS1 101 (99 après review) / PSP 79 (si un écart, l'expliquer stem par stem dans le rapport).
6. Review : `reviewer` (model opus) + `security-reviewer` (model sonnet) dans le même message, 2 rounds max.
7. Commits par chemin explicite (jamais add -A / -a / stash), `git -c user.name=Claude -c user.email=noreply@anthropic.com commit`, trailer `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`. Les webp peuvent être commités en plusieurs commits si gros. Push de ta branche + PR vers main (corps terminé par `🤖 Generated with [Claude Code](https://claude.com/claude-code)`).

## Ne touche PAS
Les index et fichiers des 9 plateformes existantes ; le dépôt Floppy (lecture seule) ; la console (lecture seule) ; main.

## Fin
worker_done avec : branche, URL PR, comptes `--check`, écarts, verdicts review.

## Contrat

### Contrat commun floppy-art ↔ Floppy (NDS / PS1 / PSP) — validé par l'utilisateur 2026-12-16 (a1 b1 c1 d1)

- Fichiers d'index à la racine de floppy-art : `NDS.json`, `PS1.json`, `PSP.json`. Format IDENTIQUE aux index existants (ex. GBA.json) :
  `{"<clé>": {"region": "<us|eu|jp|wor|…>", "support-texture": "files/<2 premiers hex>/<sha1 du fichier>.webp"}}` — `wheel` absent (pas de logo pour ces systèmes). JSON compact, clés triées, comme convert.py le produit.
- Clé NDS : CRC32 du fichier ROM, 8 hex MAJUSCULES (même format que GBA.json), calculé comme Floppy rom::cached_crc (fichier entier ; zip = entrée ROM).
- Clé PS1 / PSP : le NOM DE FICHIER SANS EXTENSION, exactement tel quel (casse, espaces, parenthèses conservés), de l'entrée vue par Floppy (un .m3u → stem du m3u ; un .chd/.iso/.cso/.pbp isolé → son stem). Aucune normalisation. C'est le même stem que celui du dossier Labels/<PLAT>/ de la console.
- Images : déjà recadrées (fenêtres fixes par plateforme, décisions utilisateur : PSP disque entier détouré centré, PS1 inchangé, NDS autocollant seul). webp qualité 90. Tailles cibles (slot-ui house_label.rs) : PSP 1280×661, PS1 1024×1024, NDS 1024×1104. Floppy NE RECADRE PAS ces images : Label::full doit les passer telles quelles pour NDS/PS1/PSP.
- Identifiant système (nom de fichier d'index, `{FLOPPY_ART}{system}.json`) : `NDS`, `PS1`, `PSP`.
- Couverture : les 229 jeux de l'utilisateur seulement (NDS 49, PS1 101, PSP 79 ; PS1 ramené à 99 en review, voir Avancement). Romhacks exclus. Licence images ScreenScraper CC BY-NC-SA.
- Hors périmètre : lecteur chd/cso/serial, scan.rs (les .chd membres d'un m3u restent sans étiquette), house_label.rs, le reste de covers.rs.
