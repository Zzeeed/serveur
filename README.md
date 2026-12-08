# RT0705 - Gestion d'une vidéothèque

Projet RT0705, M1 RT (URCA).

Application web de gestion d'une collection de films en 3 tiers, avec Docker. Le projet est en deux dépôts :

- `rt0705-serveur` (ici) : le site web (tiers présentation), le Dockerfile et le docker-compose
- `rt0705-api` : l'API REST et la base MongoDB (tiers données)

Le détail de l'API et du format des données est dans le README de `rt0705-api`.

## Lancement

```bash
mkdir rt0705 && cd rt0705
git clone https://github.com/<compte>/rt0705-serveur.git serveur
git clone https://github.com/<compte>/rt0705-api.git API
cd serveur
docker compose up -d --build
```

Les dossiers doivent s'appeler `serveur` et `API` et être au même niveau, car le compose monte `../API/app`.

- site : http://10.11.11.177:5000
- API : http://10.11.11.177:5001/films
- mongo-express : http://10.11.11.177:8081 (admin / pass)

Au premier lancement, l'API remplit la base avec `data/videotheque.json`. `docker compose down -v` supprime la base pour repartir de zéro.

## 1. Modélisation

### Fonctionnalités

L'utilisateur peut :
- lister les films de sa collection
- consulter la fiche d'un film
- rechercher des films par titre, genre, support ou acteur
- ajouter un film
- modifier un film
- supprimer un film

Ce sont les opérations CRUD classiques.

### Acteurs et schéma général

- **Utilisateur** : il déclenche toutes les opérations.
- **Client** : affiche les pages et les formulaires, et transmet les demandes de l'utilisateur. Charge faible, c'est un client léger.
- **Serveur d'application** : reçoit les demandes du client, met en forme les données saisies, appelle le gestionnaire de données et construit la page de réponse. Charge moyenne.
- **Gestionnaire de données** : le seul à accéder au stockage. Il vérifie les données, fait les lectures et écritures et attribue un identifiant à chaque nouveau film. Charge faible à moyenne.
- **Stockage** : conserve la collection. Passif.

```mermaid
flowchart LR
    U["Utilisateur"] -->|"actions"| C["Client"]
    C -->|"demande, critères, formulaire"| S["Serveur d'application"]
    S -.->|"page"| C
    S -->|"opération + film ou critères"| G["Gestionnaire de données"]
    G -.->|"film(s) ou erreur"| S
    G <-->|"lecture / écriture"| D[("Stockage")]
```

Le client ne touche jamais aux données directement, tout passe par le serveur d'application puis par le gestionnaire. Entre le serveur d'application et le gestionnaire circulent les films, les critères de recherche et les comptes-rendus (succès ou erreur). Entre le client et le serveur d'application, ce sont les formulaires dans un sens et les pages dans l'autre.

### Données

Un film :

| Champ | Type | Exemple |
|---|---|---|
| id | entier, attribué par le système | 3 |
| titre | chaîne | Les Affranchis |
| realisateur | personne | Martin Scorsese |
| acteurs | liste de personnes, facultatif | Ray Liotta, Robert De Niro, Joe Pesci |
| annee | entier | 1990 |
| genre | chaîne | Policier |
| duree | entier en minutes, facultatif | 146 |
| support | DVD, Blu-ray ou Numérique | Blu-ray |

Une personne (réalisateur ou acteur) a un nom, obligatoire, et un prénom. Tous les champs du film sont obligatoires sauf `acteurs` et `duree`. La vidéothèque est l'ensemble des films.

J'ai repris la structure de l'exemple du cours : le réalisateur est un objet et les acteurs un tableau d'objets, plutôt que de simples chaînes. On peut ainsi chercher un film par le nom d'un de ses acteurs.

On manipule aussi :
- des critères de recherche (titre, genre, support, acteur), tous facultatifs. Le titre et l'acteur peuvent être partiels et les majuscules ne comptent pas ;
- un compte-rendu (succès + message), renvoyé en cas d'erreur ou après une suppression.

### Modèle d'exécution et échanges

J'ai choisi un modèle client/serveur synchrone : chaque acteur envoie sa requête et attend la réponse. Toutes les opérations suivent le même chemin, client, serveur d'application, gestionnaire, stockage, puis retour.

