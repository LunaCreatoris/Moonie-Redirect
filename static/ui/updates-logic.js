// Source: none, 7.0.1 had no update check; new in this app (D43).
// What the update check decides in the admin, with no document, so that node tests it (tests/js). The server asks
// GitHub; the browser only reads the server's answer, and checks the release page again before linking to it.

const RELEASES = 'https://github.com/LunaCreatoris/Moonie-Redirect/releases/'
export const LATEST_PAGE = `${RELEASES}latest`
const TAG_PAGE = `${RELEASES}tag/`
// A vX.Y.Z or X.Y.Z tag, ASCII digits only: the same rule as the server's release page
const TAG = /^v?[0-9]{1,9}\.[0-9]{1,9}\.[0-9]{1,9}$/
const VERSION = /^[0-9]{1,9}\.[0-9]{1,9}\.[0-9]{1,9}$/

// `url` when it is exactly this app's page of a vX.Y.Z or X.Y.Z tag on GitHub, else the latest release's page. An
// exact match, not a prefix: any other path, query, fragment, encoding or host is refused.
export function releaseUrl(url) {
  if (typeof url !== 'string' || !url.startsWith(TAG_PAGE)) return LATEST_PAGE
  return TAG.test(url.slice(TAG_PAGE.length)) ? url : LATEST_PAGE
}

// What the state must hold to be read: something in front may answer 200 with a page of its own
export function updatesReadable(data) {
  return Boolean(data) && typeof data.asked === 'boolean' && typeof data.enabled === 'boolean'
}

// The first-run question shows while it has no answer
export function needsQuestion(data) {
  return updatesReadable(data) && data.asked === false
}

function version(found) {
  return typeof found?.version === 'string' && VERSION.test(found.version) ? found.version : null
}

// The shell's quiet line, {text, url}, or null when no newer version is known
export function availableLine(t, data) {
  if (!updatesReadable(data)) return null
  const found = version(data.available)
  if (!found) return null
  return { text: t('updates.available', { version: found }), url: releaseUrl(data.available.url) }
}

// What Check now says in place: {text, url, link, failed}. Only this check ever says it failed.
export function checkView(t, answer) {
  if (answer?.result === 'update' && version(answer)) {
    return {
      text: t('updates.result_update', { version: answer.version }),
      url: releaseUrl(answer.url),
      link: t('updates.show_release'),
      failed: false,
    }
  }
  if (answer?.result === 'latest') return { text: t('updates.result_latest'), url: null, link: null, failed: false }
  return { text: t('updates.result_failed'), url: null, link: null, failed: true }
}
