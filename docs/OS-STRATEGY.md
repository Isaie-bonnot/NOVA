# Cible système et développement de NovaOS

## Objectif

NOVA doit être un langage généraliste capable, à terme, de servir au développement d'applications ordinaires et de composants bas niveau pour un système d'exploitation comme NovaOS.

Le prototype actuel est un interpréteur bootstrap exécuté par Python. Une chaîne de compilation native et une cible système dédiée sont indispensables avant tout usage comme langage de noyau.

## Deux environnements d'exécution

### Profil application
- Exécution sur un système existant.
- Bibliothèque standard et services du système disponibles.
- Accès contrôlé aux fichiers, processus, réseau, interface graphique et périphériques.
- Gestion mémoire automatique par défaut, selon les garanties du runtime.
- Bytecode/VM ou code natif selon la cible.

### Profil système (freestanding)
- Aucun système d'exploitation hôte requis à l'exécution.
- Aucune dépendance implicite à Python, libc ou à une bibliothèque standard complète.
- Point d'entrée et conventions d'appel explicitement définis par la cible.
- Contrôle des sections mémoire, de l'alignement et des représentations binaires.
- Accès matériel via des interfaces et primitives bas niveau clairement délimitées.
- Possibilité d'appeler de l'assembleur et du C pour les opérations spécifiques à l'architecture.
- Pas de ramasse-miettes, de threads ou d'allocations dynamiques supposés disponibles avant leur initialisation.

Le profil système doit rendre les dépendances visibles : un service du noyau ne peut pas être utilisé avant son initialisation.

## Types entiers de taille fixe (première capacité système)

Le bootstrap reconnaît désormais les types entiers `u8`, `u16`, `u32`, `u64`, `i8`, `i16`, `i32` et `i64` dans les signatures de fonctions et les propriétés de types personnalisés.

- `uN` représente un entier non signé sur N bits ; `iN` un entier signé en complément à deux.
- Les appels de fonctions et les valeurs de propriétés sont contrôlés à l'exécution : une valeur hors plage est rejetée, jamais tronquée silencieusement.
- Les expressions numériques NOVA restent de type générique `$` ; elles peuvent alimenter un champ entier fixe, avec validation de plage au point d'entrée.
- Les conversions explicites, la sémantique de débordement des opérations, les pointeurs et les adresses restent à spécifier avant toute utilisation matérielle réelle.

Exemple de contrat de données :

```nova
type UefiMemoryRegion {
    physical_base: u64
    length: u64
    kind: u32
    attributes: u64
}

fn frame_is_valid(address: u64) returns Boolean {
    result address > <$0>
}
```

Cette étape fournit des types de données de largeur connue, pas encore un accès mémoire brut ni une ABI native.

## Capacités de langage à ajouter

1. Compilation native : génération d'un format objet et liaison avec un linker adapté.
2. Modèle mémoire : pointeurs/références, alignement, structures à disposition définie et opérations atomiques (les types entiers fixes sont maintenant disponibles dans le bootstrap).
3. Contrôle bas niveau : blocs unsafe ou équivalent, avec règles strictes et diagnostics.
4. Interopérabilité ABI : conventions d'appel, symboles exportés/importés et liaison C.
5. Organisation du binaire : sections, point d'entrée, symboles, options de linkage et script de liaison.
6. Concurrence : primitives atomiques et synchronisation utilisables sans runtime lourd.
7. Gestion des erreurs : comportement déterministe compatible avec un environnement sans exceptions ni allocation implicite.
8. Pilotes : interfaces permettant d'isoler le matériel et de tester les pilotes indépendamment du noyau.

Les détails de syntaxe ne sont pas figés. Ils devront être spécifiés et testés avant d'être considérés comme disponibles.

## Architecture de compilation envisagée

```text
Code NOVA
   |
   v
Lexer -> Parser -> AST -> Analyse sémantique
                         |
                         v
                  Représentation IR
                         |
             +-----------+-----------+
             |                       |
             v                       v
        Bytecode / VM           Code natif
                                     |
                              Objet + linker
                                     |
                         Binaire application ou noyau
```

La VM convient au développement rapide et aux applications. Elle ne constitue pas, à elle seule, une solution de démarrage d'un noyau bare-metal. La cible système doit produire un binaire natif conforme à l'architecture matérielle et à son protocole de démarrage.

