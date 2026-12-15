# NOVA

**NOVA** est un langage de programmation généraliste en cours de conception.

L'objectif est de créer un langage cohérent, polyvalent et multiplateforme, utilisable pour développer des applications, des logiciels, des jeux, des outils système et des projets web.

> Le langage et son compilateur sont en développement. Les documents distinguent les décisions validées, les points à préciser et les fonctionnalités réellement implémentées.

## Objectifs du projet

- Typage fort et modèle d'exécution hybride.
- Interprétation pendant le développement et compilation pour les performances.
- Ciblage multiplateforme.
- Gestion mémoire automatique par défaut, avec contrôle manuel possible.
- Programmation asynchrone et multithread.
- Outils intégrés : gestionnaire de paquets, tests, débogueur et documentation.
- Auto-hébergement du compilateur à terme.

## État du projet

- [x] Première série de décisions de conception (questions 1 à 90).
- [x] Prototype bootstrap Python : lexer, parser, AST et interpréteur limité.
- [x] Premiers tests automatisés et exemple exécutable.
- [ ] Grammaire formelle complète.
- [ ] Analyse sémantique et typage complet.
- [ ] Fonctions, objets, listes, conditions et boucles.
- [ ] Bytecode, machine virtuelle et compilation native.
- [ ] NovaCode et écosystème officiel.
- [ ] Auto-hébergement du compilateur.

## Démarrer le prototype

Depuis la racine du dépôt :

```bash
python -m nova examples/hello.nova
python -m unittest discover -s tests -v
```

Sous Windows, la commande `py` peut remplacer `python`.

Voir [le guide du bootstrap](bootstrap/README.md) pour les détails.

## Documentation

- [Spécification du langage](docs/LANGUAGE-SPEC.md)
- [Feuille de route](docs/ROADMAP.md)
- [Architecture du bootstrap](docs/BOOTSTRAP-ARCHITECTURE.md)

## Important

Le prototype n'implémente qu'un petit sous-ensemble de NOVA. Les fonctionnalités annoncées dans la vision globale ne sont pas toutes disponibles. Les changements de syntaxe doivent d'abord être documentés et testés.