- **Lister / rechercher** : le client envoie les critères (éventuellement vides). Le gestionnaire renvoie les films correspondants triés par id, avec leur nombre.
- **Consulter** : le client envoie l'id. Le gestionnaire renvoie le film, ou une erreur s'il n'existe pas.
- **Ajouter** : le client envoie le formulaire. Le serveur d'application convertit l'année et la durée en entiers, et transforme la liste des acteurs (un par ligne) en tableau de personnes. Le gestionnaire vérifie les champs, donne au film l'id max + 1 et l'enregistre. En cas d'erreur, le formulaire est réaffiché avec les valeurs saisies.
- **Modifier** : comme l'ajout, mais le film existant est remplacé entièrement. L'id ne change pas.
- **Supprimer** : le client envoie l'id, le gestionnaire retire le film et renvoie un compte-rendu.

Exemple pour l'ajout :

```mermaid
sequenceDiagram
    actor U as Utilisateur
    participant C as Client
    participant S as Serveur d'application
    participant G as Gestionnaire de données
    participant D as Stockage

    U->>C: remplit le formulaire
    C->>S: champs du formulaire
    S->>S: conversion annee / duree, acteurs en tableau
    S->>G: ajouter(film)
    G->>G: vérification des champs
    G->>D: plus grand id ?
    D-->>G: id max
    G->>D: enregistre le film (id max + 1)
    G-->>S: film créé
    S-->>C: retour à la liste + message
    Note over S,G: si les données sont invalides, erreur et formulaire réaffiché
```

## 2. Architecture générale

Correspondance avec la modélisation :
- client : le navigateur
- serveur d'application : conteneur `serveur` (Flask + Jinja)
- gestionnaire de données : conteneur `api` (API REST Flask)
- stockage : conteneur `mongo` (MongoDB) avec le volume `mongo-data`

MongoDB stocke les documents en BSON, c'est-à-dire du JSON binaire, avec la même structure que le JSON échangé par l'API. Le fichier `videotheque.json` ne sert plus qu'à remplir la base au départ.

```mermaid
flowchart LR
    subgraph PC["PC"]
        NAV["Navigateur"]
        VSC["VSCode Remote-SSH"]
    end

    subgraph VM["VM rt0705 - Ubuntu 24.04 - 10.11.11.177"]
        subgraph NET["réseau videotheque-net"]
            SRV["serveur<br/>Flask + Jinja"]
            API["api<br/>API REST"]
            MDB[("mongo")]
            ME["mongo-express"]
        end
        VOL[("mongo-data")]
    end

    NAV -->|"HTTP 5000"| SRV
    NAV -->|"HTTP 8081"| ME
    VSC -->|"SSH 22"| VM
    SRV -->|"JSON - http://api:5000"| API
    API -->|"mongodb://mongo:27017"| MDB
    ME --> MDB
    MDB --- VOL
```

Partie système :
- le PC, avec le navigateur, VSCode (extension Remote-SSH) et OpenVPN pour accéder au lab RemoteLabz
- la VM Ubuntu 24.04 du lab M1RT RT0705 TP, avec Docker, Docker Compose et Git
- l'image `rt0705-flask` (python:3.12-slim + flask, requests, pymongo), utilisée par `serveur` et `api`. Le code est monté par un volume, donc pas besoin de reconstruire l'image quand on le modifie.
- les images officielles `mongo` et `mongo-express`

Partie réseau :
- le PC rejoint le réseau du lab (10.11.11.176/28) par le VPN, la VM est en 10.11.11.177
- je me connecte à la VM en SSH avec une clé ed25519
- les conteneurs sont sur le réseau bridge `videotheque-net` et se joignent par leur nom (`api`, `mongo`) grâce au DNS de Docker

| Conteneur | Port sur la VM | Port interne |
|---|---|---|
| serveur | 5000 | 5000 |
| api | 5001 | 5000 |
| mongo-express | 8081 | 8081 |
| mongo | aucun | 27017 |

