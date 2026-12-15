# NOVA

**NOVA** est un langage de programmation généraliste en cours de conception.

L'objectif est de créer un langage cohérent, polyvalent et multiplateforme, utilisable pour développer des applications, des logiciels, des jeux, des outils système et des projets web.

> Le langage et son compilateur sont encore en phase de conception. Les documents de ce dépôt distinguent les décisions déjà prises des points qui restent à définir.

## Objectifs du projet

- Typage fort.
- Modèle d'exécution hybride : interprétation et compilation.
- Ciblage de plusieurs plateformes.
- Gestion mémoire principalement automatique, avec possibilités de contrôle manuel.
- Programmation asynchrone et multithread.
- Outils intégrés : gestionnaire de paquets, tests, débogueur et messages d'erreur détaillés.
- À terme, un compilateur réécrit en NOVA (auto-hébergement).

## État actuel

- [x] Définition initiale de nombreuses règles du langage.
- [ ] Finalisation de la spécification.
- [ ] Grammaire formelle et exemples de référence.
- [ ] Architecture du compilateur bootstrap.
- [ ] Lexer et parser.
- [ ] AST et analyse sémantique.
- [ ] Interpréteur de référence.
- [ ] Compilation native et bytecode/VM.
- [ ] Tests et documentation utilisateur.
- [ ] Auto-hébergement du compilateur.

## Documentation

- [Spécification du langage](docs/LANGUAGE-SPEC.md)
- [Feuille de route](docs/ROADMAP.md)

## Contribuer

Pour le moment, les changements de syntaxe et de comportement doivent être discutés et ajoutés à la spécification avant d'être implémentés.
