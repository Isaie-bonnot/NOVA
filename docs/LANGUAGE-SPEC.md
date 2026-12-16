# Spécification de NOVA — brouillon

> Version de travail. Ce document rassemble les décisions déjà prises pendant la conception. Il ne constitue pas encore une spécification complète : certains points sont volontairement marqués « à définir ».

## 1. Identité et objectifs

NOVA est un langage généraliste, à typage fort, avec un modèle d'exécution hybride. Il vise plusieurs plateformes et plusieurs domaines : web, applications, systèmes, jeux et bibliothèques.

Objectifs techniques retenus :
- interprétation pendant le développement et compilation pour les performances ;
- sorties natives et bytecode exécuté par une machine virtuelle ;
- gestion mémoire automatique par défaut, avec contrôle manuel possible ;
- multithreading et programmation asynchrone ;
- gestionnaire officiel de paquets ;
- tests, couverture de code, débogueur et diagnostics détaillés ;
- auto-hébergement du compilateur à terme.

## 2. Fichiers et formats

- Un fichier principal déclare son format.
- Un projet peut avoir plusieurs points d'entrée principaux, par exemple pour des cibles différentes.
- Un fichier secondaire peut hériter du format de son fichier principal.
- Les blocs utilisent les accolades `{}`.
- Les formats prédéfinis et les formats personnalisés sont prévus. La liste définitive des formats reste à confirmer.

Exemple conceptuel, non définitif :

```nova
format = <web>
```

## 3. Syntaxe générale

### Commentaires

Commentaire sur une ligne :

```nova
# commentaire #
```

Commentaire multiligne :

```nova
#! commentaire
   sur plusieurs lignes !#
```

### Sensibilité à la casse

Les identifiants sont sensibles à la casse : `nom`, `Nom` et `NOM` sont différents.

### Séparation des instructions

Les retours à la ligne séparent les instructions. Les points-virgules ne sont pas requis.

### Valeurs

Les chaînes utilisent le préfixe `@` et les nombres le préfixe `# Spécification de NOVA — brouillon

> Version de travail. Ce document rassemble les décisions déjà prises pendant la conception. Il ne constitue pas encore une spécification complète : certains points sont volontairement marqués « à définir ».

## 1. Identité et objectifs

NOVA est un langage généraliste, à typage fort, avec un modèle d'exécution hybride. Il vise plusieurs plateformes et plusieurs domaines : web, applications, systèmes, jeux et bibliothèques.

Objectifs techniques retenus :
- interprétation pendant le développement et compilation pour les performances ;
- sorties natives et bytecode exécuté par une machine virtuelle ;
- gestion mémoire automatique par défaut, avec contrôle manuel possible ;
- multithreading et programmation asynchrone ;
- gestionnaire officiel de paquets ;
- tests, couverture de code, débogueur et diagnostics détaillés ;
- auto-hébergement du compilateur à terme.

## 2. Fichiers et formats

- Un fichier principal déclare son format.
- Un projet peut avoir plusieurs points d'entrée principaux, par exemple pour des cibles différentes.
- Un fichier secondaire peut hériter du format de son fichier principal.
- Les blocs utilisent les accolades `{}`.
- Les formats prédéfinis et les formats personnalisés sont prévus. La liste définitive des formats reste à confirmer.

Exemple conceptuel, non définitif :

```nova
format = <web>
```

## 3. Syntaxe générale

### Commentaires

Commentaire sur une ligne :

```nova
# commentaire #
```

Commentaire multiligne :

```nova
#! commentaire
   sur plusieurs lignes !#
