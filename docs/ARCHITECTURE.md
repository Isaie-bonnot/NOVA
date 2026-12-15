# Architecture du prototype NOVA

## Objectif

Construire une première chaîne d'exécution lisible et testable, sans prétendre
implémenter immédiatement toutes les fonctionnalités prévues pour le langage.

## Choix du bootstrap

Le premier prototype est écrit en Python. C'est un choix pragmatique pour
développer et tester rapidement les règles du langage. Il ne fixe pas le langage
dans lequel le compilateur final sera écrit : l'objectif d'auto-hébergement
reste prévu à long terme.

## Chaîne d'exécution

```text
Fichier .nova
    |
    v
Lexer       transforme le texte en tokens
    |
    v
Parser      vérifie la syntaxe et construit les instructions
    |
    v
Runtime    exécute les instructions
    |
    v
Résultat
```

## Organisation

- `src/nova/lexer.py` : analyse lexicale.
- `src/nova/parser.py` : analyse syntaxique.
- `src/nova/runtime.py` : variables et exécution.
- `src/nova/cli.py` : interface en ligne de commande.
- `tests/` : tests automatisés.
- `examples/` : programmes de démonstration.

## Périmètre de la version 0.1

La première version reconnaît les affectations simples et les littéraux texte
`<@...>` et numériques `<$...>`. Elle vérifie qu'une variable conserve son
type après sa création.

Les fonctions, conditions, boucles, objets, imports, compilation native et
machine virtuelle ne sont pas encore implémentés. Ils seront ajoutés par étapes,
après validation de leur grammaire.

## Lancer le prototype

Depuis la racine du dépôt :

```bash
python -m pip install -e .
nova examples/hello.nova
python -m unittest discover -s tests
```
