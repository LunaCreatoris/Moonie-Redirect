---
title: Upgrading
description: Move to a new version, bring over the links and Cloudflare hosts of an earlier install, and roll back.
order: 6
---

## A new version {#new-version}

Read the notes of the new version below first. Then, from the repository's folder, with Docker Compose:

```sh
git pull
docker compose up -d
```

Behind a reverse proxy, it is `docker compose -f compose.yml -f compose.proxy.yml up -d`, unless `.env` already gives
`COMPOSE_FILE`. The new `compose.yml` names the image of the new version: Docker Compose pulls it and recreates the
container. If `MOONIE_REDIRECT_IMAGE` names an image of its own, change it yourself. With just, it is `git pull` then
`just run`, or `just run-proxy`. Without
Git, download the archive again and replace the repository's files, keeping `.env` and `secrets/`.

As a Portainer stack made with the web editor, open the stack, change the version at the end of its `image` line
(`ghcr.io/lunacreatoris/moonie-redirect:10.0.0`, for example), then run **Update the stack** with **Re-pull image**
on: the container is recreated on the new image. A **Repository** stack takes the new `compose.yml` with
**Pull and redeploy**.

The database is migrated on start, with no step to run.

### Upgrading to 10.0 {#upgrade-10-0}

- **The store key file is required.** The app no longer draws a key in the data volume. A new install does not start
  without `secrets/store_key`, as in [Getting started](getting-started.md#store-key). An install whose key is in the
  volume keeps starting with a warning: move it out with `just store-key-migrate`, as below.
- **Behind a reverse proxy**, set `MOONIE_REDIRECT_TRUSTED_PROXIES` to the proxy's own address before you upgrade:
  `compose.proxy.yml` now stops without it. Failed sign-ins are now braked per client address: without it, every
  client would share the proxy's address, and one wrong password would hold back everyone's sign-in. See
  [Behind a reverse proxy](getting-started.md#behind-proxy).
- **Empty `MOONIE_REDIRECT_IMAGE` in `.env`.** A `.env` copied from a 9.x `.env.example` holds
  `MOONIE_REDIRECT_IMAGE=moonie-redirect:local`. Leave the line empty, `MOONIE_REDIRECT_IMAGE=`: otherwise
  `docker compose up -d` keeps running the old local 9.x image and never pulls 10.0, and the store key recipes run
  that old image too.

### From an earlier install {#earlier-install}

An install from before the **Settings** page (9.1 or earlier) moves nothing: the secret files keep working, and the
settings show them as **From file**.

`compose.yml` expects the `store_key` secret, and the app needs it. Create it before the first start, as in
[Getting started](getting-started.md#secrets).

### A store key in the volume {#store-key-in-volume}

An install that had commented out the `store_key` lines of `compose.yml` let the app draw its key in the data volume,
as `store.key`, beside the database. A backup of that volume then holds both the secrets and their key. It keeps
starting, but the log says so at each start. To move the key out of the volume, from the repository's folder:

```sh
just store-key-migrate
```

The recipe copies `store.key` to `secrets/store_key`, with the same owner and read-only, reads the copy back, and only
then deletes `store.key` from the volume. It never overwrites a `secrets/store_key` that holds another key. The
instance can keep running meanwhile. Then put the `store_key` lines back in `compose.yml`, or take the repository's,
and start the instance again. If the secrets folder or the volume have another name, give them:
`just store-key-migrate /opt/moonie-redirect/secrets moonie-redirect_data`.

If you had already made another `secrets/store_key` while the secrets were encrypted with `store.key`, the instance
refuses to start rather than leave them unreadable. Move that new file somewhere else, then run
`just store-key-migrate`.

## Bring over the links of an earlier install {#import-v7}

Only for an install of the earlier app this one replaced, whose last version was 7.0.1. A new install can skip this
part. 7.0.1 kept its links in the `moonie.db` file of its `data` volume. The rows go over unchanged, ids and paths
included: printed QR codes keep working.

1. Start the new instance, as in [Getting started](getting-started.md), with the same public address as 7.0.1.
2. Stop 7.0.1 cleanly, so its write-ahead log is folded into the file, then copy `moonie.db` out of its volume. A copy
   with a pending `moonie.db-wal` beside it is refused.
3. Make the copy readable by user 10001 (`chmod 0644`).
4. Run the import:

```sh
docker compose run --rm --no-deps -v /srv/import/moonie.db:/import/moonie.db:ro moonie python app.py import-v7 /import/moonie.db
```

The copy's path, here `/srv/import/moonie.db`, is absolute. With just, it is `just import-v7 path/to/moonie.db`. For a
Portainer stack, run the image on the stack's volume, which `docker volume ls` names, for example
`moonie-redirect_data` for a `moonie-redirect` stack:

```sh
docker run --rm -v moonie-redirect_data:/data -v /srv/import/moonie.db:/import/moonie.db:ro -e MOONIE_REDIRECT_PUBLIC_BASE_URL=https://redirect.example.test ghcr.io/lunacreatoris/moonie-redirect:10.0.0 python app.py import-v7 /import/moonie.db
```

The import opens the file read-only, adds every row whose id and path are free, and prints how many rows it brought
over, how many were already there and how many it refused. Running it again changes nothing.

- If 7.0.1 had the Cloudflare plugin, the import also brings over its accounts, its list, its rule, its hosts and
  their pages for unknown paths. Then run **Compare with Cloudflare** once.
- A NanoURL or QR code that 7.0.1 wrote with its IP address keeps that address in the printed code: the instance must
  stay reachable at that address. The import says how many rows are in that case.
- The API keys and the webhook of 7.0.1 are not brought over: make them again in the [settings](settings.md).

## Roll back {#rollback}

Keep a backup of the `data` volume before every upgrade.

- **To 9.1, before the Settings page**: it works on a migrated database and ignores the new tables. The password, the
  keys, the Cloudflare token and the webhook set in **Settings** do not exist for it: sign in with the file's password,
  and scripts with the `api_token` file. Back on 9.2 or later, they all count again.
- **To 8.1.0**: every link keeps answering on the local network. But while it runs, an edit or a delete of a link put
  on a Cloudflare host is not sent to Cloudflare: once back, run **Compare with Cloudflare** and fix what it lists.
- Restoring a backup of the database ends every session.

The details are in the
[Upgrading and rolling back](https://github.com/LunaCreatoris/Moonie-Redirect/blob/main/README.md#upgrading-and-rolling-back)
and [Importing 7.0.1](https://github.com/LunaCreatoris/Moonie-Redirect/blob/main/README.md#importing-701) sections of
the README.