## Stratégie réaliste pour NovaOS

NOVA n'a pas besoin de tout remplacer dès le premier jour. Une première version de NovaOS peut utiliser une chaîne de démarrage et quelques composants bas niveau écrits en assembleur ou en C, puis intégrer progressivement des modules NOVA natifs.

1. Stabiliser le langage et son analyse sémantique.
2. Définir une représentation intermédiaire indépendante de la machine.
3. Construire le bytecode et la VM pour les applications.
4. Définir une première cible native documentée (architecture et format binaire).
5. Ajouter les primitives mémoire, ABI et interopérabilité nécessaires au profil système.
6. Compiler un petit programme freestanding et le tester dans un émulateur.
7. Développer progressivement les composants du noyau et les pilotes.
8. Ajouter les services de haut niveau et l'interface graphique.
9. Réduire les composants écrits en C/assembleur uniquement lorsque les équivalents NOVA sont fiables.

## Critères de validation
- Spécification précise.
- Tests unitaires et tests de compilation.
- Au moins un exemple reproductible.
- Validation sur la cible ou dans un émulateur adapté.
- Diagnostics en cas d'utilisation invalide.

## Limites actuelles

Le prototype NOVA possède un lexer, un parser, un AST, un interpréteur, une première analyse sémantique et des types entiers fixes avec contrôle de plage à l'exécution. Il sait aussi calculer la taille, l'alignement et les offsets de structures composées de types entiers fixes. Il ne possède pas encore de compilateur natif, de VM, d'ABI, de modèle de pointeurs ou de cible freestanding. Il ne peut donc pas encore compiler ni démarrer NovaOS.


## Régions de mémoire native

Le bootstrap peut réserver un bloc de mémoire native dans le processus hôte avec :

- `native_region(taille, <@read_write|read_only|write_only>)` crée une région initialisée à zéro ;
- `native_region_size(region)` retourne sa taille ;
- `native_region_read(region, offset, longueur)` copie les octets lus vers une liste NOVA ;
- `native_region_write(region, offset, octets)` écrit une liste d'octets dans la région ;
- `native_region_free(region)` libère explicitement le bloc.

Les accès vérifient les permissions, les limites, la validité des octets et l'état de la région. La taille maximale d'une allocation est limitée à 64 Mio dans ce prototype. Toute utilisation après libération est rejetée. Les adresses brutes ne sont pas exposées par cette API.

**Limite importante :** il s'agit bien d'une allocation native dans la mémoire du processus qui exécute l'interpréteur Python, via son interface native `ctypes`. Ce n'est pas encore une allocation contrôlée par le noyau NovaOS, ni une adresse physique, ni une API de pilote. Le compilateur NOVA natif et la cible freestanding restent nécessaires pour gérer directement la mémoire de NovaOS.

Exemple :

```nova
region = native_region(<$16>, <@read_write>)
native_region_write(region, <$0>, list { <$78>, <$79>, <$90>, <$65> })
header = native_region_read(region, <$0>, <$4>)
native_region_free(region)
```

## Calcul de disposition mémoire des structures

Les types personnalisés composés uniquement de champs entiers fixes (`u8` à `u64`, `i8` à `i64`) ou d'autres structures compatibles peuvent maintenant être interrogés avec :

- `size_of(<@Type>)` : taille totale en octets ;
- `align_of(<@Type>)` : alignement naturel requis ;
- `offset_of(<@Type>, <@champ>)` : position du champ en octets depuis le début.

Le calcul applique un alignement naturel de chaque champ, puis un arrondi de la taille finale à l'alignement maximal de la structure. Les structures imbriquées sont prises en charge. Les champs texte, nombres génériques (`$`), listes, champs dynamiques et types récursifs sont refusés : leur représentation binaire n'est pas encore spécifiée.

Exemple :

```nova
type UefiMemoryRegion {
    kind: u32
    physical_base: u64
    length: u64
    attributes: u64
}

bytes = size_of(<@UefiMemoryRegion>)
base_offset = offset_of(<@UefiMemoryRegion>, <@physical_base>)
```

Ces fonctions décrivent une disposition logique calculée par le bootstrap ; elles ne lisent ni n'écrivent la mémoire physique et ne garantissent pas encore la compatibilité avec une ABI native particulière.


