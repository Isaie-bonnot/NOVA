# Feuille de route NOVA

Cette feuille de route est progressive. Les étapes peuvent évoluer lorsque la spécification sera stabilisée.

## Phase 1 — Spécification

- [x] Recueillir les décisions de conception (questions 1 à 90).
- [x] Définir les objectifs généraux de l'écosystème.
- [ ] Consolider les décisions dans une spécification cohérente.
- [ ] Définir une grammaire formelle.
- [ ] Écrire des exemples de référence.
- [ ] Définir les comportements attendus par des tests de conformité.
- [ ] Séparer les fonctionnalités du langage de celles des outils associés (notamment NovaCode).

## Phase 2 — Architecture et compilateur bootstrap

Construire une première implémentation dans un langage hôte adapté. Le choix du langage et la cible initiale doivent être confirmés avant de figer l'architecture.

État du bootstrap :
1. Lexer : transforme le texte en tokens.
2. Parser : vérifie la syntaxe et construit un AST.
3. AST : représente le programme.
4. Runtime/interpréteur : exécute les programmes avec vérification des types.
5. Modules locaux : chargement récursif, espaces de noms et détection des cycles.
6. Types personnalisés : objets, méthodes, héritage simple et multiple.

Travaux restants dans cette phase :
- [x] Introduire une première passe sémantique séparée pour les déclarations ;
- [x] Ajouter les types entiers fixes `u8` à `u64` et `i8` à `i64` avec contrôle de plage ;
- [x] Calculer la taille, l’alignement et les offsets des structures à champs de largeur définie ;
- [x] Exposer la taille et l’alignement individuels des champs ;
- [x] Ajouter une première référence symbolique interprétée avec contrôle de portée ;
- [x] Ajouter des références symboliques en lecture seule (`ConstPointer`) ;
- [x] Ajouter des pointeurs symboliques typés pour les entiers de largeur fixe ;
- [x] Référencer les champs entiers et les structures imbriquées via des pointeurs symboliques ;
- [x] Ajouter les opérations binaires sur entiers de largeur fixe pour les masques et drapeaux ;
- [x] Ajouter des helpers de lecture, modification, extraction et insertion de champs de bits ;
- [x] Ajouter une primitive `byte_swap` pour inverser l’ordre des octets des entiers de largeur fixe ;
- [x] Encoder et décoder des entiers de largeur fixe en listes d’octets little-endian et big-endian ;
- [x] Ajouter des primitives de tampon binaire avec lecture, écriture, ajout et contrôles de limites ;
- [x] Lire et écrire des entiers typés dans les tampons avec choix explicite de l’endianness ;
- [ ] Définir les pointeurs natifs, l’arithmétique, les durées de vie et les blocs unsafe ;
- [ ] Étendre l'analyse sémantique aux expressions, portées et appels ;
- séparer progressivement l'analyse sémantique du runtime ;
- améliorer les diagnostics (fichier, ligne, colonne et contexte) ;
- stabiliser la grammaire avec des tests de conformité ;
- améliorer les performances et la couverture de tests.

Voir [OS-STRATEGY.md](OS-STRATEGY.md) pour les exigences spécifiques à la compilation de composants système et au développement de NovaOS. Le profil système est un objectif de conception, pas une capacité déjà disponible dans le prototype.

## Phase 3 — Exécution et compilation

- Ajouter le bytecode et la machine virtuelle.
- Développer une première cible de compilation native.
- Mettre en place les diagnostics, le débogueur et les tests.
- Construire progressivement la bibliothèque standard.

## Phase 4 — Écosystème

- Gestionnaire de paquets.
- Documentation et outils développeur.
- Développement progressif de NovaCode.
- Cibles multiplateformes.
- GUI, accès aux bases de données et fonctionnalités réseau selon les priorités retenues.
- Tests automatisés et mesure de couverture.

## Phase 5 — Distribution et extensions

- Packaging et déploiement.
- Système de plugins.
- Interopérabilité avec les autres langages.
- Mises à jour et gestion des versions.

## Phase 6 — Auto-hébergement

Réécrire progressivement le compilateur en NOVA, puis compiler cette version avec le compilateur bootstrap. Comparer les résultats et conserver une chaîne de compilation reproductible.

L'auto-hébergement est un objectif à long terme : il dépend d'abord d'un langage suffisamment complet et stable.

## Principe de réalisation

Les questions de conception ont défini une vision ambitieuse de l'écosystème. Le développement devra être progressif : commencer par un noyau de langage petit mais cohérent, puis ajouter les fonctionnalités et outils par étapes testables.