```

### Sensibilité à la casse

Les identifiants sont sensibles à la casse : `nom`, `Nom` et `NOM` sont différents.

### Séparation des instructions

Les retours à la ligne séparent les instructions. Les points-virgules ne sont pas requis.

### Valeurs

, à l'intérieur de chevrons. L'opérateur `+` concatène deux textes ou additionne deux nombres ; le mélange des deux types est refusé :

```nova
nom = <@Isaïe>
age = <$14>
```

Les valeurs personnalisées n'ont pas de préfixe et doivent être déclarées dans la configuration du format :

```nova
etat = <actif>
```

L'opérateur `+` concatène deux textes ou additionne deux nombres ; les types
doivent correspondre. Les détails d'échappement des caractères spéciaux dans
les chaînes restent à définir.

## 4. Variables et constantes

Une variable est créée par affectation :

```nova
nom = <@Isaïe>
age = <$14>
```

- Le type d'une variable est fixé à sa création.
- Les constantes utilisent `const nom = valeur` et ne peuvent pas être réaffectées ni supprimées.
- Les portées locales et globales existent.
- Dans une fonction, `global nom` déclare explicitement une variable globale à modifier ou supprimer.
- `delete nom` supprime une variable de la portée correspondante.

Exemple :

```nova
const VERSION = <@1.0>
compteur = <$0>

fn incrementer() returns Nothing {
    global compteur
    compteur = compteur + <$1>
}

incrementer()
```

## Introspection mémoire des champs

En plus de `size_of(type)`, `align_of(type)` et `offset_of(type, champ)`, le bootstrap propose :

- `field_size_of(type, champ)` : taille du champ ;
- `field_align_of(type, champ)` : alignement du champ.

Ces fonctions acceptent le nom du type et du champ sous forme de texte. Elles prennent en charge les champs entiers fixes et les structures imbriquées calculables. Le modèle reste logique et indépendant d'une ABI native précise.

## Références et pointeurs — état du bootstrap

Le bootstrap possède une abstraction interprétée de référence :

```nova
value = <$10>
pointer = ref(value)
copy = deref(pointer)
store(pointer, <$20>)
```

`ref` accepte uniquement une variable, `deref` lit la valeur référencée et `store` modifie la variable d'origine. Le type `Pointer` peut être utilisé dans une signature de fonction. Les références aux constantes sont interdites et les références aux variables locales expirent avec leur portée.

Cette abstraction ne représente pas encore une adresse machine. Elle ne définit ni pointeurs bruts, ni arithmétique de pointeurs, ni accès mémoire physique, ni ABI. Ces fonctionnalités nécessiteront une cible native et des règles explicites de sûreté mémoire.

## 5. Fonctions

Les fonctions sont déclarées avec `fn`. Les paramètres sont typés explicitement et le type de retour est annoncé avec `returns`.

```nova
fn additionner(a: $, b: $) returns $ {
    result a + b
}
```

Une fonction sans valeur de retour déclare `returns Nothing`.

Décisions retenues :
- récursivité autorisée ;
- fonctions anonymes non prévues ;
- surcharge autorisée lorsque les types des paramètres diffèrent ;
- paramètres par défaut autorisés sur les paramètres finaux ;
- arguments nommés autorisés lors de l'appel.

Le prototype prend en charge les surcharges, les paramètres par défaut et les
arguments nommés :

```nova
fn multiplier(a: $, b: $ = <$2>) returns $ {
    result a * b
}

a = multiplier(<$3>)
b = multiplier(b = <$4>, a = <$3>)
```

Les arguments positionnels doivent précéder les arguments nommés. Les valeurs
par défaut sont évaluées dans la portée de la fonction, après les paramètres
précédents. Lorsqu'un argument de type personnalisé correspond à plusieurs
surcharges liées par héritage, la surcharge la plus spécifique est choisie.
Si plusieurs types parents incomparables correspondent, l'appel reste ambigu.

## Modules

Le prototype prend en charge les modules locaux placés dans le même dossier que
le fichier principal. Un fichier `outils.nova` est importé avec `import outils`.
Seules les fonctions explicitement exportées sont accessibles depuis le module
importateur. Les appels utilisent la notation qualifiée :

```nova
# main.nova
import outils

