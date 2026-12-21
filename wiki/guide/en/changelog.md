---
title: Changelog
description: What each version of Redirect changed, newest first, and what to do when a version breaks something.
order: 8
---

Each version lists what breaks, what is new and what is fixed. A breaking change always says what you have to do; the
steps themselves are in [Upgrading](upgrading.md).

Versions 3.0.0 to 7.0.1 were private releases of an earlier app with the same name, built on a plugin framework. They
were never public. Version 8.0.0 rewrote it as this standalone app: to bring the links of a 7.0.1 install over, see
[Bring over the links of an earlier install](upgrading.md#import-v7).

## 10.1.1 - 2026-12-21 {#v10-1-1}

### Fixed {#v10-1-1-fixed}

- An update check that GitHub answers too slowly now really ends at its time limit, and no longer makes the next checks
  fail.

## 10.1.0 - 2026-12-21 {#v10-1-0}

### New {#v10-1-0-new}

- An optional update check: at the first sign-in, Redirect asks whether to check GitHub once a day for a newer
  version, sending only its version number. A newer version shows in the top bar with a link to its release page.
  The switch and **Check now** are under Settings > Security.

### Fixed {#v10-1-0-fixed}

- Security update of the HTTP library (urllib3 2.8.1): a malicious or compromised server that Redirect contacts can no
  longer exhaust its memory or block it with a crafted answer.

## 10.0.0 - 2026-12-11 {#v10-0-0}

### Breaking {#v10-0-0-breaking}

- The store key file is required. A new install does not start without `secrets/store_key`: create it as in
  [The store key](getting-started.md#store-key). An install whose key still sits in the data volume keeps starting,
  with a warning: move it out with `just store-key-migrate`, then put the `store_key` lines back in `compose.yml`, as
  in [A store key in the volume](upgrading.md#store-key-in-volume).
- Behind a reverse proxy, `compose.proxy.yml` stops unless `MOONIE_REDIRECT_TRUSTED_PROXIES` gives the proxy's own
  address. Set it before you upgrade, as in [Behind a reverse proxy](getting-started.md#behind-proxy).
- Coming from 9.x: empty `MOONIE_REDIRECT_IMAGE` in `.env` (`MOONIE_REDIRECT_IMAGE=`). A `.env` copied from a 9.x
  `.env.example` names the old local image, which keeps running and never pulls 10.0. See
  [Upgrading to 10.0](upgrading.md#upgrade-10-0).

### New {#v10-0-0-new}

- The image is published for linux/amd64 and linux/arm64 on GitHub's registry, and `compose.yml` pulls it. Upgrading
  is `git pull` then `docker compose up -d`; as a Portainer stack, change the image's version and update the stack
  with a fresh pull.
- Failed sign-ins are slowed down per client address (1 second, doubling up to 60 seconds), with a limit across all
  addresses on top. An address that signed in within the last 7 days is never held back by that limit.
- The client address a reverse proxy sends is only trusted from the proxies you name. The log warns about a trusted
  network that is too wide, and about a forwarded address coming from a proxy you did not name.
- `just store-key-rotate` seals every stored secret again under a new store key, and keeps the older keys beside it.

### Fixed {#v10-0-0-fixed}

- One device on the network repeating a wrong password no longer locks every administrator out.
- The store key recipes run the image Docker Compose runs, not an older local one.

## 9.4.0 - 2026-11-26 {#v9-4-0}

### Breaking {#v9-4-0-breaking}

- A plain `docker compose up` now publishes the port on the host, for the local network in plain http. An install
  behind a reverse proxy that uses the repository's `compose.yml` adds the proxy file,
  `docker compose -f compose.yml -f compose.proxy.yml up -d` (or `COMPOSE_FILE` in `.env`), and sets
  `MOONIE_REDIRECT_HOST`. See [Choose the mode](getting-started.md#mode).

### New {#v9-4-0-new}

- The local network's IP, with no reverse proxy, is the default deployment (`MOONIE_REDIRECT_PORT`,
  `MOONIE_REDIRECT_BIND`). The reverse proxy setup moved to `compose.proxy.yml`, run with `just run-proxy`.
- Redirect deploys with plain Docker Compose or as a Portainer stack, without just. The secret files can sit in any
  folder of the host (`MOONIE_REDIRECT_SECRETS_DIR`).
- The guide has a [Usage](usage.md) page: the admin interface screen by screen, with screenshots.

### Fixed {#v9-4-0-fixed}

- The Settings page describes the webhook's receiver in general terms, for any HTTP service.

## 9.3.1 - 2026-11-24 {#v9-3-1}

### New {#v9-3-1-new}

- The sidebar's menu items and its Settings and Log out buttons share one style, with one fill for the current page
  and one focus ring for the keyboard.
- Redirect is licensed under the AGPL-3.0-or-later and comes with this guide, in French and English.

### Fixed {#v9-3-1-fixed}

- The sign-in page says clearly that a password set in Settings wins over the password file.

## 9.3.0 - 2026-11-24 {#v9-3-0}

### New {#v9-3-0-new}

- The Cloudflare page moved into Settings, in a Cloudflare tab (hosts, New host, Sync now, Compare). Old bookmarks
  of `/admin/cloudflare` open that tab.
- The sidebar has a Settings gear and a Log out button at its bottom left, in place of its Administration section.

## 9.2.0 - 2026-11-24 {#v9-2-0}

### Breaking {#v9-2-0-breaking}

- The secrets set in Settings are sealed with a store key, which `compose.yml` reads from a `store_key` secret.
  Create that secret before you start this version, as in [The secrets](getting-started.md#secrets) and
  [From an earlier install](upgrading.md#earlier-install). Without the `store_key` lines of `compose.yml`, the app
  draws the key as `store.key` in the data volume, and a backup of that volume then holds the secrets and their key.
- Rolling back to 9.1 ignores everything set in Settings: sign in there with the password file, as in
  [Roll back](upgrading.md#rollback).

### New {#v9-2-0-new}

- A Settings page with three tabs: Security, Webhook & API, and Cloudflare.
- Change the password and end every session from Settings. `just reset-password` drops a forgotten one, and the
  password file counts again.
- API keys with scopes, accepted by every endpoint of the API.
- A webhook: signed events for every change, sent again until the receiver takes them. A receiver that answers 410
  is turned off.
- The Cloudflare token and the item limit are set from Settings, with no restart. What is set in Settings wins over
  the files, which stay as a fallback.

### Fixed {#v9-2-0-fixed}

- The app stops with a clear message when it cannot read its store key.

## 9.1.1 - 2026-11-24 {#v9-1-1}

### New {#v9-1-1-new}

- The admin pages no longer offer a permanent redirect (301): the links made there answer 302. An existing 301 is
  kept when you save it, and shown as a note. The API still accepts both.

## 9.1.0 - 2026-11-24 {#v9-1-0}

Version 9.0.0 was not released on its own: its changes shipped with 9.1.0 and are listed here.

### Breaking {#v9-1-0-breaking}

- The admin interface needs JavaScript in the browser: turn it on in the browser you use for the admin.
- The admin pages of 8.x that scripts could call (`/admin/<section>/new`, `/admin/<section>/<id>`,
  `/admin/qrcodes/<id>.svg`) are gone: scripts use the API under `/api` instead.

### New {#v9-1-0-new}

- The admin interface of 7.0.1 is back: the frame, the Links, NanoURLs and QR codes pages with a live preview, the
  dialogs and their states.
- Links can also answer on your own Cloudflare hosts, served by Cloudflare: set up a host through a plan you confirm,
  a page for unknown paths, Sync now, Compare, and the quotas. It is optional and needs a Cloudflare token. See
  [Cloudflare](cloudflare.md).
- Each link, NanoURL and QR code chooses its address: the local network's or a Cloudflare host. The QR code holds
  the one chosen.
- A change that would stop a Cloudflare address asks for a confirmation first.
- `just import-v7` also brings over the Cloudflare hosts of a 7.0.1 install.
- New API endpoints: `/api/cloudflare`, `GET /api/status` and `GET /api/session`.

### Fixed {#v9-1-0-fixed}

- Sessions are kept by the server: logging out and the 12-hour limit hold for any copy of the cookie, and restoring
  a backup signs everyone out.
- A name made only of invisible characters is refused.
- A secret file that starts with a byte order mark is read correctly.
- Visits never wait for Cloudflare.

## 8.1.0 - 2026-11-24 {#v8-1-0}

### New {#v8-1-0-new}

- A QR code can be previewed before it is saved, with a Preview button.
- The new link form suggests a free random path of 6 characters, with a Suggest button for another one.

### Fixed {#v8-1-0-fixed}

- A form sent with an action it does not offer is refused.
- The QR code form keeps the logo as it is shown.

## 8.0.0 - 2026-11-23 {#v8-0-0}

### Breaking {#v8-0-0-breaking}

- Redirect is rewritten as a standalone app, with no framework under it. Bring the links of a 7.0.1 install over
  with `just import-v7`, from a copy of its database made once it is cleanly stopped, as in
  [Bring over the links of an earlier install](upgrading.md#import-v7).
- One administrator password and one API token, read from files, replace the accounts and API keys of 7.0.1. Create
  them as in [The secrets](getting-started.md#secrets), then give your scripts the new token.
- The API moves to `/api/links`: update your scripts.
- `MOONIE_REDIRECT_PUBLIC_BASE_URL` is required: set it to the address your links are shared with, as in
  [The links' address](getting-started.md#public-url).
- The webhook, Cloudflare, the address found from the local network and the interface's translations are left out
  of this version. Set up the webhook again once a later version brings it back.

### New {#v8-0-0-new}

- The public paths (`/redirect/<path>`, `/links/<id>`) and the codes stay the same: printed QR codes keep working
  once their links are brought over.
- Repeated failed sign-ins are slowed down.

### Fixed {#v8-0-0-fixed}

- Imported links with an invalid last day or design are refused, and the import says how many.

## 7.0.1 - 2026-11-11 {#v7-0-1}

### Breaking {#v7-0-1-breaking}

- English is the default language. To keep French, set `MOONIE_DEFAULT_LANG=fr`.
- Scripts that install plugins through the API get two new answers: 422 when the confirmation is out of date and 409
  when the plugin was withdrawn. Make them handle both: on 422, preview the install again and confirm the new preview;
  on 409, that version can no longer be installed.

### Fixed {#v7-0-1-fixed}

- Reliability fixes in the framework underneath.

## 7.0.0 - 2026-11-09 {#v7-0-0}

### Breaking {#v7-0-0-breaking}

- The secret key moves from `.env` to a `secret-key` folder only the administrator can read. Set
  `MOONIE_ALLOWED_HOSTS`, take the new compose file (it refuses an older image), run `just secret-key-store`, check
  the key's identifier, then remove `MOONIE_SECRET_KEY` from `.env`.
- A host name not listed in `MOONIE_ALLOWED_HOSTS` gets an empty answer (421): list in `MOONIE_ALLOWED_HOSTS`, in
  `.env`, every name the instance is reached by, the reverse proxy's included, then run `just up` again.
- Plugins are only updated by hand: update them from the Plugins page of the admin, which marks the ones available.
- Creating an API key from a session asks for the password again, and no first API key is printed on start: create
  one with `just key-create`.

### New {#v7-0-0-new}

- A memory limit of 1 GiB for the container.
- `just admin-reset-keys` to start over with the API keys.

## 6.2.0 - 2026-11-09 {#v6-2-0}

### New {#v6-2-0-new}

- The app's own mark in the browser tab, the sidebar and the sign-in and not-found pages.

## 6.1.0 - 2026-11-08 {#v6-1-0}

### New {#v6-1-0-new}

- Plugins can draw a QR code through Redirect.

### Fixed {#v6-1-0-fixed}

- QR code data that is too long is refused at once, instead of keeping the server busy.

## 6.0.0 - 2026-11-08 {#v6-0-0}

### Breaking {#v6-0-0-breaking}

- Secrets are kept encrypted under a secret key. The first start drops the administrator, the sessions, the API keys
  and the webhook settings; links, NanoURLs, QR codes and the public address are kept. Run `just secret-key-create`,
  put `MOONIE_SECRET_KEY` in `.env` (readable by its owner only), keep a copy offline, start, then set up the
  administrator with the setup key from the log and create the API keys and the webhook again.

### New {#v6-0-0-new}

- The secret key can also come from a file, with `compose.secret-file.yaml`.
- `just secret-set-aside` starts over when the secret key is lost.

### Fixed {#v6-0-0-fixed}

- `just env-init` creates `.env` readable by its owner only.

## 5.0.1 - 2026-11-07 {#v5-0-1}

### Fixed {#v5-0-1-fixed}

- Behind a reverse proxy on a second network, links made with the IP address carry the address of the local network,
  not the proxy network's.

## 5.0.0 - 2026-11-07 {#v5-0-0}

### Breaking {#v5-0-0-breaking}

- The host name settings are removed, with the `.local` name announced on the network. Remove
  `MOONIE_REDIRECT_HOSTNAME` and `MOONIE_REDIRECT_HOSTNAME_ENABLED` from `.env`, and set the public address in
  Settings or in `MOONIE_REDIRECT_PUBLIC_BASE_URL`. Without it, every link carries the IP address.

### New {#v5-0-0-new}

- The list and the form stay side by side, even when the list is empty.
- The public address must name a valid host; an IPv6 address is written in its short form.

## 4.0.0 - 2026-11-06 {#v4-0-0}

### Breaking {#v4-0-0-breaking}

- A visit's query string is no longer passed on to the target. Make one link per medium or page, with its parameters
  written into the target.

### New {#v4-0-0-new}

- An updated framework underneath.

## 3.0.0 - 2026-11-06 {#v3-0-0}

### New {#v3-0-0-new}

- First release.
- Links with a path you choose (`/redirect/<path>`), a short link (`/links/<id>`), a permanent or temporary redirect,
  a last day and a random path.
- NanoURLs (`/redirect/NanoURL/<name>`) and QR codes (`/redirect/QRcodes/<name>`) with colours, shapes, a logo, a
  margin and an SVG download.
- Not-found and unavailable pages in English and French, a Settings tab, a host name announced on the local
  network (`.local`), webhook events and API keys with scopes.
