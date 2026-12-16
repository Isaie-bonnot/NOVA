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
Semantic    valide les déclarations, types et héritages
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
soustraction. Les parenthèses permettent de modifier cet ordre. Les variables conservent leur type après leur création. L'opérateur `+`
additionne deux nombres ou concatène deux textes ; les autres opérations
arithmétiques sont réservées aux nombres.

Les booléens `true` et `false` sont pris en charge, ainsi que les opérateurs
logiques `not`, `and` et `or` (avec `not` prioritaire sur `and`, puis `or`).
Les opérateurs logiques exigent des booléens ; les booléens ne sont pas acceptés
comme nombres dans les opérations arithmétiques.

Les blocs conditionnels `if/else` sont exécutés. La condition doit produire un
booléen et les blocs utilisent les accolades `{}`. Les blocs peuvent être
imbriqués.

Les boucles `times` (répétition d'un nombre entier de fois) et `while` (tant
qu'une condition booléenne reste vraie) sont également prises en charge. Le
prototype limite chaque boucle à 100 000 itérations pour éviter les blocages
accidentels.

Les fonctions typées sont prises en charge avec `fn`, des paramètres déclarés
(`nom: $` ou `nom: @`), un type de retour annoncé par `returns` et une
instruction `result`. Les fonctions peuvent être appelées avant leur déclaration
et s'appeler récursivement. Chaque appel possède son propre espace local ; les
variables globales sont accessibles en lecture. Les types des arguments et des
valeurs renvoyées sont vérifiés. `returns Nothing` permet une fonction sans
valeur de retour, appelée comme instruction autonome.

L'opérateur `==` compare les valeurs de même type. La comparaison d'identité
`===` vérifie que deux références désignent la même instance d'objet.

Les listes sont disponibles avec le littéral `list { ... }`, l'accès par
index `nombres{0}` et l'ajout via un bloc `nombres { add = ... }`. Le prototype
autorise provisoirement les listes hétérogènes, car la syntaxe des types de listes
n'est pas encore définie. Les index doivent être des entiers positifs ou nuls et
rester dans les limites de la liste.

Les boucles de parcours utilisent `loop element in nombres { ... }` pour
visiter chaque élément d'une liste. `break` quitte la boucle courante et
`skip` passe à l'itération suivante. Ces instructions fonctionnent également
dans les boucles `times` et `while`. Les boucles de parcours ont une limite de
100 000 itérations dans ce prototype.

Les constantes utilisent `const nom = valeur` et ne peuvent pas être
réaffectées ni supprimées. Dans une fonction, `global nom` autorise explicitement
la modification ou la suppression d'une variable globale. `delete nom` supprime
une variable de la portée correspondante ; une fonction doit déclarer `global`
avant de supprimer une variable globale.

Les types personnalisés utilisent `type Nom { propriete: Type }`. Les objets
sont créés avec `Nom { propriete = valeur }`. Toutes les propriétés héritées et
déclarées sont obligatoires et leurs types sont vérifiés. `get(objet,
<@propriete>)` lit une propriété ; un bloc `objet { propriete = valeur }` la
modifie. Les modifications sont validées intégralement avant application, afin
d'éviter un état partiellement modifié en cas d'erreur.

Les méthodes sont déclarées avec `fn Type.methode(...)` et appelées avec
`objet.methode(...)`. L'instance est disponible dans la méthode via `self`.
Les types prennent en charge l'héritage multiple avec
`type Enfant extends ParentA, ParentB { ... }`. Les propriétés identiques de
plusieurs parents sont fusionnées si leurs types correspondent ; les conflits
de types sont refusés. La résolution des méthodes privilégie le type enfant,
puis les parents de gauche à droite. Les appels surchargés choisissent le type
le plus spécifique ; les parents incomparables produisent une ambiguïté.

La gestion d'erreurs utilise `check { ... } error { ... }`. Si une erreur
d'exécution NOVA se produit dans le bloc `check`, le bloc `error` est exécuté.
Le texte de l'erreur est disponible temporairement dans `error_message`, puis
la variable est restaurée à son état précédent.

Les fonctions peuvent être surchargées lorsque leurs types de paramètres
diffèrent. Les paramètres finaux peuvent recevoir une valeur par défaut avec
`nom: $ = <$valeur>`. Les appels acceptent des arguments nommés, par exemple
`calculer(b = <$2>, a = <$1>)`. Les arguments positionnels doivent précéder
les arguments nommés.

Les modules locaux utilisent `import outils` et les fonctions exportées
utilisent `export fn`. Le chargeur prend en charge les imports imbriqués,
qualifie les appels par espace de noms, évite les chargements répétés et détecte
les cycles d'import. Les modules restent limités au dossier du fichier principal.

La compilation native, le bytecode et la machine virtuelle restent à
implémenter par étapes.

## Lancer le prototype

Depuis la racine du dépôt :

```bash
python -m pip install -e .
nova examples/hello.nova
python -m unittest discover -s tests
```


## Analyse sémantique

Le module `src/nova/semantic.py` réalise une première passe avant l'exécution
depuis la CLI. Il vérifie les déclarations de types, les types parents et les
cycles d'héritage, les types utilisés dans les propriétés et signatures, ainsi
que les signatures de fonctions dupliquées. Les contrôles du runtime restent
actifs comme seconde ligne de défense.

Cette première passe est volontairement limitée aux déclarations. L'inférence
de types des expressions, la résolution complète des noms et les diagnostics
avec fichier/colonne seront ajoutés progressivement.
