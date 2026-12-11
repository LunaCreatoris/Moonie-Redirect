---
title: Mettre à jour
description: Passer à une nouvelle version, reprendre les liens et les noms Cloudflare d'une installation antérieure, et revenir en arrière.
order: 6
---

## Une nouvelle version {#new-version}

Lisez d'abord ci-dessous les notes de la nouvelle version. Puis, depuis le dossier du dépôt, avec Docker Compose :

```sh
git pull
docker compose up -d
```

Derrière un reverse proxy, c'est `docker compose -f compose.yml -f compose.proxy.yml up -d`, sauf si `.env` donne déjà
`COMPOSE_FILE`. Le nouveau `compose.yml` désigne l'image de la nouvelle version : Docker Compose la récupère et recrée
le conteneur. Si `MOONIE_REDIRECT_IMAGE` désigne une image à vous, changez-la vous-même. Avec just, c'est `git pull`
puis `just run`, ou `just run-proxy`. Sans Git,
téléchargez de nouveau l'archive et remplacez les fichiers du dépôt, en gardant `.env` et `secrets/`.

En pile Portainer faite avec l'éditeur web, ouvrez la pile, changez la version au bout de sa ligne `image`
(`ghcr.io/lunacreatoris/moonie-redirect:10.0.0`, par exemple), puis lancez **Update the stack** avec **Re-pull image**
allumé : le conteneur est recréé sur la nouvelle image. Une pile **Repository** prend le nouveau `compose.yml` avec
**Pull and redeploy**.

La base est migrée au démarrage, sans étape à lancer.

### Passer à la version 10.0 {#upgrade-10-0}

