# Feuille de route NOVA

Cette feuille de route est progressive. Les étapes peuvent évoluer lorsque la spécification sera stabilisée.

## Phase 1 — Spécification

- [x] Recueillir les premières décisions de conception.
- [ ] Compléter les questions de conception restantes.
- [ ] Définir une grammaire formelle.
- [ ] Écrire des exemples de référence.
- [ ] Définir les comportements attendus par des tests de conformité.

## Phase 2 — Compilateur bootstrap

Construire une première implémentation dans un langage hôte adapté. Le choix du langage et la cible initiale doivent être confirmés avant de figer l'architecture.

Composants envisagés :
1. Lexer : transforme le texte en tokens.
2. Parser : vérifie la syntaxe et construit un AST.
3. AST : représente le programme.
4. Analyse sémantique : vérifie les types, les noms et les règles du langage.
5. Interpréteur : exécute les programmes de référence.

## Phase 3 — Exécution et compilation

- Ajouter le bytecode et la machine virtuelle.
- Développer une première cible de compilation native.
- Mettre en place les diagnostics, le débogueur et les tests.
- Construire progressivement la bibliothèque standard.

## Phase 4 — Écosystème

- Gestionnaire de paquets.
- Documentation et outils développeur.
- Cibles multiplateformes.
- Tests automatisés et mesure de couverture.

## Phase 5 — Auto-hébergement

Réécrire progressivement le compilateur en NOVA, puis compiler cette version avec le compilateur bootstrap. Comparer les résultats et conserver une chaîne de compilation reproductible.

L'auto-hébergement est un objectif à long terme : il dépend d'abord d'un langage suffisamment complet et stable.