resultat = outils.doubler(<$5>)
```

```nova
# outils.nova
export fn doubler(nombre: $) returns $ {
    result nombre * <$2>
}
```

Le chargeur vérifie l'existence du fichier, refuse les chemins qui sortent du
dossier du projet et exige que les déclarations d'un module soient exportées.
Les fonctions exportées d'un même module peuvent s'appeler entre elles. Les
imports imbriqués sont pris en charge : un module peut importer un autre module
du même dossier, et les appels utilisent le chemin qualifié, par exemple
`calculs.outils.doubler(...)` depuis le fichier principal. Les modules sont
chargés une seule fois par espace de noms et les cycles d'import sont détectés
avec un message d'erreur explicite.

Les exports de types et de variables ainsi que les chemins de sous-dossiers ne
sont pas encore pris en charge.

## 6. Objets et types personnalisés

Les types personnalisés utilisent provisoirement cette syntaxe :

```nova
type Utilisateur {
    nom: @
    age: $
}

utilisateur = Utilisateur {
    nom = <@Isaie>
    age = <$15>
}

nom = get(utilisateur, <@nom>)

utilisateur {
    age = <$16>
}
```

Toutes les propriétés déclarées sont obligatoires à la création. Les valeurs
sont vérifiées selon leur type. Les types personnalisés peuvent également être
utilisés comme types de propriétés et dans les signatures de fonctions.

Accès et modification :
- lecture d'une propriété avec `get(objet, <@propriete>)` ;
- modification avec un bloc portant le nom de l'objet.

Comparaison :
- `==` compare les valeurs ;
- `===` compare l'identité des objets.

Le prototype prend en charge les propriétés typées, les objets imbriqués,
l'accès/mutation des propriétés, les méthodes et l'héritage multiple. Un type
peut hériter d'un ou plusieurs parents avec
`type Enfant extends ParentA, ParentB { ... }`. Les propriétés des parents
sont obligatoires à la création de l'enfant et restent accessibles avec
`get`. Une propriété héritée ne peut pas être redéclarée. Si plusieurs parents
déclarent une propriété de même nom et de même type, elle est fusionnée ; si
leurs types diffèrent, le chargement du programme échoue avec un conflit
explicite. Pour les méthodes, l'ordre de résolution est : type enfant, puis
parents de gauche à droite et leurs ancêtres. Une méthode déclarée dans l'enfant
remplace donc celle des parents.

Les méthodes sont déclarées au niveau principal avec la forme
`fn Type.methode(...)` et sont appelées depuis une instance avec
`objet.methode(...)`. L'instance est automatiquement disponible dans le corps
de la méthode sous le nom `self` ; il ne faut donc pas la déclarer dans les
paramètres. Les méthodes acceptent la surcharge par types de paramètres.

Les niveaux de visibilité et les constructeurs personnalisés restent à
implémenter. La visibilité par défaut prévue reste `private`.

## 7. Conditions et erreurs

- Conditions : `if` / `else`.
- Opérateurs booléens : `and`, `or`, `not`.
- Booléens : `true`, `false`.
- Gestion des erreurs : blocs `check` et `error`.

Le prototype intercepte les erreurs d'exécution NOVA dans le bloc `check` et
exécute le bloc `error` si nécessaire. Le texte de l'erreur est exposé
temporairement dans `error_message`.

```nova
check {
    resultat = <$10> / <$0>
} error {
    message = error_message
}
```

## 8. Boucles et listes

Boucles retenues :
- `loop element in collection` pour parcourir une collection ;
- `times` pour répéter un nombre défini de fois ;
- `while` pour une boucle conditionnelle ;
- `break` pour sortir de la boucle courante ;
- `skip` pour passer à l'itération suivante.

Le prototype prend maintenant en charge ces cinq constructions. Exemple :

```nova
nombres = list { <$1>, <$2>, <$3> }
somme = <$0>

