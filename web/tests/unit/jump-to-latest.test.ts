// JumpToLatest, the way back to the latest message, as jsdom sees it:
// nothing of it while it is not shown; shown, a button named by its words,
// with a down arrow; a press emits `jump`, and leaves the focus on the
// control before it when the button had the focus, and where it was when
// it did not. Its look, its place and its transition are held by
// e2e/jump-to-latest.mjs.

import { createApp, h, nextTick, ref } from 'vue'
import { afterEach, describe, expect, it, vi } from 'vitest'
import JumpToLatest from '../../src/components/JumpToLatest.vue'
import { icons } from '../../src/lib/icons'
import { pastTheMountingMillisecond } from './kit-mount'

afterEach(() => {
  document.body.innerHTML = ''
})

// The button at the foot of a scroller, after a message's control, with a
// box to type in after the scroller, in an app that gives its icons A's
// stroke, as the App does.
function mounted(shown = true) {
  const showing = ref(shown)
  const jump = vi.fn()
  const root = document.createElement('div')
  document.body.append(root)
  const app = createApp({
    render: () => [
      h('main', [h('button', { id: 'latest-message' }, 'More about the reply'), h(JumpToLatest, { shown: showing.value, onJump: jump })]),
      h('textarea', { id: 'composer-text' }),
    ],
  })
  app.use(icons).mount(root)
  return { root, app, showing, jump, button: () => root.querySelector<HTMLButtonElement>('[data-testid=jump-to-latest-button]') }
}

describe('the way back to the latest message', () => {
  it('draws nothing while it is not shown, and comes when it is', async () => {
    const { root, app, showing } = mounted(false)
    const hidden = root.querySelector('[data-testid=jump-to-latest]')
    showing.value = true
    await nextTick()
    const come = root.querySelector('[data-testid=jump-to-latest]') !== null
    app.unmount()
    expect({ hidden, come }).toEqual({ hidden: null, come: true })
  })

  it('is a button named "Jump to latest", with Lucide\'s down arrow at the stroke the App gives its icons', () => {
    const { app, button } = mounted()
    const seen = {
      tag: button()?.tagName,
      type: button()?.type,
      name: button()?.textContent?.trim(),
      title: button()?.title,
      arrow: [...(button()?.querySelector('svg')?.classList ?? [])].some((name) => name.startsWith('lucide-arrow-down')),
      stroke: button()?.querySelector('svg')?.getAttribute('stroke-width'),
    }
    app.unmount()
    expect(seen).toEqual({ tag: 'BUTTON', type: 'button', name: 'Jump to latest', title: 'Jump to latest', arrow: true, stroke: '1.75' })
  })

  it('is the one control of a glass of the kit\'s, which comes and goes with it', async () => {
    const { root, app, showing, button } = mounted()
    const glass = button()?.parentElement
    const seen = { slot: glass?.dataset.slot, controls: glass?.childElementCount, variant: button()?.dataset.variant }
    showing.value = false
    await nextTick()
    const left = root.querySelector('[data-slot=glass]:not([class*=animate-out])')
    app.unmount()
    expect({ seen, left }).toEqual({ seen: { slot: 'glass', controls: 1, variant: 'glass' }, left: null })
  })

  it('emits jump on a press, and leaves the focus on the control before it when it had the focus', async () => {
    const { app, jump, button } = mounted()
    await pastTheMountingMillisecond()
    button()!.focus()
    button()!.click()
    const focused = document.activeElement?.id
    app.unmount()
    expect({ jumps: jump.mock.calls.length, focused }).toEqual({ jumps: 1, focused: 'latest-message' })
  })

  it('leaves the focus where it was on a press that did not give it the focus, as a tap on a phone does not', async () => {
    const { root, app, jump, button } = mounted()
    await pastTheMountingMillisecond()
    root.querySelector<HTMLTextAreaElement>('#composer-text')!.focus()
    button()!.click()
    const focused = document.activeElement?.id
    app.unmount()
    expect({ jumps: jump.mock.calls.length, focused }).toEqual({ jumps: 1, focused: 'composer-text' })
  })
})
