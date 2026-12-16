# NOVA

**NOVA** est un langage de programmation généraliste en cours de conception.

L'objectif est de créer un langage cohérent, polyvalent et multiplateforme, utilisable pour développer des applications, des logiciels, des jeux, des outils système et des projets web.

> NOVA dispose maintenant d'un interpréteur bootstrap exécutable en Python. Le compilateur natif, le bytecode et la machine virtuelle restent des étapes futures. Les documents distinguent les fonctionnalités déjà implémentées des objectifs à venir.

## Objectifs du projet

- Typage fort.
- Modèle d'exécution hybride : interprétation et compilation.
- Ciblage de plusieurs plateformes.
- Gestion mémoire principalement automatique, avec possibilités de contrôle manuel.
- Programmation asynchrone et multithread.
- Outils intégrés : gestionnaire de paquets, tests, débogueur et messages d'erreur détaillés.
- À terme, un compilateur réécrit en NOVA (auto-hébergement).

## État actuel

- [x] Conception initiale et décisions de syntaxe.
- [x] Lexer, parser et AST du bootstrap.
- [x] Interpréteur avec variables, fonctions, surcharges, listes, boucles et gestion d'erreurs.
- [x] Types personnalisés, objets, méthodes et héritage multiple.
- [x] Imports locaux, imports imbriqués et exports de fonctions.
- [x] Tests automatisés exécutés par GitHub Actions.
- [ ] Finalisation de la spécification et grammaire formelle.
- [ ] Analyse sémantique séparée et diagnostics enrichis.
- [ ] Bytecode et machine virtuelle.
- [ ] Compilation native.
- [ ] Bibliothèque standard et gestionnaire de paquets.
- [ ] NovaCode et outils développeur.
- [ ] Auto-hébergement du compilateur.

## Exécuter le prototype

Avec Python 3.10 ou plus récent :

```bash
python -m pip install -e .
nova examples/inheritance.nova
```

Le prototype est un interpréteur de référence : il ne produit pas encore de binaire natif.

## Documentation

- [Spécification du langage](docs/LANGUAGE-SPEC.md)
- [Feuille de route](docs/ROADMAP.md)

## Contribuer

Pour le moment, les changements de syntaxe et de comportement doivent être discutés et ajoutés à la spécification avant d'être implémentés.