## Références de variables dans le bootstrap

Le bootstrap interprété propose une première abstraction de référence :

```nova
value = <$10>
pointer = ref(value)
before = deref(pointer)
store(pointer, <$25>)
after = value
```

- `ref(variable)` crée une référence vers une variable existante ;
- `deref(reference)` lit la valeur référencée ;
- `store(reference, value)` modifie la variable d'origine, avec vérification du type dynamique ;
- une référence vers une constante est refusée ;
- une référence vers une variable supprimée ou une portée locale terminée devient invalide ;
- les fonctions peuvent recevoir un paramètre de type `Pointer`.

**Limite essentielle :** il s'agit d'une référence symbolique gérée par l'interpréteur Python. Elle ne contient pas d'adresse numérique, ne permet pas de lire/écrire la RAM physique et ne peut pas encore être utilisée pour un pilote ou un noyau. Les pointeurs natifs typés, l'arithmétique de pointeurs, les règles de durée de vie complètes et les blocs `unsafe` restent à concevoir.


## Introspection de la disposition des champs

Le bootstrap expose aussi deux requêtes par champ :

```nova
field_size = field_size_of(<@Packet>, <@checksum>)
field_alignment = field_align_of(<@Packet>, <@checksum>)
```

Elles renvoient respectivement la taille et l'alignement du champ, y compris lorsqu'il s'agit d'une structure imbriquée. Comme `size_of`, `align_of` et `offset_of`, ces valeurs suivent actuellement le modèle logique d'alignement naturel du bootstrap. Elles ne constituent pas encore une garantie ABI pour une architecture ou un compilateur natif donné.

## Références en lecture seule

Le bootstrap expose `ref_const(variable)` pour créer une référence qui ne permet que la lecture. Son type statique est `ConstPointer`, accepté par `deref` et les paramètres de fonction déclarés `ConstPointer`. `store` exige un `Pointer` modifiable et refuse les références en lecture seule à l'exécution. Une constante peut ainsi être référencée en lecture seule, sans ouvrir de chemin de modification indirecte. Ces références restent symboliques et limitées à la durée de vie de leur portée : elles ne sont pas des adresses natives.

## Pointeurs typés symboliques

Le bootstrap ajoute `ref_as(variable, <@u32>)` et `ref_const_as(variable, <@u32>)` pour associer explicitement une référence à un entier de largeur fixe. Les types de paramètres correspondants sont `Pointer_u32` et `ConstPointer_u32` (même convention pour `u8`, `u16`, `u64`, `i8`, `i16`, `i32`, `i64`). `deref` conserve le type pointé et `store` vérifie les bornes du type avant l'écriture. Ces pointeurs restent des références symboliques à des variables, pas des adresses natives.


Les types de pointeurs typés sont vérifiés à la frontière des appels de fonctions : un `Pointer_u32` ne doit pas être accepté comme `Pointer_i32`, et un `ConstPointer_u32` ne peut pas être transmis à un paramètre modifiable. L'analyse vérifie également la compatibilité du type de la variable référencée et des valeurs proposées à `store`. Le runtime répète les contrôles de bornes pour rester défensif.


## Références typées vers les champs

Un pointeur typé vers une structure peut produire une référence vers un champ avec `field_ref(pointer, <@champ>)`. Le type du champ est conservé dans le pointeur obtenu ; les champs entiers de largeur fixe et les champs qui sont eux-mêmes des structures sont adressables. L'opération peut être répétée pour traverser des structures imbriquées. Un pointeur constant produit uniquement des références constantes. Ces références restent symboliques, attachées à la durée de vie de la portée de la variable racine, et ne représentent pas encore un décalage mémoire ou une adresse native.


## Opérations binaires sur entiers de largeur fixe

NOVA expose `bit_and`, `bit_or`, `bit_xor` et `bit_not`, ainsi que `shift_left` et `shift_right`. Ces opérations exigent un entier signé ou non signé de largeur fixe ; les opérations binaires à deux opérandes imposent le même type. Les décalages vérifient que le nombre de bits est compris entre zéro et largeur moins un. Les décalages à gauche conservent les bits de largeur fixe (troncature modulo la largeur), tandis que les décalages à droite sont arithmétiques pour les types signés et logiques pour les types non signés. Elles servent notamment à manipuler des masques et des drapeaux de registres ; elles ne donnent pas encore accès aux registres matériels.


