// Source: none, 7.0.1 had no update check; new in this app (D43).
// The update check in the admin: the first-run question, the card of the Security tab (its switch and Check
// now), and the shell's quiet line when a newer version is published. The server asks GitHub, never the browser.

import { isLeaving } from './common.js'
import { availableLine, checkView } from './updates-logic.js'

// The shell's line: the newer version, linking to its release page in a new tab, or hidden. The template gives the link
// its target and rel, so nothing here can drop them.
export function renderUpdateLine(el, data, t) {
  if (!el) return
  const line = availableLine(t, data)
  el.hidden = !line
  if (!line) {
    el.textContent = ''
    return
  }
  el.textContent = line.text
  el.href = line.url
}

// The first-run question. Resolves to the state the server answers once it is saved, or null when the save failed (the
// question then comes back at the next page). Closing it, by Escape or by leaving the page, answers Do not check.
export async function askAboutUpdates(kit, t, save) {
  const yes = await kit.confirm({
    title: t('updates.question_title'),
    text: t('updates.question_text'),
    confirm: t('updates.question_yes'),
    cancel: t('updates.question_no'),
    danger: false,
    focusConfirm: true,
  })
  try {
    return await save(yes === true)
  } catch (error) {
    if (!isLeaving(error)) console.error(error)
    return null
  }
}

// The card under the sign-in: the switch, Check now, and what the last press of Check now found, said in place
export function drawUpdates(el, data, ctx) {
  const { t, ui } = ctx
  const { h } = ui
  const result = h('p', { class: 'small updates-result', role: 'status' })
  const alert = h('p', { class: 'form-error updates-alert', role: 'alert', hidden: true })
  const label = t('updates.switch')

  const toggle = ui.toggle({
    label,
    on: data.enabled,
    onChange: async (enabled) => {
      alert.hidden = true
      try {
        ctx.updated?.(await ctx.api('admin.updates_save', { json: { enabled } }))
        return true
      } catch (error) {
        if (isLeaving(error)) return false
        alert.textContent = t('updates.switch_failed')
        alert.hidden = false
        return false
      }
    },
  })
  toggle.classList.add('updates-switch')

  const say = (view) => {
    result.classList.toggle('updates-failed', view.failed)
    const said = [h('span', {}, view.text)]
    if (view.url) said.push(h('a', { class: 'updates-release', href: view.url, target: '_blank', rel: 'noopener noreferrer' }, view.link))
    result.replaceChildren(...said)
  }

  const now = ui.button({
    text: t('updates.check_now'),
    class: 'updates-check',
    onClick: async () => {
      now.disabled = true
      now.textContent = t('updates.checking')
      result.replaceChildren()
      let answer = null
      try {
        answer = await ctx.api('admin.updates_check', { json: {} })
      } catch (error) {
        if (isLeaving(error)) return
      } finally {
        now.disabled = false
        now.textContent = t('updates.check_now')
      }
      say(checkView(t, answer))
      if (answer?.updates) ctx.updated?.(answer.updates)
    },
  })

  el.append(
    ui.card(
      { class: 'updates-card' },
      h('h2', { class: 'card-title instance-title' }, t('updates.title')),
      h('p', { class: 'small instance-desc' }, t('updates.desc')),
      h('div', { class: 'updates-row' }, h('span', { class: 'setting-label', 'aria-hidden': 'true' }, label), toggle),
      alert,
      h('div', { class: 'instance-actions' }, now),
      result,
    ),
  )
}
