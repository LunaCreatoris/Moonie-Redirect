// What the update check decides in the admin without a document (D43): when the first-run question shows, what the
// shell's line says and links to, what each Check now result says, and the routes of its three calls.
import assert from 'node:assert/strict'
import test from 'node:test'

import { callAction } from '../../static/ui/shell.js'
import { readable } from '../../static/ui/settings-logic.js'
import strings from '../../static/ui/en.json' with { type: 'json' }
import { makeT } from '../../static/ui/lib.js'
import { LATEST_PAGE, availableLine, checkView, needsQuestion, releaseUrl, updatesReadable } from '../../static/ui/updates-logic.js'

const t = makeT(strings)
const RELEASES = 'https://github.com/LunaCreatoris/Moonie-Redirect/releases/'
const state = (fields = {}) => ({ asked: true, enabled: false, current: '10.0.0', available: null, ...fields })

test('a release page of the repository is kept, any other address is the latest release', () => {
  assert.equal(LATEST_PAGE, `${RELEASES}latest`)
  assert.equal(releaseUrl(`${RELEASES}tag/v10.1.0`), `${RELEASES}tag/v10.1.0`)
  for (const url of [
    undefined,
    null,
    42,
    '',
    'javascript:alert(1)',
    'https://github.com/someone/Moonie-Redirect/releases/tag/v1.0.0',
    'https://github.com.evil.test/LunaCreatoris/Moonie-Redirect/releases/',
    `${RELEASES}../../evil`,
    // The browser resolves an encoded dot segment as `..`: it would leave the repository's releases
    `${RELEASES}%2e%2e/%2e%2e/%2e%2e/evil/repo`,
    `${RELEASES}%2E%2E/%2E%2E/%2E%2E/evil/repo`,
    `${RELEASES}.%2e/.%2e/.%2e/evil/repo`,
    `${RELEASES}tag%2fv1`,
    `${RELEASES}tag/v1 0`,
    `${RELEASES}${'x'.repeat(3000)}`,
  ]) {
    assert.equal(releaseUrl(url), LATEST_PAGE, String(url))
  }
})

test('the state is readable only with both answers as booleans', () => {
  assert.equal(updatesReadable(state()), true)
  for (const broken of [null, undefined, '<html>', {}, { asked: 'yes', enabled: false }, { asked: true }]) {
    assert.equal(updatesReadable(broken), false)
  }
})

test('the first-run question shows until it is answered, and never on an answer it cannot read', () => {
  assert.equal(needsQuestion(state({ asked: false })), true)
  assert.equal(needsQuestion(state({ asked: true })), false)
  assert.equal(needsQuestion(null), false)
  assert.equal(needsQuestion({ asked: false }), false)
})

test('the shell line says the newer version and links to its release, or is not there', () => {
  assert.deepEqual(availableLine(t, state({ available: { version: '10.1.0', url: `${RELEASES}tag/v10.1.0` } })), {
    text: 'Version 10.1.0 is available',
    url: `${RELEASES}tag/v10.1.0`,
  })
  assert.deepEqual(availableLine(t, state({ available: { version: '10.1.0', url: 'https://evil.test/' } })).url, LATEST_PAGE)
  assert.equal(availableLine(t, state()), null)
  assert.equal(availableLine(t, null), null)
  assert.equal(availableLine(t, state({ available: { version: '<b>soon</b>', url: LATEST_PAGE } })), null)
})

test('each Check now result has its sentence, a found update its link', () => {
  assert.deepEqual(checkView(t, { result: 'update', version: '10.1.0', url: `${RELEASES}tag/v10.1.0` }), {
    text: 'A new version, 10.1.0, is available.',
    url: `${RELEASES}tag/v10.1.0`,
    link: 'Show the release',
    failed: false,
  })
  assert.deepEqual(checkView(t, { result: 'latest', version: null, url: null }), {
    text: 'This is the latest version.',
    url: null,
    link: null,
    failed: false,
  })
  for (const answer of [{ result: 'failed' }, null, {}, { result: 'update', version: 'x' }, '<html>']) {
    assert.deepEqual(checkView(t, answer), { text: 'The check failed. Try again later.', url: null, link: null, failed: true })
  }
})

test('the Security tab needs the update state to be drawn', () => {
  const security = { password: { origin: 'file' }, sessions: { active: 1, hours: 12 } }
  assert.equal(readable('security', { ...security, updates: state() }), true)
  assert.equal(readable('security', { ...security, updates: null }), false)
})

test('the three calls of the update check go to their routes', async () => {
  const calls = []
  const call = async (path, options) => {
    calls.push([options.method ?? 'GET', path, options.json])
    return {}
  }
  await callAction(call, 'admin.updates')
  await callAction(call, 'admin.updates_save', { json: { enabled: true } })
  await callAction(call, 'admin.updates_check', { json: {} })
  assert.deepEqual(calls, [
    ['GET', '/api/settings/updates', undefined],
    ['PUT', '/api/settings/updates', { enabled: true }],
    ['POST', '/api/settings/updates/check', {}],
  ])
})

test('the question, the card and the line have their texts', () => {
  for (const key of [
    'updates.question_title',
    'updates.question_text',
    'updates.question_yes',
    'updates.question_no',
    'updates.title',
    'updates.desc',
    'updates.switch',
    'updates.check_now',
    'updates.checking',
  ]) {
    assert.ok(Object.hasOwn(strings, key), key)
  }
  assert.equal(t('updates.question_title'), 'Check for updates automatically?')
  assert.equal(t('updates.question_yes'), 'Check automatically')
  assert.equal(t('updates.question_no'), 'Do not check')
  assert.equal(t('updates.switch'), 'Check for updates automatically')
  assert.equal(t('updates.check_now'), 'Check now')
})
