# NOVA Bootstrap — prototype 0.1

Ce dossier contient la première implémentation exécutable de NOVA, écrite en Python.
C'est un **prototype de bootstrap**, pas encore le compilateur final.

## Lancer un programme

Depuis la racine du dépôt :

```bash
python -m nova examples/hello.nova
```

Sous Windows, si `python` n'est pas disponible, essaie :

```powershell
py -m nova examples/hello.nova
```

## Lancer les tests

```bash
python -m unittest discover -s tests -v
```

## Architecture

- `nova/lexer.py` : transforme les caractères en tokens.
- `nova/parser.py` : transforme les tokens en instructions et expressions.
- `nova/ast.py` : définit la représentation du programme (AST).
- `nova/interpreter.py` : exécute l'AST.
- `nova/runner.py` : relie les étapes.
- `nova/__main__.py` : fournit la commande en ligne de commande.
- `tests/` : tests automatisés du prototype.
- `examples/` : programmes de démonstration.

## Sous-ensemble pris en charge

- Affectations : `nom = <@texte>` et `age = <$14>`.
- Booléens : `true` et `false`.
- Arithmétique : `+`, `-`, `*`, `/` et parenthèses.
- Comparaisons : `==`, `!=`, `<`, `<=`, `>`, `>=`.
- Appel intégré `print(valeur)`.
- Commentaires simples `# ... #` et multiligne `#! ... !#`.
- Type d'une variable fixe après sa création.

Les fonctions utilisateur, objets, listes, imports, blocs et la compilation ne sont pas encore implémentés.

## Choix provisoire

Python sert uniquement à amorcer NOVA et à rendre le prototype facile à tester.
L'objectif à long terme reste de réécrire le compilateur en NOVA (auto-hébergement).
La syntaxe et les API pourront évoluer avec la spécification.