loop element in nombres {
    if element == <$2> {
        skip
    }
    somme = somme + element
}
```

Les listes utilisent un bloc `list`. Elles peuvent être homogènes ou hétérogènes selon leur type déclaré. L'indexation utilise des accolades, par exemple `nombres{0}`. L'ajout d'un élément utilise un bloc avec `add`.

La syntaxe définitive des types de listes et les règles d'indexation restent à préciser.

## 9. Modules

- Import : `import nom_module`.
- Export : `export`.

## 10. À définir avant une spécification stable

- grammaire complète et priorités des opérateurs ;
- syntaxe exacte des formats et de leur configuration ;
- déclaration et syntaxe des types de listes ;
- niveaux de visibilité et règles de redéfinition des propriétés et méthodes héritées ;
- règles précises de conversion et d'inférence des types ;
- modèle exact des exceptions et erreurs ;
- bibliothèques standard et API ;
- règles mémoire et sécurité détaillées ;
- système de paquets et de dépendances ;
- cibles et ABI de compilation ;
- syntaxe exacte de `async` / `await` et des threads ;
- syntaxe concrète du système de tests, du débogueur et des métadonnées.

Les exemples de ce document sont des exemples de conception, pas encore une grammaire validée par un compilateur.

## 11. Décisions sur l'écosystème (questions 71 à 90)

Les points suivants sont des objectifs fonctionnels validés. Ils ne signifient pas que toutes les API, syntaxes ou implémentations sont déjà définies.

### Qualité, documentation et dépendances
- Suite de tests complète : tests unitaires, tests d'intégration, exécution automatisée et mesure de couverture.
- Documentation intégrée au code et génération automatique de documentation.
- Formats d'export prévus : TXT en priorité, ainsi que HTML, PDF et autres formats à préciser.
- Bibliothèques officielles et externes autorisées, avec contrôles de sécurité et de compatibilité.

### Interfaces, données et réseau
- Système GUI intégré, avec création d'interfaces et adaptation aux plateformes ciblées ; bibliothèques externes également utilisables.
- Accès intégré aux bases de données, avec prise en charge envisagée de SQLite, PostgreSQL, MySQL et d'autres moteurs ; gestion des connexions, requêtes et accès sécurisés.
- Fonctionnalités réseau : HTTP/HTTPS, WebSocket, TCP/UDP, création et consommation d'API, gestion sécurisée des connexions.

### Système et outils
- Gestion des fichiers et dossiers, formats courants (JSON, XML, CSV…), compression, métadonnées et permissions.
- Outils CLI pour créer des commandes, traiter arguments et options, interagir avec l'utilisateur et personnaliser les sorties.
- Gestion des processus, tâches en arrière-plan, communication interprocessus, événements et ressources.
- API de dates, heures, durées, fuseaux horaires, calendriers, minuteries, planification et synchronisation.

### Visualisation et internationalisation
- Graphiques et visualisations 2D/3D, animations et intégration possible de bibliothèques externes.
- Internationalisation fondée sur Unicode, traductions dynamiques, formats régionaux et adaptation à la langue du système.

### Sécurité et performances
- Sécurité avancée : permissions, contrôle des accès, sandbox, gestion des secrets, analyse de sécurité et protections configurables.
- Performances : compilateur optimisant, profilage, détection des ralentissements, optimisation parallèle et réglages manuels.

### Maintenance, extensions et interopérabilité
- Mises à jour automatiques ou manuelles, versions, compatibilité, retour à une version précédente (rollback) et canal bêta.
- Système de plugins : création, installation, suppression, mise à jour, permissions et partage, avec compatibilité multiplateforme visée.
- Interopérabilité avec d'autres langages, notamment C, C++ et Python, appels entre langages, bibliothèques natives et projets multilangages.

### Distribution et environnement de développement
- Outils de compilation, packaging, installation, configuration et déploiement multiplateforme.
- **NovaCode** : IDE officiel inspiré de VS Code, avec éditeur NOVA, coloration syntaxique, autocomplétion, débogueur, terminal intégré, gestion de projets et extensions.
- Écosystème global : langage, compilateur/interpréteur, NovaCode, gestionnaire de paquets, bibliothèques officielles, documentation et outils de développement.

Ces objectifs devront être découpés en versions réalistes. La première version du langage ne cherchera pas à livrer simultanément toutes les fonctionnalités avancées.