Je ne publie pas le port de MongoDB : seuls les conteneurs du réseau peuvent accéder à la base. Le port de l'API est publié pour la tester avec curl. mongo-express et les identifiants root / example (ceux du cours) servent pour le TP, je ne les laisserais pas comme ça en production.

Volumes : `./app` pour le site, `../API/app` pour l'API, et `mongo-data` pour garder la base quand on recrée les conteneurs.

Le docker-compose crée tout d'un coup (réseau, volume, 4 conteneurs), dans l'ordre mongo, api, serveur grâce à `depends_on`.

## 3. Tiers présentation

```
serveur/
├── Dockerfile
├── docker-compose.yml
├── tests_flask/          pages de test du conteneur
└── app/
    ├── app.py            routes du site
    ├── api_client.py     appels à l'API
    ├── templates/
    │   ├── base.html     gabarit commun
    │   ├── liste.html
    │   ├── detail.html
    │   ├── formulaire.html
    │   └── erreur.html
    └── static/
        └── style.css
```

`app.py` contient les routes : chacune lit la requête du navigateur, appelle l'API via `api_client.py` et affiche un template.

`api_client.py` regroupe tous les appels à l'API avec `requests` : `lister_films`, `lire_film`, `ajouter_film`, `modifier_film` et `supprimer_film`. L'adresse de l'API vient de la variable d'environnement `API_URL`. Comme ça, les routes ne connaissent pas l'API directement.

| Route | Méthode | Page | Ce qu'elle fait | Appel API |
|---|---|---|---|---|
| / | GET | | redirige vers /films | |
| /films | GET | liste.html | liste + recherche | GET /films?titre=&genre=&support=&acteur= |
| /films/\<id\> | GET | detail.html | fiche du film | GET /films/\<id\> |
| /films/ajouter | GET | formulaire.html | formulaire vide | |
| /films/ajouter | POST | formulaire.html si erreur | ajoute puis revient à la liste | POST /films |
| /films/\<id\>/modifier | GET | formulaire.html | formulaire pré-rempli | GET /films/\<id\> |
| /films/\<id\>/modifier | POST | formulaire.html si erreur | modifie puis revient à la fiche | PUT /films/\<id\> |
| /films/\<id\>/supprimer | POST | | supprime puis revient à la liste | DELETE /films/\<id\> |

Le même formulaire sert pour l'ajout et la modification. Le réalisateur a deux champs (prénom et nom) et les acteurs une zone de texte, un par ligne. `app.py` coupe chaque ligne au premier espace : « Robert De Niro » donne le prénom Robert et le nom De Niro. La suppression se fait en POST et pas avec un lien, pour qu'une simple requête GET ne puisse pas supprimer de film. Si un film n'existe pas, `erreur.html` est affichée avec un code 404.

## 4. Mise en œuvre

Infrastructure :
1. lab M1RT RT0705 TP sur RemoteLabz, VM Ubuntu 24.04 avec OpenSSH
2. VSCode et l'extension Remote Development sur le PC
3. clé SSH : `ssh-keygen -t ed25519`, puis clé publique copiée dans `~/.ssh/authorized_keys` sur la VM
4. connexion de VSCode à la VM en Remote-SSH
5. vérification de docker, docker compose et git
6. création des deux projets `serveur` et `API`, publiés sur GitHub

Dockerfile :

```dockerfile
FROM python:3.12-slim
RUN pip install --no-cache-dir flask requests pymongo
RUN mkdir -p /app/templates /app/static
WORKDIR /app
EXPOSE 5000
CMD ["python", "app.py"]
```

`tests_flask/` contient les trois pages de test demandées : une page HTML simple, un formulaire avec sa page de traitement en Jinja, et un template qui affiche les films d'un fichier JSON.

Le mode debug de Flask est désactivé par défaut : il est piloté par la variable d'environnement `FLASK_DEBUG` du docker-compose (0 ou 1). Le débogueur de Flask permet d'exécuter du code depuis le navigateur, il ne doit pas rester actif sur un service accessible depuis le réseau. Sans lui, il faut faire `docker compose restart api` (ou `serveur`) après une modification du code.

Commandes utiles :

```bash
docker compose ps
docker compose logs -f api
docker compose down
docker compose down -v    # supprime aussi la base
```
