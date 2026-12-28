// The kit's guard of the first moments, as jsdom sees it, over a view that has
// just come and a control that has just changed into another, by a clock held by
// fake timers. A press that begins within 400 ms of either is none, wherever in
// it that falls, and does nothing by itself, by which it would move the focus,
// select a word or follow a link; so is one that began before; and what counts
// is when it began, however late it ends or the page comes to it. A press from
// 400 ms on is taken, and so is any before the first moments begin, any in the
// part that has stayed where it was, and any key, unless the guard is asked to
// hold keys too: a press by one is then as one by a pointer. The kit's dialog is
// held to the same in kit-dialog.test.ts, and in a browser by e2e/kit/dialog.mjs.

import { defineComponent, h, onMounted, ref, watch } from 'vue'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { Button } from '../../src/components/ui/button'
import { useFirstMoments } from '../../src/components/ui/first-moments'
import { mount, settle } from './kit-mount'

let made: Awaited<ReturnType<typeof mount>> | null = null
beforeEach(() => void vi.useFakeTimers({ toFake: ['performance'] }))
afterEach(() => {
  made?.unmount()
  made = null
  vi.useRealTimers()
})

// An event of the mouse's, stamped by the page's clock, as a browser stamps it
// and jsdom does not, and which counts so many presses, as a browser counts
// those of a click: whether what it does by itself was refused.
function send(on: Element, type: string, stamp = performance.now(), presses = type === 'click' ? 1 : 0) {
  const event = new MouseEvent(type, { bubbles: true, cancelable: true, detail: presses })
  Object.defineProperty(event, 'timeStamp', { value: stamp })
  on.dispatchEvent(event)
  return event.defaultPrevented
}

// The two halves of a press, and one that is whole: whether what each does by
// itself was refused. A key's click counts no press.
const down = (on: Element, began?: number) => {
  send(on, 'pointerdown', began)
  return send(on, 'mousedown')
}
const press = (on: Element, began?: number) => [down(on, began), send(on, 'click')]
const key = (on: Element) => send(on, 'click', performance.now(), 0)

// A key as it goes down: whether what it does by itself was refused.
function keydown(on: Element, name: string, repeat = false) {
  const event = new KeyboardEvent('keydown', { key: name, repeat, bubbles: true, cancelable: true })
  Object.defineProperty(event, 'timeStamp', { value: performance.now() })
  on.dispatchEvent(event)
  return event.defaultPrevented
}

const [REFUSED, TAKEN] = [[true, true], [false, false]]

// A view whose first moments begin as it comes, with a link in it, and what
// that and the view itself hear of a press.
async function view(options?: { keys?: boolean }) {
  const heard: string[] = []
  const hears = (what: string) => Object.fromEntries(['Pointerdown', 'Mousedown', 'Click'].map((type) => [`on${type}`, () => heard.push(`${what} ${type.toLowerCase()}`)]))
  let [begin, beginRound]: [() => void, (part: Element) => void] = [() => {}, () => {}]
  const View = defineComponent(() => {
    const first = useFirstMoments(options)
    ;({ begin, beginRound } = first)
    onMounted(begin)
    return () => h('section', { ...first.guard, ...hears('view') }, [h('a', { href: '#there', ...hears('link') }, 'A link'), h('p', h('button', 'A control'))])
  })
  made = await mount(() => h(View))
  const all = ['link pointerdown', 'view pointerdown', 'link mousedown', 'view mousedown', 'link click', 'view click']
  return { link: made.root.querySelector('a')!, control: made.root.querySelector('button')!, heard, all, begin, beginRound }
}

