---
title: Journal des versions
description: Ce que chaque version de Redirect a changé, de la plus récente à la plus ancienne, et que faire quand une version casse quelque chose.
order: 8
---

Chaque version liste ce qui casse, ce qui est nouveau et ce qui est corrigé. Un changement incompatible dit toujours ce
que vous avez à faire ; les étapes elles-mêmes sont dans [Mettre à jour](upgrading.md).

Les versions 3.0.0 à 7.0.1 étaient des versions privées d'une application antérieure du même nom, bâtie sur un
framework de plugins. Elles n'ont jamais été publiques. La version 8.0.0 l'a réécrite en cette application autonome :
pour reprendre les liens d'une installation 7.0.1, voir
[Reprendre les liens d'une installation antérieure](upgrading.md#import-v7).

## Pas encore publié {#unreleased}

### Corrections {#unreleased-fixed}

- Une vérification des mises à jour à laquelle GitHub répond trop lentement s'arrête vraiment à sa limite de temps, et
  ne fait plus échouer les suivantes.

## 10.1.0 - 2026-12-21 {#v10-1-0}

### Nouveautés {#v10-1-0-new}

- Une vérification facultative des mises à jour : à la première connexion, Redirect demande s'il doit interroger GitHub
  une fois par jour pour savoir si une version plus récente existe, en n'envoyant que son numéro de version. Une
  version plus récente s'affiche dans la barre du haut, avec un lien vers sa page de publication. L'interrupteur et
  **Check now** sont dans Settings > Security.

### Corrections {#v10-1-0-fixed}

- Mise à jour de sécurité de la bibliothèque HTTP (urllib3 2.8.1) : un serveur malveillant ou compromis que Redirect
  contacte ne peut plus épuiser sa mémoire ni le bloquer avec une réponse piégée.

## 10.0.0 - 2026-12-11 {#v10-0-0}

### Changements incompatibles {#v10-0-0-breaking}

- Le fichier de la clé de stockage est obligatoire. Une nouvelle installation ne démarre pas sans
  `secrets/store_key` : créez-le comme dans [La clé de stockage](getting-started.md#store-key). Une installation dont
  la clé est encore dans le volume de données continue de démarrer, avec un avertissement : sortez-la avec
  `just store-key-migrate`, puis remettez les lignes `store_key` dans `compose.yml`, comme dans
  [Une clé de stockage dans le volume](upgrading.md#store-key-in-volume).
- Derrière un reverse proxy, `compose.proxy.yml` s'arrête si `MOONIE_REDIRECT_TRUSTED_PROXIES` ne donne pas l'adresse
  propre du proxy. Réglez-la avant de mettre à jour, comme dans
  [Derrière un reverse proxy](getting-started.md#behind-proxy).
- En venant d'une 9.x : videz `MOONIE_REDIRECT_IMAGE` dans `.env` (`MOONIE_REDIRECT_IMAGE=`). Un `.env` copié du
  `.env.example` d'une 9.x désigne l'ancienne image locale, qui continue de tourner et ne récupère jamais la 10.0.
  Voir [Passer à la version 10.0](upgrading.md#upgrade-10-0).

### Nouveautés {#v10-0-0-new}

- L'image est publiée pour linux/amd64 et linux/arm64 sur le registre de GitHub, et `compose.yml` la récupère. Mettre
  à jour, c'est `git pull` puis `docker compose up -d` ; en pile Portainer, changez la version de l'image et mettez la
  pile à jour en récupérant l'image.
- Les connexions refusées sont freinées par adresse de client (1 seconde, doublée jusqu'à 60 secondes), avec en plus
  une limite pour l'ensemble des adresses. Une adresse qui s'est connectée dans les 7 derniers jours n'est jamais
  retenue par cette limite.
- L'adresse de client qu'envoie un reverse proxy n'est crue que des proxys que vous nommez. Le journal signale un
  réseau de confiance trop large, et une adresse transmise par un proxy que vous n'avez pas nommé.
- `just store-key-rotate` scelle de nouveau tous les secrets enregistrés sous une nouvelle clé de stockage, et garde
  les anciennes clés à côté.

### Corrections {#v10-0-0-fixed}

- Un seul appareil du réseau qui répète un mot de passe faux ne bloque plus la connexion de tous les administrateurs.
- Les recettes de la clé de stockage lancent l'image que lance Docker Compose, pas une ancienne image locale.

## 9.4.0 - 2026-11-26 {#v9-4-0}

### Changements incompatibles {#v9-4-0-breaking}

- Un simple `docker compose up` publie désormais le port sur l'hôte, pour le réseau local en http simple. Une
  installation derrière un reverse proxy qui utilise le `compose.yml` du dépôt ajoute le fichier du proxy,
  `docker compose -f compose.yml -f compose.proxy.yml up -d` (ou `COMPOSE_FILE` dans `.env`), et règle
  `MOONIE_REDIRECT_HOST`. Voir [Choisir le mode](getting-started.md#mode).

### Nouveautés {#v9-4-0-new}

- L'IP du réseau local, sans reverse proxy, est le déploiement par défaut (`MOONIE_REDIRECT_PORT`,
  `MOONIE_REDIRECT_BIND`). La configuration du reverse proxy passe dans `compose.proxy.yml`, lancé par
  `just run-proxy`.
- Redirect se déploie avec Docker Compose seul ou en pile Portainer, sans just. Les fichiers de secrets peuvent être
  dans n'importe quel dossier de l'hôte (`MOONIE_REDIRECT_SECRETS_DIR`).
- Le guide a une page [Utilisation](usage.md) : l'interface d'administration écran par écran, en captures d'écran.

### Corrections {#v9-4-0-fixed}

- La page des réglages décrit le destinataire du webhook en termes généraux, pour n'importe quel service HTTP.

## 9.3.1 - 2026-11-24 {#v9-3-1}

### Nouveautés {#v9-3-1-new}

- Les entrées du menu latéral et ses boutons Settings et Log out partagent un même style, avec un seul fond pour la
  page en cours et un seul contour de focus pour le clavier.
- Redirect est sous licence AGPL-3.0-or-later et vient avec ce guide, en français et en anglais.

### Corrections {#v9-3-1-fixed}

- La page de connexion dit clairement qu'un mot de passe réglé dans les réglages l'emporte sur le fichier de mot de
  passe.

## 9.3.0 - 2026-11-24 {#v9-3-0}

### Nouveautés {#v9-3-0-new}

- La page Cloudflare passe dans les réglages, dans un onglet Cloudflare (noms, New host, Sync now, Compare). Les
  anciens favoris de `/admin/cloudflare` ouvrent cet onglet.
- Le menu latéral a une roue des réglages et un bouton Log out en bas à gauche, à la place de sa section
  Administration.

## 9.2.0 - 2026-11-24 {#v9-2-0}

### Changements incompatibles {#v9-2-0-breaking}

- Les secrets réglés dans les réglages sont scellés par une clé de stockage, que `compose.yml` lit dans un secret
  `store_key`. Créez ce secret avant de lancer cette version, comme dans [Les secrets](getting-started.md#secrets) et
  [Depuis une installation antérieure](upgrading.md#earlier-install). Sans les lignes `store_key` de `compose.yml`,
  l'application tire la clé dans le volume de données, sous le nom `store.key`, et une sauvegarde de ce volume contient
  alors les secrets et leur clé.
- Revenir à la 9.1 ignore tout ce qui a été réglé dans les réglages : connectez-vous alors avec le fichier de mot de
  passe, comme dans [Revenir en arrière](upgrading.md#rollback).

### Nouveautés {#v9-2-0-new}

- Une page de réglages en trois onglets : Security, Webhook & API, et Cloudflare.
- Changer le mot de passe et fermer toutes les sessions depuis les réglages. `just reset-password` efface un mot de
  passe oublié, et le fichier de mot de passe compte de nouveau.
- Des clés d'API avec des portées, acceptées par chaque point d'entrée de l'API.
- Un webhook : des événements signés pour chaque modification, renvoyés jusqu'à ce que le destinataire les prenne. Un
  destinataire qui répond 410 est désactivé.
- Le jeton Cloudflare et la limite d'éléments se règlent dans les réglages, sans redémarrer. Ce qui est réglé dans les
  réglages l'emporte sur les fichiers, qui restent en secours.

### Corrections {#v9-2-0-fixed}

- L'application s'arrête avec un message clair quand elle ne peut pas lire sa clé de stockage.

## 9.1.1 - 2026-11-24 {#v9-1-1}

### Nouveautés {#v9-1-1-new}

- Les pages d'administration ne proposent plus de redirection permanente (301) : les liens qui y sont faits répondent
  302. Un 301 existant est gardé quand vous l'enregistrez, et affiché en note. L'API accepte toujours les deux.

## 9.1.0 - 2026-11-24 {#v9-1-0}

La version 9.0.0 n'a pas été publiée seule : ses changements sont arrivés avec la 9.1.0 et sont listés ici.

### Changements incompatibles {#v9-1-0-breaking}

- L'interface d'administration a besoin de JavaScript dans le navigateur : activez-le dans le navigateur qui vous
  sert pour l'administration.
- Les pages d'administration de la 8.x que des scripts pouvaient appeler (`/admin/<section>/new`,
  `/admin/<section>/<id>`, `/admin/qrcodes/<id>.svg`) disparaissent : les scripts passent par l'API sous `/api`.

### Nouveautés {#v9-1-0-new}

- L'interface d'administration de la 7.0.1 revient : le cadre, les pages Links, NanoURLs et QR codes avec un aperçu
  en direct, les dialogues et leurs états.
- Les liens peuvent aussi répondre sur vos propres noms Cloudflare, servis par Cloudflare : la mise en place d'un nom
  par un plan que vous confirmez, une page pour les chemins inconnus, Sync now, Compare et les quotas. C'est facultatif
  et demande un jeton Cloudflare. Voir [Cloudflare](cloudflare.md).
- Chaque lien, NanoURL et QR code choisit son adresse : celle du réseau local ou un nom Cloudflare. Le QR code contient
  celle qui est choisie.
- Une modification qui arrêterait une adresse Cloudflare demande d'abord une confirmation.
- `just import-v7` reprend aussi les noms Cloudflare d'une installation 7.0.1.
- De nouveaux points d'entrée de l'API : `/api/cloudflare`, `GET /api/status` et `GET /api/session`.

### Corrections {#v9-1-0-fixed}

- Les sessions sont gardées par le serveur : la déconnexion et la limite de 12 heures valent pour toute copie du cookie,
  et restaurer une sauvegarde déconnecte tout le monde.
- Un nom fait seulement de caractères invisibles est refusé.
- Un fichier de secret qui commence par une marque d'ordre des octets est bien lu.
- Les visites n'attendent jamais Cloudflare.

## 8.1.0 - 2026-11-24 {#v8-1-0}

### Nouveautés {#v8-1-0-new}

- Un QR code peut être prévisualisé avant d'être enregistré, avec un bouton Preview.
- Le formulaire d'un nouveau lien propose un chemin aléatoire libre de 6 caractères, avec un bouton Suggest pour en
  avoir un autre.

### Corrections {#v8-1-0-fixed}

- Un formulaire envoyé avec une action qu'il ne propose pas est refusé.
- Le formulaire d'un QR code garde le logo tel qu'il est affiché.

## 8.0.0 - 2026-11-23 {#v8-0-0}

### Changements incompatibles {#v8-0-0-breaking}

- Redirect est réécrit en application autonome, sans framework dessous. Reprenez les liens d'une installation 7.0.1
  avec `just import-v7`, à partir d'une copie de sa base faite une fois celle-ci arrêtée proprement, comme dans
  [Reprendre les liens d'une installation antérieure](upgrading.md#import-v7).
- Un seul mot de passe d'administrateur et un seul jeton d'API, lus dans des fichiers, remplacent les comptes et les
  clés d'API de la 7.0.1. Créez-les comme dans [Les secrets](getting-started.md#secrets), puis donnez le nouveau jeton
  à vos scripts.
- L'API passe sous `/api/links` : mettez vos scripts à jour.
- `MOONIE_REDIRECT_PUBLIC_BASE_URL` est obligatoire : donnez-lui l'adresse avec laquelle vos liens sont partagés,
  comme dans [L'adresse des liens](getting-started.md#public-url).
- Le webhook, Cloudflare, l'adresse trouvée sur le réseau local et les traductions de l'interface sont laissés de côté
  dans cette version. Refaites le webhook quand une version suivante le ramène.

### Nouveautés {#v8-0-0-new}

- Les chemins publics (`/redirect/<chemin>`, `/links/<id>`) et les codes restent les mêmes : les QR codes imprimés
  continuent de marcher une fois leurs liens repris.
- Les connexions refusées à la suite sont freinées.

### Corrections {#v8-0-0-fixed}

- Les liens importés dont le dernier jour ou le dessin ne sont pas valides sont refusés, et l'import dit combien.

## 7.0.1 - 2026-11-11 {#v7-0-1}

### Changements incompatibles {#v7-0-1-breaking}

- L'anglais est la langue par défaut. Pour garder le français, réglez `MOONIE_DEFAULT_LANG=fr`.
- Les scripts qui installent des plugins par l'API reçoivent deux nouvelles réponses : 422 quand la confirmation n'est
  plus à jour et 409 quand le plugin a été retiré. Faites-leur traiter les deux : sur un 422, refaites l'aperçu de
  l'installation et confirmez le nouvel aperçu ; sur un 409, cette version ne peut plus être installée.

### Corrections {#v7-0-1-fixed}

- Des corrections de fiabilité dans le framework dessous.

## 7.0.0 - 2026-11-09 {#v7-0-0}

### Changements incompatibles {#v7-0-0-breaking}

- La clé secrète passe de `.env` à un dossier `secret-key` que seul l'administrateur peut lire. Réglez
  `MOONIE_ALLOWED_HOSTS`, prenez le nouveau fichier compose (il refuse une image plus ancienne), lancez
  `just secret-key-store`, vérifiez l'identifiant de la clé, puis retirez `MOONIE_SECRET_KEY` de `.env`.
- Un nom d'hôte absent de `MOONIE_ALLOWED_HOSTS` reçoit une réponse vide (421) : inscrivez dans `MOONIE_ALLOWED_HOSTS`,
  dans `.env`, chaque nom par lequel on joint l'instance, celui du reverse proxy compris, puis relancez `just up`.
- Les plugins ne se mettent plus à jour qu'à la main : mettez-les à jour depuis la page Plugins de l'administration,
  qui signale ceux qui sont disponibles.
- Créer une clé d'API depuis une session redemande le mot de passe, et aucune première clé d'API n'est affichée au
  démarrage : créez-en une avec `just key-create`.

### Nouveautés {#v7-0-0-new}

- Une limite de mémoire de 1 Gio pour le conteneur.
- `just admin-reset-keys` pour repartir de zéro avec les clés d'API.

## 6.2.0 - 2026-11-09 {#v6-2-0}

### Nouveautés {#v6-2-0-new}

- La marque propre de l'application dans l'onglet du navigateur, le menu latéral et les pages de connexion et
  d'adresse introuvable.

## 6.1.0 - 2026-11-08 {#v6-1-0}

### Nouveautés {#v6-1-0-new}

- Les plugins peuvent dessiner un QR code par Redirect.

### Corrections {#v6-1-0-fixed}

- Des données de QR code trop longues sont refusées tout de suite, au lieu d'occuper le serveur.

## 6.0.0 - 2026-11-08 {#v6-0-0}

### Changements incompatibles {#v6-0-0-breaking}

- Les secrets sont gardés chiffrés sous une clé secrète. Le premier démarrage efface l'administrateur, les sessions,
  les clés d'API et les réglages du webhook ; les liens, les NanoURL, les QR codes et l'adresse publique sont gardés.
  Lancez `just secret-key-create`, mettez `MOONIE_SECRET_KEY` dans `.env` (lisible par son seul propriétaire), gardez-en
  une copie hors ligne, démarrez, puis recréez l'administrateur avec la clé de mise en place du journal, et refaites
  les clés d'API et le webhook.

### Nouveautés {#v6-0-0-new}

- La clé secrète peut aussi venir d'un fichier, avec `compose.secret-file.yaml`.
- `just secret-set-aside` repart de zéro quand la clé secrète est perdue.

### Corrections {#v6-0-0-fixed}

- `just env-init` crée un `.env` lisible par son seul propriétaire.

## 5.0.1 - 2026-11-07 {#v5-0-1}

### Corrections {#v5-0-1-fixed}

- Derrière un reverse proxy sur un second réseau, les liens faits avec l'adresse IP portent l'adresse du réseau local,
  et non celle du réseau du proxy.

## 5.0.0 - 2026-11-07 {#v5-0-0}

### Changements incompatibles {#v5-0-0-breaking}

- Les réglages du nom d'hôte disparaissent, avec le nom `.local` annoncé sur le réseau. Retirez
  `MOONIE_REDIRECT_HOSTNAME` et `MOONIE_REDIRECT_HOSTNAME_ENABLED` de `.env`, et réglez l'adresse publique dans les
  réglages ou dans `MOONIE_REDIRECT_PUBLIC_BASE_URL`. Sans elle, chaque lien porte l'adresse IP.

### Nouveautés {#v5-0-0-new}

- La liste et le formulaire restent côte à côte, même quand la liste est vide.
- L'adresse publique doit nommer un hôte valide ; une adresse IPv6 s'écrit sous sa forme courte.

## 4.0.0 - 2026-11-06 {#v4-0-0}

### Changements incompatibles {#v4-0-0-breaking}

- Les paramètres de l'adresse visitée ne sont plus transmis à la cible. Faites un lien par support ou par page, avec
  ses paramètres écrits dans la cible.

### Nouveautés {#v4-0-0-new}

- Une mise à jour du framework dessous.

## 3.0.0 - 2026-11-06 {#v3-0-0}

### Nouveautés {#v3-0-0-new}

- Première version.
- Des liens au chemin choisi (`/redirect/<chemin>`), un lien court (`/links/<id>`), une redirection permanente ou
  temporaire, un dernier jour et un chemin aléatoire.
- Des NanoURL (`/redirect/NanoURL/<nom>`) et des QR codes (`/redirect/QRcodes/<nom>`) avec couleurs, formes, logo,
  marge et téléchargement en SVG.
- Des pages d'adresse introuvable et d'indisponibilité en anglais et en français, un onglet de réglages, un nom d'hôte
  annoncé sur le réseau local (`.local`), des événements de webhook et des clés d'API avec des portées.
