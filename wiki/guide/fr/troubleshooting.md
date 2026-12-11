---
title: Dépannage
description: Les problèmes courants, de l'instance qui ne démarre pas au lien Cloudflare en erreur, et ce qui les règle.
order: 7
---

## L'instance ne démarre pas {#does-not-start}

`docker compose logs moonie` donne la raison en une ligne ; dans Portainer, la page **Logs** du conteneur aussi.

- **L'adresse des liens manque** : Docker Compose s'arrête sur `set MOONIE_REDIRECT_PUBLIC_BASE_URL in .env`.
  Donnez-la dans `.env`, voir [Démarrer](getting-started.md#public-url).
- **Un fichier de secret manque** : Docker Compose s'arrête avant de lancer le conteneur. Créez le fichier, ou
  commentez ses lignes dans `compose.yml`.
- **`no store key`** : le fichier de la clé de stockage manque. Créez `secrets/store_key`, comme dans
  [Démarrer](getting-started.md#secrets), et gardez les lignes `store_key` de `compose.yml`.
- **La clé de stockage est illisible ou mal formée** : le fichier doit contenir 64 caractères hexadécimaux et être
  lisible par l'utilisateur 10001.
- **`the stored secrets are sealed with /data/store.key`** : un nouveau `secrets/store_key` a été créé alors que les
  secrets étaient chiffrés avec l'ancienne clé, restée dans le volume. Voir
  [Une clé de stockage dans le volume](upgrading.md#store-key-in-volume).
- **`the API token must be at least 32 characters`** : le fichier `api_token` est trop court. Tirez-en un nouveau, comme
  dans [Démarrer](getting-started.md#secrets).
- **`pull access denied for moonie-redirect`**, dans Portainer : l'image n'est pas construite sur l'hôte, et aucun
  registre ne la tient. Construisez-la d'abord sur l'hôte, comme dans [Démarrer](getting-started.md#with-portainer).
- **`network proxy declared as external, but could not be found`**, derrière un reverse proxy : créez ce réseau, ou
  donnez celui du proxy dans `MOONIE_REDIRECT_PROXY_NETWORK`. Voir
  [Derrière un reverse proxy](getting-started.md#behind-proxy). Sur l'IP du LAN, lancez `compose.yml` seul, sans
  `compose.proxy.yml`.
- **`set MOONIE_REDIRECT_HOST in .env`** : `compose.proxy.yml` demande le nom public du proxy. Donnez-le dans `.env`.
- **`port is already allocated`** ou **`address already in use`** : le port 8080 de l'hôte est pris. Donnez-en un
  autre dans `MOONIE_REDIRECT_PORT`, et changez l'adresse des liens en conséquence.

## Mot de passe perdu {#lost-password}

Depuis le dossier du dépôt, sur l'hôte :

```sh
docker compose exec moonie python app.py reset-password
```

Avec just, c'est `just reset-password`. Dans une pile Portainer, ouvrez le conteneur, puis **Console**, et lancez
`python app.py reset-password`.

La commande efface le mot de passe réglé dans **Settings** et ferme toutes les sessions : le mot de passe de
`secrets/password` compte de nouveau. Connectez-vous avec lui, puis changez-le.

## La connexion répond « Too many attempts » {#too-many-attempts}

Après un mot de passe faux, toute tentative depuis la même adresse est refusée pendant une seconde. Chaque nouvel
échec double l'attente, jusqu'à une minute ; une connexion réussie, ou un quart d'heure sans essai, la remet à une
seconde. Le message dit combien de secondes attendre. Les autres adresses ne sont pas retenues, et les liens, l'API et
les sessions ouvertes ne sont pas touchés.

Toutes adresses confondues, les tentatives échouées sont aussi limitées, à quelques-unes par minute. Quand beaucoup
d'adresses échouent à la fois, les autres attendent aussi, sauf une adresse qui s'est connectée avec succès dans les
7 derniers jours, que seuls ses propres échecs retiennent.

Si tout le monde reçoit ce message derrière un reverse proxy, l'instance voit chaque client avec l'adresse du proxy :
donnez celle-ci dans `MOONIE_REDIRECT_TRUSTED_PROXIES`, voir
[Derrière un reverse proxy](getting-started.md#behind-proxy).

## Une valeur affiche « Cannot be read » {#cannot-be-read}

La base a été restaurée sans sa clé de stockage, ou la clé a changé. Le jeton Cloudflare revient au fichier s'il y en a
un, sinon Cloudflare se coupe ; le webhook n'envoie plus rien et ses événements attendent. Saisissez de nouveau le jeton
et le secret du webhook dans les [réglages](settings.md).

## Un lien Cloudflare reste en erreur {#cloudflare-error}

L'état du lien dit pourquoi :

- **Une entrée que l'application n'a pas faite** tient déjà cette adresse dans la liste Cloudflare : retirez-la dans
  Cloudflare, ou choisissez un autre chemin, puis **Sync now**.
- **Ce nom est maintenant l'adresse de l'instance** : `MOONIE_REDIRECT_PUBLIC_BASE_URL` pointe sur ce nom. Rien n'y est
  envoyé : déplacez ses liens vers une autre adresse.
- **La liste est pleine** : le lien attend une place. Voir [le quota](cloudflare.md#quota).
- **Le jeton manque d'une permission ou est refusé** : l'onglet Cloudflare dit laquelle. Voir
  [le jeton](cloudflare.md#token).

En cas de doute, **Compare with Cloudflare** montre les écarts entre l'instance et Cloudflare.

## Le webhook n'envoie rien {#webhook-silent}

- **« This address is closed »** : l'adresse est une adresse de bouclage, link-local, multicast ou réservée. Utilisez
  le nom du service sur le réseau Docker, par exemple `http://receiver:8080/...`, ou une adresse du réseau local.
- **« Webhook disabled »** : le récepteur a répondu `410 Gone`. Les événements attendent ; **Save** rallume le webhook.
- **Le récepteur refuse la signature** : il doit la vérifier sur les octets bruts du corps, avant de les lire comme
  du JSON : un JSON lu puis réécrit n'a plus forcément les mêmes octets.

## Plus d'aide {#more-help}

Ce qui a été laissé de côté exprès, et ce qui est prévu, est dans la
[feuille de route](https://github.com/LunaCreatoris/Moonie-Redirect/blob/main/ROADMAP.md). Le reste est dans le
[README](https://github.com/LunaCreatoris/Moonie-Redirect/blob/main/README.md).
