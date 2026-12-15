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
Parser      construit un arbre d'expressions (AST)
    |
    v
Runtime    évalue les expressions et exécute les instructions
    |
    v
Résultat
```

## Organisation

- `src/nova/lexer.py` : analyse lexicale.
- `src/nova/parser.py` : analyse syntaxique et construction de l'AST.
- `src/nova/runtime.py` : évaluation des expressions et variables.
- `src/nova/cli.py` : interface en ligne de commande.
- `tests/` : tests automatisés.
- `examples/` : programmes de démonstration.

## Périmètre actuel

Le prototype reconnaît les affectations, les références aux variables et les
littéraux texte `<@...>` et numériques `<$...>`. Les commentaires de ligne
(`# ... #`) et les commentaires multilignes (`#! ... !#`) sont également
reconnus. Les expressions numériques prennent en charge :

- addition : `+`
- soustraction : `-`
- multiplication : `*`
- division : `/`
- parenthèses ;
- signes unaires `+` et `-`.

La multiplication et la division sont prioritaires sur l'addition et la
soustraction. Les parenthèses permettent de modifier cet ordre. Les variables
conservent leur type après leur création. Les opérations arithmétiques sont
réservées aux nombres.

Les booléens `true` et `false` sont pris en charge, ainsi que les opérateurs
logiques `not`, `and` et `or` (avec `not` prioritaire sur `and`, puis `or`).
Les opérateurs logiques exigent des booléens ; les booléens ne sont pas acceptés
comme nombres dans les opérations arithmétiques.

Les blocs conditionnels `if/else` sont maintenant exécutés. La condition doit
produire un booléen et les blocs utilisent les accolades `{}`. Les blocs peuvent
être imbriqués.

Les boucles `times` (répétition d'un nombre entier de fois) et `while` (tant
qu'une condition booléenne reste vraie) sont également prises en charge. Le
prototype limite chaque boucle à 100 000 itérations pour éviter les blocages
accidentels.

Les fonctions typées sont prises en charge avec `fn`, des paramètres déclarés
(`nom: # Architecture du prototype NOVA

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
Parser      construit un arbre d'expressions (AST)
    |
    v
Runtime    évalue les expressions et exécute les instructions
    |
    v
Résultat
```

## Organisation

- `src/nova/lexer.py` : analyse lexicale.
- `src/nova/parser.py` : analyse syntaxique et construction de l'AST.
- `src/nova/runtime.py` : évaluation des expressions et variables.
- `src/nova/cli.py` : interface en ligne de commande.
- `tests/` : tests automatisés.
- `examples/` : programmes de démonstration.

## Périmètre actuel

Le prototype reconnaît les affectations, les références aux variables et les
littéraux texte `<@...>` et numériques `<$...>`. Les commentaires de ligne
(`# ... #`) et les commentaires multilignes (`#! ... !#`) sont également
reconnus. Les expressions numériques prennent en charge :

- addition : `+`
- soustraction : `-`
- multiplication : `*`
- division : `/`
- parenthèses ;
- signes unaires `+` et `-`.

La multiplication et la division sont prioritaires sur l'addition et la
soustraction. Les parenthèses permettent de modifier cet ordre. Les variables
conservent leur type après leur création. Les opérations arithmétiques sont
réservées aux nombres.

Les booléens `true` et `false` sont pris en charge, ainsi que les opérateurs
logiques `not`, `and` et `or` (avec `not` prioritaire sur `and`, puis `or`).
Les opérateurs logiques exigent des booléens ; les booléens ne sont pas acceptés
comme nombres dans les opérations arithmétiques.

Les blocs conditionnels `if/else` sont maintenant exécutés. La condition doit
produire un booléen et les blocs utilisent les accolades `{}`. Les blocs peuvent
être imbriqués.

Les boucles `times` (répétition d'un nombre entier de fois) et `while` (tant
qu'une condition booléenne reste vraie) sont également prises en charge. Le
prototype limite chaque boucle à 100 000 itérations pour éviter les blocages
accidentels.

 ou `nom: @`), un type de retour annoncé par `returns` et une
instruction `result`. Les fonctions peuvent être appelées avant leur déclaration
et s'appeler récursivement. Chaque appel possède son propre espace local ; les
variables globales sont accessibles en lecture. Les types des arguments et des
valeurs renvoyées sont vérifiés. `returns Nothing` permet une fonction sans
valeur de retour, appelée comme instruction autonome.

L'opérateur `==` compare les valeurs de même type. La comparaison d'identité
`===` n'est pas encore implémentée.

Les objets, les imports, la compilation native et la machine virtuelle restent
à implémenter par étapes.

## Lancer le prototype

Depuis la racine du dépôt :

```bash
python -m pip install -e .
nova examples/hello.nova
python -m unittest discover -s tests
```