describe('the kit’s guard of the first moments', () => {
  it('keeps a press that begins within 400 ms of a view’s coming from everything in it and from what it does by itself, and takes one that begins then, each time they begin', async () => {
    const { link, heard, all, begin } = await view()
    for (let time = 1; time <= 2; time += 1) {
      const early = [press(link)]
      // One that ended nowhere, as one that scrolls does.
      early.push([down(link), true])
      vi.advanceTimersByTime(399)
      early.push(press(link))
      expect([early, heard]).toEqual([[REFUSED, REFUSED, REFUSED], []])
      vi.advanceTimersByTime(1)
      expect([press(link), heard]).toEqual([TAKEN, all])
      heard.length = 0
      begin()
    }
  })

  it('goes by when a press began, however late it ends or the page comes to it, and by its click where that is all there is of it', async () => {
    const { link, heard } = await view()
    // The end of a press on what was there before the view.
    const ended = [send(link, 'mousedown'), send(link, 'click')]
    vi.advanceTimersByTime(399)
    down(link)
    const inside = performance.now()
    vi.advanceTimersByTime(1000)
    const late = [send(link, 'click'), ...press(link, inside)]
    expect([ended, late, heard]).toEqual([REFUSED, [true, true, true], []])
    expect([send(link, 'click'), heard]).toEqual([false, ['link click', 'view click']])
  })

  it('lets a control that a press has changed into another take no second press at once, nor one that began before it changed, and take one later', async () => {
    const isSure = ref(false)
    const done: string[] = []
    const Control = defineComponent(() => {
      const { begin, guard } = useFirstMoments()
      watch(isSure, begin)
      const pressed = () => {
        done.push(isSure.value ? 'delete' : 'ask')
        isSure.value = true
      }
      return () => h(Button, { ...guard, onClick: pressed }, () => (isSure.value ? 'Delete it' : 'Delete'))
    })
    made = await mount(() => h(Control))
    const control = made.root.querySelector('button')!
    // It takes a press from the start, since it has not changed.
    const first = press(control)
    await settle()
    const second = press(control)
    expect([control.textContent, first, second, done]).toEqual(['Delete it', TAKEN, REFUSED, ['ask']])
    vi.advanceTimersByTime(400)
    expect([press(control), done]).toEqual([TAKEN, ['ask', 'delete']])
    // Pressed as it changes by itself, and let go long after.
    down(control)
    isSure.value = false
    await settle()
    vi.advanceTimersByTime(1000)
    expect([send(control, 'click'), done]).toEqual([true, ['ask', 'delete']])
  })

  it('takes every press in the part that has stayed where it was, and none in it once all of it comes anew', async () => {
    const { link, control, begin, beginRound } = await view()
    beginRound(control.parentElement!)
    const round = [press(control), press(link)]
    begin()
    expect([round, press(control)]).toEqual([[TAKEN, REFUSED], REFUSED])
  })

  it('holds back no key, after a press that it did not take too', async () => {
    const { link, heard } = await view()
    const before = key(link)
    down(link)
    expect([before, key(link), heard]).toEqual([false, false, ['link click', 'view click', 'link click', 'view click']])
    expect(['Enter', ' ', 'Tab'].flatMap((name) => [keydown(link, name), keydown(link, name, true)])).toEqual(Array(6).fill(false))
  })

  it('holds back the keys that press too, where it is asked to, for as long and by when each went down, and no other key', async () => {
    const { link, heard, all, begin } = await view({ keys: true })
    const keys = () => [keydown(link, 'Enter'), keydown(link, ' '), key(link)]
    const early = [keys()]
    vi.advanceTimersByTime(399)
    early.push(keys(), [keydown(link, 'Tab'), keydown(link, 'Escape'), keydown(link, 'ArrowDown')])
    expect([early, heard]).toEqual([[[true, true, true], [true, true, true], [false, false, false]], []])
    vi.advanceTimersByTime(1)
    expect([keys(), press(link), heard]).toEqual([[false, false, false], TAKEN, ['link click', 'view click', ...all]])
    // Down before they begin again, and up long after.
    heard.length = 0
    keydown(link, ' ')
    begin()
    vi.advanceTimersByTime(1000)
    expect([key(link), [...heard], key(link)]).toEqual([true, [], false])
  })

  it('takes a click with no pointer and no key behind it, as a screen reader’s may be, once the first moments are over, though a key was refused in them', async () => {
    const { link, heard } = await view({ keys: true })
    const early = keydown(link, 'Enter')
    vi.advanceTimersByTime(3000)
    expect([early, key(link), heard]).toEqual([true, false, ['link click', 'view click']])
  })

  it('takes a key that is held down once, where it holds keys, however long it stays down', async () => {
    const { link } = await view({ keys: true })
    vi.advanceTimersByTime(400)
    const seen = [keydown(link, 'Enter')]
    for (const after of [30, 500, 5000]) {
      vi.advanceTimersByTime(after)
      seen.push(keydown(link, 'Enter', true), keydown(link, ' ', true), keydown(link, 'ArrowDown', true))
    }
    expect(seen).toEqual([false, ...Array(3).fill([true, true, false]).flat()])
  })
})