## Manipulation de champs de bits

Les fonctions `bit_test`, `bit_set`, `bit_clear` et `bit_toggle` permettent de lire ou modifier un bit individuel. `extract_bits(value, offset, width)` extrait un champ, tandis que `insert_bits(value, offset, width, field)` remplace ce champ après vérification de sa capacité. Les offsets et largeurs sont contrôlés à l'exécution ; les plages qui dépassent la largeur du type sont refusées. Ces fonctions manipulent des valeurs en mémoire du programme, pas directement des registres matériels.


## Conversion d’ordre des octets

Le bootstrap expose `byte_swap(valeur)` pour inverser l’ordre des octets d’un entier de largeur fixe (`u16` à `u64`, `i16` à `i64`, ainsi que `u8`/`i8`, pour lesquels l’opération est sans effet). Le résultat conserve exactement le type signé ou non signé d’origine. Pour les entiers signés, les bits sont inversés sur la largeur déclarée puis réinterprétés en complément à deux.

Cette primitive est indépendante de l’endianness de la machine hôte : elle effectue explicitement un échange d’octets. Elle constitue une brique pour les conversions de protocoles et formats binaires ; les fonctions de sérialisation/désérialisation en tableaux d’octets et les conventions propres à une cible native restent à implémenter.


## Sérialisation des entiers en octets

Le bootstrap expose quatre conversions explicites :

- `to_le_bytes(value)` et `to_be_bytes(value)` transforment un entier de largeur fixe en liste d’octets ;
- `from_le_bytes(bytes, <@u32>)` et `from_be_bytes(bytes, <@u32>)` reconstruisent un entier selon l’ordre des octets et le type cible demandé.

La taille de la liste doit correspondre exactement à la largeur du type (par exemple quatre octets pour `u32`). Chaque élément doit être un entier compris entre 0 et 255. Les types signés utilisent une représentation en complément à deux. Ces primitives manipulent des listes NOVA dans le bootstrap interprété ; elles ne lisent pas directement la mémoire ni les périphériques et ne remplacent pas encore une couche native de sérialisation.


## Tampons binaires contrôlés

Le bootstrap ajoute quatre primitives qui manipulent une liste d'octets comme tampon binaire :

- `buffer_size(buffer)` renvoie le nombre d'octets ;
- `buffer_read(buffer, offset, length)` renvoie une copie de la zone demandée ;
- `buffer_write(buffer, offset, bytes)` remplace une zone existante sans changer la taille ;
- `buffer_append(buffer, bytes)` ajoute des octets à la fin.

Les offsets et longueurs doivent être des entiers positifs ou nuls. Les lectures et écritures hors limites sont refusées. Chaque octet doit être compris entre 0 et 255. Une écriture ne peut pas agrandir implicitement le tampon : il faut utiliser `buffer_append` explicitement.

Exemple :

```nova
packet = list { <$0>, <$0>, <$0>, <$0> }
buffer_write(packet, <$1>, to_le_bytes(<$4660>))
header = buffer_read(packet, <$0>, <$3>)
size = buffer_size(packet)
```

Cette API facilite la construction et l'analyse de structures binaires, mais son stockage repose encore sur les listes de l'interpréteur Python. Elle ne représente pas une adresse mémoire native et n'autorise aucun accès matériel direct.


## Lecture et écriture d'entiers dans un tampon

Deux primitives supplémentaires évitent les conversions manuelles :

- `buffer_read_int(buffer, offset, <@u32>, <@little>)` lit un entier typé à l'offset indiqué ;
- `buffer_write_int(buffer, offset, valeur, <@big>)` écrit un entier en conservant sa largeur et son signe.

Les types pris en charge sont `u8/u16/u32/u64` et `i8/i16/i32/i64`. L'ordre des octets doit être `<@little>` ou `<@big>`. Les opérations vérifient la largeur disponible et refusent les accès hors limites. L'écriture remplace uniquement les octets de la zone ciblée.

Ces fonctions restent exécutées par l'interpréteur et sur des listes d'octets ; elles ne constituent pas encore des accès mémoire natifs.