- **Le fichier de la clé de stockage est obligatoire.** L'application ne tire plus de clé dans le volume de données.
  Une nouvelle installation ne démarre pas sans `secrets/store_key`, comme dans
  [Démarrer](getting-started.md#store-key). Une installation dont la clé est dans le volume continue de démarrer,
  avec un avertissement : sortez-la avec `just store-key-migrate`, comme plus bas.
- **Derrière un reverse proxy**, donnez l'adresse propre du proxy dans `MOONIE_REDIRECT_TRUSTED_PROXIES` avant de
  mettre à jour : `compose.proxy.yml` s'arrête désormais sans elle. Les connexions refusées sont désormais freinées
  par adresse de client : sans elle, tous les clients auraient l'adresse du proxy, et un seul mot de passe faux
  retiendrait la connexion de tous. Voir [Derrière un reverse proxy](getting-started.md#behind-proxy).
- **Videz `MOONIE_REDIRECT_IMAGE` dans `.env`.** Un `.env` copié du `.env.example` d'une version 9.x contient
  `MOONIE_REDIRECT_IMAGE=moonie-redirect:local`. Laissez la ligne vide, `MOONIE_REDIRECT_IMAGE=` : sinon
  `docker compose up -d` continue de lancer l'ancienne image locale 9.x et ne récupère jamais la 10.0, et les recettes
  de la clé de stockage lancent elles aussi cette ancienne image.

### Depuis une installation antérieure {#earlier-install}

Une installation d'avant la page **Settings** (la 9.1 ou plus ancienne) ne bouge pas : les fichiers de secrets
continuent de servir, et les réglages les montrent **From file**.

`compose.yml` attend le secret `store_key`, et l'application en a besoin. Créez-le avant le premier démarrage, comme
dans [Démarrer](getting-started.md#secrets).

### Une clé de stockage dans le volume {#store-key-in-volume}

Une installation qui avait commenté les lignes `store_key` de `compose.yml` a laissé l'application tirer sa clé dans
le volume de données, en `store.key`, à côté de la base. Une sauvegarde de ce volume contient alors à la fois les
secrets et leur clé. Elle continue de démarrer, mais le journal le signale à chaque démarrage. Pour sortir la clé du
volume, depuis le dossier du dépôt :

```sh
just store-key-migrate
```

La recette copie `store.key` dans `secrets/store_key`, avec le même propriétaire et en lecture seule, relit la copie,
et ne supprime `store.key` du volume qu'ensuite. Elle n'écrase jamais un `secrets/store_key` qui tient une autre clé.
L'instance peut tourner pendant ce temps. Remettez ensuite les lignes `store_key` dans `compose.yml`, ou reprenez
celui du dépôt, et relancez l'instance. Si le dossier des secrets ou le volume ont un autre nom, donnez-les :
`just store-key-migrate /opt/moonie-redirect/secrets moonie-redirect_data`.

Si vous aviez déjà créé un autre `secrets/store_key` alors que les secrets étaient chiffrés avec `store.key`,
l'instance refuse de démarrer plutôt que de les rendre illisibles. Déplacez ce nouveau fichier ailleurs, puis lancez
`just store-key-migrate`.

## Reprendre les liens d'une installation antérieure {#import-v7}

Seulement pour une installation de l'application antérieure que celle-ci remplace, dont la dernière version était la
7.0.1. Une nouvelle installation peut passer cette partie. La 7.0.1 gardait ses liens dans le fichier `moonie.db` de son
volume `data`. Les lignes passent telles quelles, identifiants et chemins compris : les QR codes imprimés continuent de
marcher.

1. Lancez la nouvelle instance, comme dans [Démarrer](getting-started.md), avec la même adresse publique que la 7.0.1.
2. Arrêtez proprement la 7.0.1, pour que son journal d'écriture soit versé dans le fichier, puis copiez `moonie.db`
   hors de son volume. Une copie accompagnée d'un `moonie.db-wal` en attente est refusée.
3. Rendez la copie lisible par l'utilisateur 10001 (`chmod 0644`).
4. Lancez l'import :

```sh
docker compose run --rm --no-deps -v /srv/import/moonie.db:/import/moonie.db:ro moonie python app.py import-v7 /import/moonie.db
```

Le chemin de la copie, ici `/srv/import/moonie.db`, est absolu. Avec just, c'est
`just import-v7 chemin/vers/moonie.db`. Pour une pile Portainer, lancez l'image sur le volume de la pile, que
`docker volume ls` nomme, par exemple `moonie-redirect_data` pour une pile `moonie-redirect` :

```sh
docker run --rm -v moonie-redirect_data:/data -v /srv/import/moonie.db:/import/moonie.db:ro -e MOONIE_REDIRECT_PUBLIC_BASE_URL=https://redirect.example.test ghcr.io/lunacreatoris/moonie-redirect:10.0.0 python app.py import-v7 /import/moonie.db
```

L'import ouvre le fichier en lecture seule, ajoute chaque ligne dont l'identifiant et le chemin sont libres, et affiche
combien de lignes il a reprises, combien étaient déjà là et combien il a refusées. Le relancer ne change rien.

- Si la 7.0.1 avait le plugin Cloudflare, l'import reprend aussi ses comptes, sa liste, sa règle, ses noms et leurs
  pages pour chemins inconnus. Lancez ensuite **Compare with Cloudflare** une fois.
- Une NanoURL ou un QR code que la 7.0.1 avait écrit avec son adresse IP garde cette adresse dans le code imprimé :
  l'instance doit rester joignable à cette adresse. L'import dit combien de lignes sont dans ce cas.
- Les clés d'API et le webhook de la 7.0.1 ne sont pas repris : refaites-les dans les [réglages](settings.md).

## Revenir en arrière {#rollback}

Gardez une sauvegarde du volume `data` avant chaque mise à jour.

- **Vers la 9.1, d'avant la page Settings** : elle marche sur une base migrée et ignore les nouvelles tables. Le mot de
  passe, les clés, le jeton Cloudflare et le webhook réglés dans **Settings** n'existent pas pour elle : connectez-vous
  avec le mot de passe du fichier, et les scripts avec le fichier `api_token`. De retour en 9.2 ou plus, tout compte de
  nouveau.
- **Vers la 8.1.0** : chaque lien continue de répondre sur le réseau local. Mais tant qu'elle tourne, une modification
  ou une suppression d'un lien posé sur un nom Cloudflare n'est pas envoyée à Cloudflare : au retour, lancez
  **Compare with Cloudflare** et corrigez ce qu'il liste.
- Restaurer une sauvegarde de la base ferme toutes les sessions.

Le détail est dans les sections
[Upgrading and rolling back](https://github.com/LunaCreatoris/Moonie-Redirect/blob/main/README.md#upgrading-and-rolling-back)
et [Importing 7.0.1](https://github.com/LunaCreatoris/Moonie-Redirect/blob/main/README.md#importing-701) du README.
