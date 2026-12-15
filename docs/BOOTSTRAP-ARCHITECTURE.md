# Architecture du compilateur bootstrap NOVA

## Objectif

Construire une première implémentation exécutable du langage afin de tester sa syntaxe et ses règles avant de développer le compilateur complet.

Python est utilisé comme langage hôte provisoire pour accélérer le prototypage. Ce choix ne change pas l'objectif d'auto-hébergement : à terme, le compilateur devra être réécrit en NOVA.

## Chaîne de traitement

```text
Code source .nova
       |
       v
     Lexer       -> tokens
       |
       v
     Parser      -> AST
       |
       v
Analyse sémantique -> vérification des noms et des types
       |
       v
  Interpréteur    -> exécution du programme
       |
       +----------> plus tard : bytecode / machine virtuelle
       |
       +----------> plus tard : compilation native
```

## Responsabilités

| Composant | Responsabilité | État |
|---|---|---|
| Lexer | Reconnaître les valeurs, identifiants, opérateurs et commentaires | Prototype |
| Parser | Construire les instructions et expressions selon la grammaire | Prototype |
| AST | Représenter le programme sans dépendre de sa mise en forme | Prototype |
| Analyse sémantique | Vérifier types, portées, fonctions et règles | À construire |
| Interpréteur | Exécuter le programme | Prototype limité |
| Bytecode / VM | Exécuter une représentation intermédiaire | À construire |
| Backend natif | Générer du code natif | À construire |

## Première tranche fonctionnelle

La première version du prototype vise volontairement un langage réduit :
- affectations simples ;
- valeurs texte `<@...>`, nombres `<$...>` et booléens ;
- opérations arithmétiques et comparaisons ;
- parenthèses ;
- appel intégré `print(...)` ;
- commentaires sur une ligne et multilignes.

Les fonctions, types personnalisés, objets, listes, conditions, boucles, modules, GUI, réseau et autres fonctionnalités de l'écosystème seront ajoutés par étapes, après définition de leur grammaire et de leurs tests.

## Principes de développement

1. Chaque fonctionnalité doit avoir une syntaxe documentée.
2. Chaque règle importante doit avoir au moins un test.
3. Les erreurs doivent indiquer le fichier et la position source dès que possible.
4. Le code du compilateur doit rester modulaire et lisible.
5. Les fonctionnalités ambitieuses de l'écosystème seront réparties en versions.
6. Le bootstrap Python est temporaire ; l'auto-hébergement reste un objectif de long terme.
